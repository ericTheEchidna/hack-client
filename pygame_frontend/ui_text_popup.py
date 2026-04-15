"""Scrollable read-only text popup for NetHack NHW_TEXT windows.

Used for help (?), discoveries (\\), spell list, encyclopedia entries, etc.
The popup is modal and blocks until the player dismisses it.

Dismiss keys: q / space / Enter / ESC
Scroll keys:  ↑ / ↓ one line,  PgUp / PgDn one page
"""

import pygame

from ui_chrome import C_LABEL

_BG        = (20,  22,  30)
_BORDER    = (100, 120, 160)
_TITLE_FG  = (230, 230, 180)
_TEXT_FG   = (210, 210, 210)
_HINT_FG   = C_LABEL
_SCROLL_FG = (160, 160, 200)


class TextPopup:
    def __init__(self, screen, win_id, lines, font, bg_image=None):
        self._screen   = screen
        self._win_id   = win_id
        self._font     = font
        self._lines    = lines
        self._scroll   = 0
        self._bg_image = bg_image

        # Derive a title from the first short non-empty line.
        self._title = "\u2500\u2500 Text \u2500\u2500"
        for ln in lines:
            if ln.strip() and len(ln.strip()) <= 60:
                self._title = ln.strip()
                break

    def run(self):
        """Block until dismissed.  Returns win_id so caller can send dismiss."""
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return self._win_id
                if event.type == pygame.KEYDOWN:
                    if self._on_key(event):
                        return self._win_id
                if event.type == pygame.MOUSEWHEEL:
                    self._scroll_by(-event.y * 3)
            self._draw()
            pygame.display.flip()
            pygame.time.delay(16)

    def _on_key(self, event):
        pressed_key = event.key
        if pressed_key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER,
                 pygame.K_SPACE):
            return True
        typed_char = event.unicode
        if typed_char == "q":
            return True
        if pressed_key == pygame.K_UP:
            self._scroll_by(-1)
        elif pressed_key == pygame.K_DOWN:
            self._scroll_by(1)
        elif pressed_key == pygame.K_PAGEUP:
            self._scroll_by(-self._page_size())
        elif pressed_key == pygame.K_PAGEDOWN:
            self._scroll_by(self._page_size())
        return False

    def _page_size(self):
        (_, _, _, _, list_h, line_h, _, _, _) = self._layout()
        return max(1, list_h // line_h - 1)

    def _scroll_by(self, delta):
        max_scroll = max(0, len(self._lines) - self._page_size())
        self._scroll = max(0, min(max_scroll, self._scroll + delta))

    def _layout(self):
        screen_width, screen_height = self._screen.get_size()
        padding = 16
        margin = int(min(screen_width, screen_height) * 0.10)
        dialog_width = screen_width - margin * 2
        dialog_height = screen_height - margin * 2
        dialog_x = margin
        dialog_y = margin
        line_height = self._font.get_linesize()
        header_height = line_height + 8
        footer_height = line_height + 8
        list_y = dialog_y + padding + header_height
        list_height = dialog_height - padding * 2 - header_height - footer_height
        return (dialog_x, dialog_y, dialog_width, dialog_height,
            list_height, line_height, padding, list_y, footer_height)

    def _draw(self):
        screen_width, screen_height = self._screen.get_size()
        (dialog_x, dialog_y, dialog_width, dialog_height,
         list_height, line_height, padding, list_y, footer_height) = self._layout()

        # Background.
        if self._bg_image is not None:
            bg = self._bg_image
            if bg.get_size() != (screen_width, screen_height):
                bg = pygame.transform.scale(bg, (screen_width, screen_height))
                self._bg_image = bg
            self._screen.blit(bg, (0, 0))
            tint = pygame.Surface((screen_width, screen_height), pygame.SRCALPHA)
            tint.fill((0, 0, 0, 100))
            self._screen.blit(tint, (0, 0))
        else:
            overlay = pygame.Surface((screen_width, screen_height), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 160))
            self._screen.blit(overlay, (0, 0))

        # Frame.
        pygame.draw.rect(self._screen, _BG,
                 (dialog_x, dialog_y, dialog_width, dialog_height))
        pygame.draw.rect(self._screen, _BORDER,
                 (dialog_x, dialog_y, dialog_width, dialog_height), 2)

        # Title.
        title_surf = self._font.render(self._title, True, _TITLE_FG)
        self._screen.blit(title_surf, (dialog_x + padding, dialog_y + padding))

        # Clip to list area.
        max_rows = max(1, list_height // line_height)
        clip = pygame.Rect(dialog_x + padding, list_y,
                           dialog_width - padding * 2, list_height)
        self._screen.set_clip(clip)
        visible_lines = self._lines[self._scroll : self._scroll + max_rows]
        row_y = list_y
        for line_text in visible_lines:
            line_surface = self._font.render(line_text, True, _TEXT_FG)
            self._screen.blit(line_surface, (dialog_x + padding, row_y))
            row_y += line_height
        self._screen.set_clip(None)

        # Scroll indicator.
        total = len(self._lines)
        first = self._scroll + 1
        last  = min(self._scroll + max_rows, total)
        if total > max_rows:
            ind = "lines %d\u2013%d of %d" % (first, last, total)
            ind_surf = self._font.render(ind, True, _SCROLL_FG)
            self._screen.blit(
                ind_surf,
                (dialog_x + dialog_width - padding - ind_surf.get_width(),
                 dialog_y + dialog_height - padding - footer_height),
            )

        # Footer hint.
        hint = "q / Space / Enter = dismiss    \u2191\u2193 PgUp PgDn = scroll"
        hint_surf = self._font.render(hint, True, _HINT_FG)
        self._screen.blit(
            hint_surf,
            (dialog_x + padding,
             dialog_y + dialog_height - padding - hint_surf.get_height()),
        )
