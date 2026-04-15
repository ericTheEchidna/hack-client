"""Runtime protocol event handling for the pygame frontend.

This module owns mutable game/runtime state derived from bridge events.
Keeping this logic out of the frame render loop makes `main.py` focus on
window events and drawing.
"""

import collections
import os
import queue

import pygame

from ui_death_screen import DeathScreen, _DEATH_IMAGE_PATH
from ui_menu_dialog import MenuDialog
from ui_msg_log import MsgLog
from bridge_ui.protocol import (
    EngineHello,
    MapCell, MapClear, MapEnd, GameTurn, GameEnd,
    MsgLine, MsgYn, MsgGetlin, MsgExtcmd, MsgPrev,
    MenuStart, MenuItemEvent, MenuEnd, MenuSelect,
    TextStart, TextLine, TextShow, TextEnd,
    StatusUpdate, InvBegin, InvItemEvent, InvEnd,
    MenuItem, InvItem, Inventory, PlayerStats,
    fmt_menu_cancel, fmt_menu_done, fmt_text_dismiss,
)
from ui_text_popup import TextPopup

class ProtocolRuntimeState:
    """Mutable frontend state updated from engine protocol events."""

    def __init__(self, debug_max=200):
        self.cell_buf = {}
        self.player_pos = None
        self.map_dirty = False
        self.msg_log = MsgLog()
        self.current_turn = 0
        self.debug_log = collections.deque(maxlen=debug_max)
        self.pending = None
        self.line_buf = ""
        self.yn_keys = ""
        self.menu_id = None
        self.menu_prompt = ""
        self.menu_items = []
        self.text_pending = {}
        self.stats = PlayerStats()
        self.inventory = Inventory()
        self.inv_pending = None
        self.handshake = None
        self._death_bg = self._load_death_bg()

    def has_cap(self, cap):
        """Return True if the connected bridge announced the given capability."""
        return self.handshake is not None and cap in self.handshake.caps

    @staticmethod
    def _load_death_bg():
        import sys
        if not os.path.exists(_DEATH_IMAGE_PATH):
            print(f"[death_bg] not found: {_DEATH_IMAGE_PATH!r}", file=sys.stderr)
            return None
        try:
            surf = pygame.image.load(_DEATH_IMAGE_PATH).convert()
            print(f"[death_bg] loaded {surf.get_size()}", file=sys.stderr)
            return surf
        except Exception as exc:
            print(f"[death_bg] load failed: {exc!r}", file=sys.stderr)
            return None

    def reset_for_new_game(self, char_panel):
        """Reset runtime buffers when starting or restarting a run."""
        self.cell_buf.clear()
        self.player_pos = None
        self.map_dirty = False
        self.msg_log.clear()
        self.current_turn = 0
        self.pending = None
        self.line_buf = ""
        self.yn_keys = ""
        self.menu_id = None
        self.menu_prompt = ""
        self.menu_items = []
        self.text_pending = {}
        self.stats = PlayerStats()
        self.inventory = Inventory()
        self.inv_pending = None
        char_panel.reset_stat_highlights()

    def drain_engine_queue(self, engine_queue, screen, font, engine, char_panel):
        """Apply all pending engine events.

        Returns (processed_any, clear_repeat_state).
        """
        processed_any = False
        clear_repeat_state = False

        while True:
            try:
                raw_line, ev = engine_queue.get_nowait()
            except queue.Empty:
                break

            processed_any = True
            self.debug_log.append(raw_line)
            if ev is None:
                continue

            if isinstance(ev, EngineHello):
                self.handshake = ev

            elif isinstance(ev, MapCell):
                self.cell_buf[(ev.x, ev.y)] = (ev.glyph, ev.tile)
                if ev.glyph == "@":
                    self.player_pos = (ev.x, ev.y)

            elif isinstance(ev, MapClear):
                self.cell_buf.clear()
                self.player_pos = None

            elif isinstance(ev, MapEnd):
                self.map_dirty = True

            elif isinstance(ev, GameTurn):
                self.current_turn = ev.n

            elif isinstance(ev, GameEnd):
                DeathScreen(screen, ev, bg_image=self._death_bg).run()

            elif isinstance(ev, MsgLine):
                self.msg_log.append(ev.text, self.current_turn)

            elif isinstance(ev, MsgYn):
                self.msg_log.append(ev.text, self.current_turn)
                self.yn_keys = ev.keys
                self.pending = "yn"

            elif isinstance(ev, MsgGetlin):
                self.msg_log.append(ev.text, self.current_turn)
                self.pending = "getlin"
                self.line_buf = ""

            elif isinstance(ev, MsgExtcmd):
                self.pending = "extcmd"
                self.line_buf = ""

            elif isinstance(ev, MsgPrev):
                pass  # UITextBox scroll is user-driven

            elif isinstance(ev, MenuStart):
                self.menu_id = ev.id
                self.menu_prompt = ""
                self.menu_items = []

            elif isinstance(ev, MenuItemEvent):
                acc = ev.acc if ev.acc != "-" else ""
                self.menu_items.append(
                    MenuItem(acc=acc, tile=ev.tile, text=ev.text, sel=ev.sel)
                )

            elif isinstance(ev, MenuEnd):
                self.menu_prompt = ev.prompt

            elif isinstance(ev, MenuSelect):
                dialog = MenuDialog(
                    screen,
                    ev.id,
                    self.menu_prompt,
                    self.menu_items,
                    ev.how,
                    font,
                )
                accelerators, cancelled = dialog.run()
                if cancelled:
                    engine.send(fmt_menu_cancel(ev.id))
                else:
                    engine.send(fmt_menu_done(ev.id, accelerators))
                self.menu_id = None
                self.menu_items = []
                clear_repeat_state = True

            elif isinstance(ev, TextStart):
                self.text_pending[ev.id] = []

            elif isinstance(ev, TextLine):
                if ev.id in self.text_pending:
                    self.text_pending[ev.id].append(ev.text)

            elif isinstance(ev, TextShow):
                lines = self.text_pending.get(ev.id, [])
                is_death = any("Fare thee well" in ln or "You died" in ln
                               or "You escaped" in ln or "You quit" in ln
                               or "You ascended" in ln
                               for ln in lines)
                bg = self._death_bg if is_death else None
                popup = TextPopup(screen, ev.id, lines, font, bg_image=bg)
                popup.run()
                engine.send(fmt_text_dismiss(ev.id))
                clear_repeat_state = True

            elif isinstance(ev, TextEnd):
                self.text_pending.pop(ev.id, None)

            elif isinstance(ev, StatusUpdate):
                self.stats = ev.stats
                char_panel.update_status(self.stats, self.current_turn)

            elif isinstance(ev, InvBegin):
                self.inv_pending = []

            elif isinstance(ev, InvItemEvent):
                if self.inv_pending is not None:
                    self.inv_pending.append(
                        InvItem(slot=ev.slot, tile=ev.tile, cls=ev.cls,
                                worn=ev.worn, name=ev.name,
                                quan=ev.quan, buc=ev.buc,
                                clean_name=ev.clean_name)
                    )

            elif isinstance(ev, InvEnd):
                if self.inv_pending is not None:
                    self.inventory = Inventory(self.inv_pending)
                    self.inv_pending = None
                    char_panel.update_inventory(self.inventory)

        return processed_any, clear_repeat_state
