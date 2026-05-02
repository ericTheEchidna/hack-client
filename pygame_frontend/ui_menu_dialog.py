"""Modal dialog for NetHack object-selection menus.

Renders items sent by the bridge via menu.start / menu.item / menu.end and
collects the player's selection.  Three modes (matching NetHack's PICK_*):

    PICK_NONE = 0 — display-only; any key dismisses
    PICK_ONE  = 1 — first letter press selects and dismisses
    PICK_ANY  = 2 — toggle with letters or space, Enter confirms, ESC cancels

Items may include non-selectable header rows (acc == "" or "-"); those are
drawn plain and skipped by the hit-test / cursor.
"""

import pygame

from ui_chrome import C_LABEL

PICK_NONE = 0
PICK_ONE  = 1
PICK_ANY  = 2

# Colours — menu dialog has a blue-tinted style distinct from other dialogs.
_BG        = (20,  22,  30)
_BORDER    = (100, 120, 160)
_TITLE_FG  = (230, 230, 180)
_ITEM_FG   = (210, 210, 210)
_HEADER_FG = (120, 180, 220)
_ACCEL_FG  = (255, 220, 100)
_SEL_BG    = (55,  75,  110)
_CHECK_FG  = (120, 220, 120)
_HINT_FG   = C_LABEL


class MenuDialog:
    def __init__(self, screen, win_id, prompt, items, how, font, tileset=None):
        """Construct but don't run the dialog.

        items is a list of MenuItem dataclasses.  Items with empty/dash
        acc are treated as headers.  If tileset is provided, items whose
        tile >= 0 render a small tile icon to the left of the text.
        """
        self._screen  = screen
        self._win_id  = win_id
        self._prompt  = prompt or ""
        self._how     = how
        self._font    = font
        self._items   = items
        self._tileset = tileset
        # Track selection state by list index (header rows stay False).
        self._sel = [it.sel for it in items]
        self._scroll  = 0

    # ── Public ──────────────────────────────────────────────────────────
    def run(self):
        """Block until the user confirms or cancels.

        Returns (accs: str, cancelled: bool).  accs is the concatenation of
        the selected accelerator letters in selection order.
        """
        dlg_rect = None
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return ("", True)
                if event.type == pygame.KEYDOWN:
                    result = self._on_key(event)
                    if result is not None:
                        return result
                if event.type == pygame.MOUSEWHEEL:
                    self._scroll_by(-event.y * 2)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if dlg_rect and not dlg_rect.collidepoint(event.pos):
                        return ("", True)   # click outside = cancel

            dlg_rect = self._draw()
            pygame.display.flip()
            pygame.time.delay(16)

    # ── Key handling ────────────────────────────────────────────────────
    def _on_key(self, event):
        pressed_key = event.key
        if pressed_key == pygame.K_ESCAPE:
            return ("", True)
        if pressed_key == pygame.K_RETURN or pressed_key == pygame.K_KP_ENTER:
            return (self._collect(), False)

        if self._how == PICK_NONE:
            # Any key dismisses — treat as "done with no selection".
            return ("", False)

        if pressed_key == pygame.K_UP:
            self._scroll_by(-1); return None
        if pressed_key == pygame.K_DOWN:
            self._scroll_by(1); return None
        if pressed_key == pygame.K_PAGEUP:
            self._scroll_by(-10); return None
        if pressed_key == pygame.K_PAGEDOWN:
            self._scroll_by(10); return None

        typed_char = event.unicode
        if not typed_char:
            return None

        if self._how == PICK_ANY:
            if typed_char == " ":
                # Space doesn't correspond to an accelerator — no-op.
                return None
            if typed_char == ":":
                # NetHack-style select-all shortcut.
                for index, item in enumerate(self._items):
                    if self._selectable(item):
                        self._sel[index] = True
                return None
            if typed_char == "\\":
                # NetHack-style clear-all shortcut.
                for index in range(len(self._sel)):
                    self._sel[index] = False
                return None

        # Letter → toggle/select the matching item.
        for index, item in enumerate(self._items):
            if self._selectable(item) and item.acc == typed_char:
                if self._how == PICK_ONE:
                    return (typed_char, False)
                self._sel[index] = not self._sel[index]
                return None
        return None

    # ── Helpers ─────────────────────────────────────────────────────────
    def _selectable(self, it):
        return bool(it.acc) and it.acc != "-"

    def _collect(self):
        return "".join(
            it.acc for i, it in enumerate(self._items)
            if self._sel[i] and self._selectable(it)
        )

    def _scroll_by(self, delta):
        self._scroll = max(0, min(len(self._items) - 1, self._scroll + delta))

    # ── Drawing ─────────────────────────────────────────────────────────
    def _draw(self):
        """Draw the dialog and return its pygame.Rect for hit-testing."""
        sw, sh = self._screen.get_size()

        pad     = 16
        margin  = 60
        dlg_w   = max(400, min(sw - margin * 2, 720))
        dlg_h   = max(200, sh - margin * 2)
        dlg_x   = (sw - dlg_w) // 2
        dlg_y   = (sh - dlg_h) // 2

        line_h  = self._font.get_linesize()
        header_h = line_h + 8
        footer_h = line_h + 8
        list_y   = dlg_y + pad + header_h
        list_h   = dlg_h - pad * 2 - header_h - footer_h
        max_rows = max(1, list_h // line_h)

        # Dim background.
        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self._screen.blit(overlay, (0, 0))

        # Frame.
        pygame.draw.rect(self._screen, _BG,     (dlg_x, dlg_y, dlg_w, dlg_h))
        pygame.draw.rect(self._screen, _BORDER, (dlg_x, dlg_y, dlg_w, dlg_h), 2)

        # Title / prompt.
        title = self._prompt or ("Select" if self._how != PICK_NONE else "")
        title_surf = self._font.render(title, True, _TITLE_FG)
        self._screen.blit(title_surf, (dlg_x + pad, dlg_y + pad))

        # Items — row height expands to fit a tile icon when the tileset is present.
        tile_size   = 16
        row_h       = max(line_h, tile_size + 2) if self._tileset else line_h
        max_rows    = max(1, list_h // row_h)
        visible_items = self._items[self._scroll : self._scroll + max_rows]
        row_y = list_y
        for offset, item in enumerate(visible_items):
            idx = self._scroll + offset
            row_rect = pygame.Rect(dlg_x + pad, row_y, dlg_w - pad * 2, row_h)
            if self._sel[idx]:
                pygame.draw.rect(self._screen, _SEL_BG, row_rect)

            if self._selectable(item):
                acc_surf = self._font.render(item.acc, True, _ACCEL_FG)
                self._screen.blit(acc_surf,
                                  (row_rect.x,
                                   row_y + (row_h - acc_surf.get_height()) // 2))
                text_x = row_rect.x + 20

                # Tile icon (16×16) if the tileset is loaded and item has a tile.
                if self._tileset is not None and item.tile >= 0:
                    tile_surf = self._tileset.get_tile(item.tile)
                    tile_y    = row_y + (row_h - tile_size) // 2
                    self._screen.blit(tile_surf, (text_x, tile_y))
                    text_x += tile_size + 4

                check = " [x] " if self._sel[idx] else " [ ] "
                if self._how == PICK_ANY:
                    chk_surf = self._font.render(check, True, _CHECK_FG)
                    self._screen.blit(chk_surf,
                                      (text_x,
                                       row_y + (row_h - chk_surf.get_height()) // 2))
                    text_x += chk_surf.get_width()
                txt_surf = self._font.render(item.text, True, _ITEM_FG)
                self._screen.blit(txt_surf,
                                  (text_x,
                                   row_y + (row_h - txt_surf.get_height()) // 2))
            else:
                # Header row — plain text, no accelerator, no checkbox.
                hdr_surf = self._font.render(item.text, True, _HEADER_FG)
                self._screen.blit(hdr_surf,
                                  (row_rect.x,
                                   row_y + (row_h - hdr_surf.get_height()) // 2))
            row_y += row_h

        # Footer: key hints.
        hint = {
            PICK_NONE: "Press any key to continue",
            PICK_ONE:  "Letter = pick,  ESC = cancel",
            PICK_ANY:  "Letter = toggle,  : all,  \\ none,  Enter = ok,  ESC = cancel",
        }.get(self._how, "")
        hint_surf = self._font.render(hint, True, _HINT_FG)
        self._screen.blit(
            hint_surf,
            (dlg_x + pad, dlg_y + dlg_h - pad - hint_surf.get_height()),
        )
        return pygame.Rect(dlg_x, dlg_y, dlg_w, dlg_h)
