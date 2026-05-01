#!/usr/bin/env python3
"""Hack2 pygame frontend.

Layout (top to bottom):
  Menu bar    — File menu with New Game / Restart / Quit
  Map area    — 80×21 tile cells rendered from the tileset
  Message bar — NetHack in-game messages
  Debug panel — raw protocol log for development

Usage:
    HACK2_ENGINE=./nethack/src/nethack python frontends/pygame/main.py

Environment:
    HACK2_ENGINE  — path to the nethack binary (default: nethack/src/nethack)
    HACK2_TILESET — path to tileset BMP (default: images/tilesets/duskhack16x-1.bmp)
"""

import logging
import os
import sys

import pygame
import pygame_gui
from pygame_gui import UI_DROP_DOWN_MENU_CHANGED

from bridge_ui.protocol import fmt_key, fmt_line, format_status_lines
from ui_tileset import Tileset, TILE_W, TILE_H
from ui_input import key_to_char
from bridge_ui.engine_client import Engine
from ui_prefs import PrefsDialog
from config import load_prefs, save_prefs
from ui_options_dialog import OptionsDialog
from nethackrc import load_nethackrc, save_nethackrc, install_sound_config
from ui_layout import Layout, MAP_COLS, MAP_ROWS, MENU_H, PANEL_W_DEFAULT, STATUS_H
from ui_char_panel import CharPanel, _item_display_name
from ui_highscore import HighScoreDialog
from protocol_events import ProtocolRuntimeState
from ui_tooltip import EquipmentTooltip
from ui_sound import sound_manager
from ui_commentator import Commentator
from ui_tts import TTSPlayer
from ui_temps import TempMonitor, _temp_color

# ---------------------------------------------------------------------------
# Initial window geometry — Layout object owns all derived values.
# ---------------------------------------------------------------------------
_INIT_LAYOUT = Layout(MAP_COLS * TILE_W + PANEL_W_DEFAULT, 0, show_debug=True)
WIN_W = _INIT_LAYOUT.win_w
WIN_H = _INIT_LAYOUT.win_h

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
C_BG        = (20,  20,  20)
C_MENU_BG   = (45,  45,  45)
C_MENU_FG   = (220, 220, 220)
C_MENU_HOV  = (80,  90,  160)
C_MENU_LINE = (70,  70,  70)
C_DROP_BG   = (55,  55,  55)
C_MAP_BG    = (0,   0,   0)
C_MSG_BG    = (12,  12,  30)
C_PROMPT_FG = (255, 255, 100)
C_STATUS_FG = (210, 210, 180)
C_HP_GREEN  = (100, 220, 100)
C_HP_YELLOW = (220, 220,  80)
C_HP_RED    = (220,  80,  80)
C_COMMENT_TURN = (50,  120,  50)   # turn-number prefix colour
C_COMMENT_FG   = (210, 200, 130)   # comment body colour
C_COMMENT_HDR  = (160, 100, 220)   # Sméagol purple — header + separator line
C_INVISIBLE_OUTLINE = (160, 220, 255)   # dotted outline drawn over invisible player tile


def _hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _hesc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
C_MAP_BORDER_OUTER = (55,  75,  110)   # muted steel blue
C_MAP_BORDER_INNER = (30,  45,  70)    # darker inset line

DEBUG_MAX = 200   # lines kept in the debug ring buffer


def _record_path():
    """Return the path to NetHack's high-score record file.

    HACK2_RECORD overrides; otherwise the path is derived from the engine
    binary's install location, falling back to the canonical install dir.
    """
    explicit = os.environ.get("HACK2_RECORD")
    if explicit:
        return explicit
    return os.path.expanduser("~/nh/install/games/lib/nethackdir/record")


# ---------------------------------------------------------------------------
# Menu bar
# ---------------------------------------------------------------------------
GAME_MENU_ITEMS = [
    "Game",  # header / reset target — not a real action
    "New Game", "Restart", "Save Game",
    "Preferences...", "Options...", "High Scores...",
    "Quit",
]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    engine_path  = os.environ.get("HACK2_ENGINE",  "nethack/src/nethack")
    tileset_path = os.environ.get("HACK2_TILESET", "images/tilesets/duskhack16x-1.bmp")

    pygame.init()
    sound_manager.init()
    show_debug  = True
    show_panel  = True
    maximized   = False
    layout      = Layout(WIN_W, 0, show_debug=show_debug, show_panel=show_panel)
    screen = pygame.display.set_mode((layout.win_w, layout.win_h), pygame.RESIZABLE)
    pygame.display.set_caption("Hack2")
    clock = pygame.time.Clock()
    prefs = load_prefs()
    font = pygame.font.SysFont(prefs.font_name, prefs.font_size)
    # pygame.key.set_repeat is unreliable on some Linux/SDL2 combinations —
    # we drive repeat in-loop via pygame.key.get_pressed() instead.
    tiles = Tileset(tileset_path)

    # number_pad comes straight from ~/.nethackrc so the frontend and engine
    # always agree on whether digits are movement or count prefixes.  Values
    # "1" and "2" are numpad-movement modes in NetHack; "0" is vi-keys.
    numpad_mode = load_nethackrc().get("number_pad", "1") in ("1", "2")

    _sounds_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sounds"))
    _sounds_nh  = os.path.join(_sounds_dir, "sounds.nh")
    install_sound_config(_sounds_dir, _sounds_nh)

    commentator = Commentator(prefs)
    tts_player = TTSPlayer()
    tts_player.update_prefs(prefs)
    commentator.set_tts(tts_player)
    temp_monitor = TempMonitor()

    engine = Engine(engine_path)
    engine.start()

    runtime_state    = ProtocolRuntimeState(debug_max=DEBUG_MAX)
    char_panel       = CharPanel(layout, tiles)
    _comment_scroll_bottom = False
    _prev_comment_count    = 0
    _last_status_html      = ""
    _prev_engine_running   = True   # engine.start() was just called
    _theme_path            = os.path.join(os.path.dirname(__file__), "theme.json")
    ui_manager       = pygame_gui.UIManager((layout.win_w, layout.win_h), _theme_path)
    game_menu        = pygame_gui.elements.UIDropDownMenu(
        options_list=GAME_MENU_ITEMS,
        starting_option="Game",
        relative_rect=pygame.Rect(0, 0, 130, MENU_H),
        manager=ui_manager,
    )
    comment_box = pygame_gui.elements.UITextBox(
        html_text=" ",
        relative_rect=pygame.Rect(layout.panel_x, layout.panel_y,
                                  max(1, layout.panel_w), layout.panel_h),
        manager=ui_manager,
        object_id="#debug_box",
    )
    if layout.panel_w == 0:
        comment_box.hide()
    status_box = pygame_gui.elements.UITextBox(
        html_text=" ",
        relative_rect=pygame.Rect(0, layout.status_y,
                                  layout.content_w, max(STATUS_H, layout.status_h)),
        manager=ui_manager,
        object_id="#status_box",
    )
    if layout.status_h == 0:
        status_box.hide()
    equipment_tooltip = EquipmentTooltip()
    active_tooltip   = None   # (tooltip_data, anchor_pos, item_slot) or None

    # Software key-repeat state (see note at set_repeat call site).
    held_key      = None   # pygame key constant of the currently held key
    held_char     = None   # char last sent for held_key
    next_repeat   = 0      # pygame.time.get_ticks() when next repeat fires
    NO_REPEAT     = {pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER,
                     pygame.K_TAB, pygame.K_BACKSPACE}

    def _capture_player_name():
        name = runtime_state.stats.name
        if name:
            prefs.last_player_name = name
            save_prefs(prefs)

    def on_action(action):
        nonlocal font, numpad_mode
        if action == "New Game":
            runtime_state.reset_for_new_game(char_panel)
            commentator.reset()
            tts_player.reset()
            engine.restart()
        elif action == "Restart":
            _capture_player_name()
            runtime_state.reset_for_new_game(char_panel)
            commentator.reset()
            tts_player.reset()
            engine.restart(player_name=prefs.last_player_name or None)
        elif action == "Save Game":
            # Only save when the game is free to accept a command. If it's
            # already waiting for a prompt reply, injecting 'S' would corrupt
            # that prompt instead of triggering save.
            if runtime_state.pending is None and engine.is_running:
                engine.send(fmt_key("S"))
                engine.send(fmt_key("y"))
        elif action == "Preferences...":
            dlg = PrefsDialog(screen, prefs)
            if dlg.run():
                save_prefs(prefs)
                font = pygame.font.SysFont(prefs.font_name, prefs.font_size)
                commentator.update_prefs(prefs)
                tts_player.update_prefs(prefs)
        elif action == "Options...":
            dlg = OptionsDialog(screen, load_nethackrc())
            if dlg.run():
                save_nethackrc(dlg.opts)
                numpad_mode = dlg.opts.get("number_pad", "1") in ("1", "2")
        elif action == "High Scores...":
            HighScoreDialog(screen, _record_path()).run()
        elif action == "Quit":
            return False
        return True

    running = True
    while running:
        time_delta = clock.tick(30) / 1000.0
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            consumed = ui_manager.process_events(event)

            if event.type == pygame.QUIT:
                running = False

            elif event.type == UI_DROP_DOWN_MENU_CHANGED:
                action = event.text
                game_menu.kill()
                game_menu = pygame_gui.elements.UIDropDownMenu(
                    options_list=GAME_MENU_ITEMS,
                    starting_option="Game",
                    relative_rect=pygame.Rect(0, 0, 130, MENU_H),
                    manager=ui_manager,
                )
                if action != "Game" and not on_action(action):
                    running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                if layout.panel_w > 0:
                    hovered_item = char_panel.item_at_screen_position(event.pos)
                    if hovered_item is not None:
                        lookup_name = hovered_item.clean_name or hovered_item.name
                        tooltip_data = equipment_tooltip.lookup(lookup_name)
                        if tooltip_data is not None:
                            # Use the richer display name (includes erosion/enchantment)
                            kind, _old_title, lines = tooltip_data
                            tooltip_data = (kind, _item_display_name(hovered_item), lines)
                            # Toggle off if the same item slot is right-clicked again
                            if (active_tooltip
                                    and active_tooltip[2] == hovered_item.slot):
                                active_tooltip = None
                            else:
                                active_tooltip = (tooltip_data, event.pos, hovered_item.slot)
                        else:
                            active_tooltip = None
                    else:
                        active_tooltip = None
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                active_tooltip = None
                if not consumed and runtime_state.pending is None:
                    mouse_x, mouse_y = event.pos
                    if (layout.map_x <= mouse_x < layout.map_x + layout.map_w and
                            layout.map_y <= mouse_y < layout.map_y + layout.map_h):
                        target_col = (mouse_x - layout.map_x) // TILE_W
                        target_row = (mouse_y - layout.map_y) // TILE_H
                        if runtime_state.player_pos is not None:
                            player_col, player_row = runtime_state.player_pos
                            delta_x = target_col - player_col
                            delta_y = target_row - player_row
                            if delta_x != 0 or delta_y != 0:
                                step_x = (1 if delta_x > 0 else -1) if delta_x != 0 else 0
                                step_y = (1 if delta_y > 0 else -1) if delta_y != 0 else 0
                                # Mouse clicks send one step in the clicked direction.
                                vi_direction_map = {
                                    ( 0,-1):"k",( 0, 1):"j",(-1, 0):"h",(1, 0):"l",
                                    (-1,-1):"y",(1,-1):"u",(-1, 1):"b",(1, 1):"n",
                                }
                                numpad_direction_map = {
                                    ( 0,-1):"8",( 0, 1):"2",(-1, 0):"4",(1, 0):"6",
                                    (-1,-1):"7",(1,-1):"9",(-1, 1):"1",(1, 1):"3",
                                }
                                direction_map = numpad_direction_map if numpad_mode else vi_direction_map
                                direction_key = direction_map.get((step_x, step_y))
                                if direction_key:
                                    engine.send(fmt_key(direction_key))
                if layout.panel_w > 0:
                    char_panel.handle_mouse_click(event.pos)
            elif event.type == pygame.MOUSEWHEEL:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                if layout.panel_w > 0 and mouse_x >= layout.panel_x:
                    char_panel.scroll_inventory_list(event.y)
                elif layout.msg_y <= mouse_y < layout.msg_y + layout.msg_h:
                    runtime_state.msg_log.scroll_by(-event.y)
            elif event.type == pygame.KEYDOWN:
                if active_tooltip is not None:
                    active_tooltip = None
                if consumed:
                    pass
                elif runtime_state.pending in ("getlin", "extcmd"):
                    typed_input = key_to_char(event, numpad_mode)
                    if typed_input == "\r":
                        engine.send(fmt_line(runtime_state.line_buf))
                        runtime_state.pending = None
                        runtime_state.line_buf = ""
                    elif typed_input == "\033":
                        engine.send(fmt_line("\033"))
                        runtime_state.pending = None
                        runtime_state.line_buf = ""
                    elif typed_input == "\010" and runtime_state.line_buf:
                        runtime_state.line_buf = runtime_state.line_buf[:-1]
                    elif typed_input and typed_input >= " ":
                        runtime_state.line_buf += typed_input
                elif runtime_state.pending == "yn":
                    typed_input = key_to_char(event, numpad_mode)
                    if typed_input == "\033":
                        engine.send(fmt_key("\033"))
                        runtime_state.pending = None
                        runtime_state.yn_keys = ""
                    elif typed_input and (
                            not runtime_state.yn_keys
                            or typed_input.lower() in runtime_state.yn_keys.lower()):
                        engine.send(fmt_key(typed_input))
                        runtime_state.pending = None
                        runtime_state.yn_keys = ""
                else:
                    # F11 — maximize / restore.
                    if event.key == pygame.K_F11:
                        if not maximized:
                            maximized = True
                            info = pygame.display.Info()
                            screen = pygame.display.set_mode(
                                (info.current_w, info.current_h), pygame.RESIZABLE)
                        else:
                            maximized = False
                            screen = pygame.display.set_mode(
                                (WIN_W, layout.win_h), pygame.RESIZABLE)
                        layout = Layout(screen.get_width(), 0,
                                        show_debug=show_debug,
                                        show_panel=show_panel)
                        char_panel.update_layout(layout)
                        typed_input = None
                    # F1 — toggle commentary panel (right panel).
                    elif event.key == pygame.K_F1:
                        show_debug = not show_debug
                        new_w = screen.get_width()
                        if show_debug and new_w < MAP_COLS * TILE_W + PANEL_W_DEFAULT:
                            new_w = MAP_COLS * TILE_W + PANEL_W_DEFAULT
                        layout = Layout(new_w, 0,
                                        show_debug=show_debug,
                                        show_panel=show_panel)
                        char_panel.update_layout(layout)
                        screen = pygame.display.set_mode(
                            (layout.win_w, layout.win_h), pygame.RESIZABLE)
                        typed_input = None
                    # F2 — toggle character sheet (bottom strip).
                    elif event.key == pygame.K_F2:
                        show_panel = not show_panel
                        layout = Layout(screen.get_width(), 0,
                                        show_debug=show_debug,
                                        show_panel=show_panel)
                        char_panel.update_layout(layout)
                        screen = pygame.display.set_mode(
                            (layout.win_w, layout.win_h), pygame.RESIZABLE)
                        typed_input = None
                    else:
                        typed_input = key_to_char(event, numpad_mode)
                    if typed_input:
                        for key_char in typed_input:
                            engine.send(fmt_key(key_char))
                        # Repeat tracks single-char sends only.  Multi-char
                        # sequences (run/fight prefixes) don't auto-repeat —
                        # NetHack's own run handles continuation.
                        if len(typed_input) == 1 and event.key not in NO_REPEAT:
                            held_key    = event.key
                            held_char   = typed_input
                            next_repeat = pygame.time.get_ticks() + prefs.key_repeat_delay
                        else:
                            held_key  = None
                            held_char = None

            elif event.type == pygame.KEYUP:
                if event.key == held_key:
                    held_key  = None
                    held_char = None

            elif event.type == pygame.VIDEORESIZE:
                # SDL2 has already resized the surface — do NOT call set_mode()
                # again or it will snap the window back.  Just rebuild layout.
                layout = Layout(screen.get_width(), 0,
                                show_debug=show_debug,
                                show_panel=show_panel)
                char_panel.update_layout(layout)
                ui_manager.set_window_resolution((screen.get_width(), screen.get_height()))
                if layout.panel_w > 0:
                    comment_box.set_dimensions((layout.panel_w, layout.panel_h))
                    comment_box.set_position((layout.panel_x, layout.panel_y))
                    comment_box.show()
                else:
                    comment_box.hide()
                if layout.status_h > 0:
                    status_box.set_dimensions((layout.content_w, layout.status_h))
                    status_box.set_position((0, layout.status_y))
                    status_box.show()
                else:
                    status_box.hide()
                _last_status_html = ""   # force status redraw at new size
                maximized = False
        # Pull engine output on the main thread, then drain parsed events.
        engine.pump_output()

        # Drain all engine output queued since last frame.
        # anim_flush is called for each anim.frame event to render the map
        # mid-turn so projectiles appear to travel cell by cell.
        map_bg = tuple(prefs.map_bg_color)
        def _anim_flush(_delay_ms):
            pygame.draw.rect(screen, map_bg,
                             (layout.map_x, layout.map_y, layout.map_w, layout.map_h))
            for (cx, cy), (_, tile_idx) in runtime_state.cell_buf.items():
                px = layout.map_x + cx * TILE_W
                py = layout.map_y + cy * TILE_H
                if (layout.map_x <= px < layout.map_x + layout.map_w and
                        layout.map_y <= py < layout.map_y + layout.map_h):
                    tiles.blit_tile(screen, tile_idx, px, py)
            pygame.display.flip()
            pygame.time.delay(prefs.anim_delay_ms)

        processed_any, clear_repeat_state, notable_events = runtime_state.drain_engine_queue(
            engine.q, screen, font, engine, char_panel, _anim_flush
        )
        if clear_repeat_state:
            held_key = None
            held_char = None

        # Detect engine exit (save-quit or crash, not death which sets game_ended).
        # Clean up state once on the running→stopped edge; do NOT auto-restart —
        # the user must use the menu to start a new game.
        cur_engine_running = engine.is_running
        if _prev_engine_running and not cur_engine_running and not runtime_state.game_ended:
            _capture_player_name()
            runtime_state.reset_for_new_game(char_panel)
            commentator.reset()
            tts_player.reset()
        _prev_engine_running = cur_engine_running

        if processed_any:
            # Event-driven comment takes priority over periodic one
            turn = runtime_state.stats.time or runtime_state.current_turn
            if notable_events:
                commentator.trigger_event(
                    notable_events[0],
                    runtime_state.stats, runtime_state.msg_log, turn,
                )
            else:
                commentator.maybe_comment(
                    runtime_state.stats, runtime_state.msg_log, turn
                )

        # Software key-repeat: if a tracked key is still physically held and
        # neither a prompt nor a menu is consuming input, fire repeats on the
        # configured interval.
        if held_key is not None and runtime_state.pending is None:
            if pygame.key.get_pressed()[held_key]:
                now = pygame.time.get_ticks()
                if now >= next_repeat:
                    engine.send(fmt_key(held_char))
                    next_repeat = now + prefs.key_repeat_interval
            else:
                held_key  = None
                held_char = None

        ui_manager.update(time_delta)

        if _comment_scroll_bottom and comment_box.scroll_bar is not None:
            comment_box.scroll_bar.set_scroll_from_start_percentage(1.0)
            _comment_scroll_bottom = False

        # ── Background fill (prevents transparent gaps between panels) ───
        screen.fill(C_BG)

        # ── Map area ─────────────────────────────────────────────────────
        map_bg = tuple(prefs.map_bg_color)
        pygame.draw.rect(screen, map_bg,
                 (layout.map_x, layout.map_y, layout.map_w, layout.map_h))
        for (cx, cy), (_, tile_idx) in runtime_state.cell_buf.items():
            px = layout.map_x + cx * TILE_W
            py = layout.map_y + cy * TILE_H
            if (layout.map_x <= px < layout.map_x + layout.map_w and
                    layout.map_y <= py < layout.map_y + layout.map_h):
                tiles.blit_tile(screen, tile_idx, px, py)
        # Invisible-player outline: dashed border over the player tile.
        if ("invisible" in runtime_state.stats.props
                and runtime_state.player_pos is not None):
            _ix = layout.map_x + runtime_state.player_pos[0] * TILE_W
            _iy = layout.map_y + runtime_state.player_pos[1] * TILE_H
            _dash = 3
            for _d in range(0, TILE_W, _dash * 2):
                pygame.draw.line(screen, C_INVISIBLE_OUTLINE,
                                 (_ix + _d, _iy), (min(_ix + _d + _dash, _ix + TILE_W - 1), _iy))
                pygame.draw.line(screen, C_INVISIBLE_OUTLINE,
                                 (_ix + _d, _iy + TILE_H - 1),
                                 (min(_ix + _d + _dash, _ix + TILE_W - 1), _iy + TILE_H - 1))
            for _d in range(0, TILE_H, _dash * 2):
                pygame.draw.line(screen, C_INVISIBLE_OUTLINE,
                                 (_ix, _iy + _d), (_ix, min(_iy + _d + _dash, _iy + TILE_H - 1)))
                pygame.draw.line(screen, C_INVISIBLE_OUTLINE,
                                 (_ix + TILE_W - 1, _iy + _d),
                                 (_ix + TILE_W - 1, min(_iy + _d + _dash, _iy + TILE_H - 1)))

        pygame.draw.rect(screen, C_MAP_BORDER_OUTER,
                 (layout.map_x, layout.map_y, layout.map_w, layout.map_h), 2)
        pygame.draw.rect(screen, C_MAP_BORDER_INNER,
                 (layout.map_x + 2, layout.map_y + 2,
                  layout.map_w - 4, layout.map_h - 4), 1)

        # ── Right panel (protocol log) ────────────────────────────────────
        if layout.panel_w > 0:
            pygame.draw.line(screen, C_COMMENT_HDR,
                             (layout.panel_x, layout.panel_y),
                             (layout.panel_x, layout.panel_y + layout.panel_h))
            cur_comment_count = commentator.history_count
            pending_now = commentator.is_pending
            if cur_comment_count != _prev_comment_count or pending_now:
                _prev_comment_count = cur_comment_count
                hdr = '<font color="{}">-- Sm\u00e9agol -- (F1 to hide)</font><br><br>'.format(
                    _hex(C_COMMENT_HDR))
                entries = "".join(
                    '<font color="{tc}">[T:{t}]</font> <font color="{fg}">{txt}</font><br><br>'.format(
                        tc=_hex(C_COMMENT_TURN), t=t, fg=_hex(C_COMMENT_FG), txt=_hesc(txt))
                    for t, txt in commentator.history
                )
                pending_html = ('<font color="{}"><i>...thinking...</i></font><br>'.format(
                    _hex(C_COMMENT_HDR)) if pending_now else "")
                comment_box.set_text(hdr + entries + pending_html)
                _comment_scroll_bottom = True

        cw = layout.content_w   # width of left column (map/status/msg/char)

        # ── Status strip (hidden when char-sheet strip visible) ─────────
        if layout.status_h > 0:
            st = runtime_state.stats
            line0, line1 = format_status_lines(st)
            hp_color = C_STATUS_FG
            if st.hpmax > 0:
                pct = st.hp / st.hpmax
                hp_color = (C_HP_GREEN if pct >= 0.75
                            else (C_HP_YELLOW if pct >= 0.40 else C_HP_RED))
            new_status_html = '<font color="{}">{}</font><br><font color="{}">{}</font>'.format(
                _hex(C_STATUS_FG), _hesc(line0[:160]),
                _hex(hp_color),    _hesc(line1[:160]))
            if new_status_html != _last_status_html:
                status_box.set_text(new_status_html)
                _last_status_html = new_status_html

        # ── Message bar (direct render — synchronous with engine events) ──
        line_h = font.get_linesize()
        pygame.draw.rect(screen, C_MSG_BG, (0, layout.msg_y, cw, layout.msg_h))
        screen.set_clip(pygame.Rect(0, layout.msg_y, cw, layout.msg_h))
        has_prompt = runtime_state.pending in ("yn", "getlin", "extcmd")
        max_rows = max(1, (layout.msg_h - 8) // line_h - (1 if has_prompt else 0))
        visible  = runtime_state.msg_log.visible_lines(max_rows)
        y_off    = layout.msg_y + 4
        prev_turn = None
        for entry in visible:
            if entry.turn != prev_turn and prev_turn is not None:
                sep = font.render("[T:%d]" % entry.turn, True, (80, 80, 120))
                screen.blit(sep, (cw - sep.get_width() - 6, y_off))
            prev_turn = entry.turn
            screen.blit(font.render(entry.text[:160], True, entry.color), (6, y_off))
            y_off += line_h
        # Prompt line
        if runtime_state.pending == "yn" and runtime_state.yn_keys:
            screen.blit(font.render("[" + runtime_state.yn_keys + "] ", True, C_PROMPT_FG),
                        (6, y_off))
        elif runtime_state.pending in ("getlin", "extcmd"):
            prefix = "# " if runtime_state.pending == "extcmd" else "> "
            screen.blit(font.render(prefix + runtime_state.line_buf + "_", True, C_PROMPT_FG),
                        (6, y_off))
        if runtime_state.msg_log.scroll_offset > 0:
            hint = font.render("\u2191 scrolled back (%d)" % runtime_state.msg_log.scroll_offset,
                               True, (160, 160, 200))
            screen.blit(hint, (cw - hint.get_width() - 6,
                                layout.msg_y + layout.msg_h - line_h - 2))
        screen.set_clip(None)

        # ── Menu bar background (pygame-gui draws the dropdown on top) ───
        pygame.draw.rect(screen, C_MENU_BG, (0, 0, layout.win_w, MENU_H))
        pygame.draw.line(screen, C_MENU_LINE, (0, MENU_H - 1), (layout.win_w, MENU_H - 1))

        # Numpad-mode indicator, right edge of menu bar — display only.
        ind_text  = "num: on" if numpad_mode else "num: off"
        ind_color = C_PROMPT_FG if numpad_mode else C_MENU_FG
        ind_surf  = font.render(ind_text, True, ind_color)
        ind_x     = layout.win_w - ind_surf.get_width() - 8
        ind_y     = (MENU_H - ind_surf.get_height()) // 2
        screen.blit(ind_surf, (ind_x, ind_y))

        # Temperature readings — left of numpad indicator.
        _temp_x = ind_x - 8
        for label, temp_c in reversed(temp_monitor.readings):
            t_text = f"{label}:{temp_c:.0f}°"
            t_surf = font.render(t_text, True, _temp_color(temp_c))
            _temp_x -= t_surf.get_width() + 10
            screen.blit(t_surf, (_temp_x, ind_y))

        # ── pygame-gui widgets (debug log, status strip, dropdown) ───────
        ui_manager.draw_ui(screen)

        # ── Character sheet drawn AFTER pygame-gui so it isn't covered ───
        if layout.char_h > 0:
            char_panel.draw(screen, font, runtime_state.current_turn)

        # ── Equipment tooltip popup (floats above char panel) ────────────
        if active_tooltip is not None:
            tooltip_data, anchor_pos, _slot = active_tooltip
            equipment_tooltip.draw_popup(
                screen, font, tooltip_data, anchor_pos,
                layout.win_w, layout.win_h,
            )

        pygame.display.flip()
    engine.stop()
    sound_manager.quit()
    pygame.quit()


if __name__ == "__main__":
    main()
