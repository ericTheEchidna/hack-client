"""Preferences dialog for the Hack2 pygame frontend — pygame-gui version."""

import os

import pygame
import pygame_gui
from pygame_gui import UI_BUTTON_PRESSED, UI_SELECTION_LIST_NEW_SELECTION
from ui_chrome import (C_OVERLAY, C_DLG_BG, C_DLG_TITLE, C_TITLE_FG,
                       C_SIDEBAR, C_BORDER, C_LABEL, C_DARK_BG, C_LIGHT_FG)

# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
DLG_W     = 580
DLG_H     = 420
TITLE_H   = 32
SIDEBAR_W = 110
BTN_H     = 28
BTN_W     = 80
BTN_PAD   = 8
FOOTER_H  = BTN_H + BTN_PAD * 2   # 44

# Content panel (relative to dialog origin)
PANEL_X   = SIDEBAR_W + 12
PANEL_W   = DLG_W - SIDEBAR_W - 24
PANEL_TOP = TITLE_H + 8           # y of first content row

# Display-panel layout
FONT_LIST_TOP = PANEL_TOP + 24    # below "Font" heading
FONT_LIST_H   = 200
SIZE_ROW_TOP  = FONT_LIST_TOP + FONT_LIST_H + 8
PREVIEW_TOP   = SIZE_ROW_TOP + 24 + 8
PREVIEW_H     = 52

# Spinner geometry
SPIN_W_BTN = 22
SPIN_W_VAL = 52
SPIN_H     = 24
SPIN_GAP   = 14

# ---------------------------------------------------------------------------
# Chrome colours (drawn manually; widgets rendered on top by UIManager)
# ---------------------------------------------------------------------------
# Prefs-dialog-specific colours
C_PREVIEW    = (40,  40,  44)
C_PREVIEW_FG = (180, 230, 180)

# ---------------------------------------------------------------------------
# Font list helpers
# ---------------------------------------------------------------------------
_MONO_KEYWORDS = (
    "mono", "courier", "fixed", "console", "terminal",
    "typewriter", "hack", "inconsolata", "fira", "cascadia",
    "jetbrains", "source code", "noto sans mono",
)


def _monospace_fonts():
    all_fonts = pygame.font.get_fonts()
    hits = [f for f in all_fonts
            if any(kw in f.lower() for kw in _MONO_KEYWORDS)]
    if "monospace" in all_fonts and "monospace" not in hits:
        hits.insert(0, "monospace")
    return sorted(hits) if hits else sorted(all_fonts)[:30]


# ---------------------------------------------------------------------------
# PrefsDialog
# ---------------------------------------------------------------------------
class PrefsDialog:
    """Blocking modal preferences dialog.

    prefs is a dataclass mutated in-place on OK/Apply.
    Expected fields: font_name, font_size, key_repeat_delay,
                     key_repeat_interval, map_bg_color.
    """

    CATEGORIES = ["Display", "Input", "Map"]

    def __init__(self, screen, prefs):
        self._screen  = screen
        self._prefs   = prefs
        from dataclasses import replace
        self._pending  = replace(prefs)
        self._category = "Display"

        # ── Working state ─────────────────────────────────────────────────
        self._fonts = _monospace_fonts()
        if self._pending.font_name not in self._fonts:
            self._fonts.insert(0, self._pending.font_name)
        self._font_sel    = self._pending.font_name
        self._font_size   = self._pending.font_size
        self._key_delay   = self._pending.key_repeat_delay
        self._key_interval = self._pending.key_repeat_interval
        rgb = self._pending.map_bg_color
        self._map_r = int(rgb[0])
        self._map_g = int(rgb[1])
        self._map_b = int(rgb[2])

        sw, sh = screen.get_size()
        self._ox = (sw - DLG_W) // 2
        self._oy = (sh - DLG_H) // 2

        theme_path = os.path.join(os.path.dirname(__file__), "theme.json")
        self._ui   = pygame_gui.UIManager(screen.get_size(), theme_path)
        self._font = pygame.font.SysFont("monospace", 13)

        # ── Category sidebar ──────────────────────────────────────────────
        self._cat_list = pygame_gui.elements.UISelectionList(
            relative_rect=pygame.Rect(
                self._ox, self._oy + TITLE_H,
                SIDEBAR_W, DLG_H - TITLE_H - FOOTER_H),
            item_list=self.CATEGORIES,
            manager=self._ui,
            allow_multi_select=False,
        )

        # ── Footer buttons ────────────────────────────────────────────────
        footer_y = self._oy + DLG_H - FOOTER_H + BTN_PAD
        self._ok_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD), footer_y, BTN_W, BTN_H),
            text="OK", manager=self._ui)
        self._apply_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD) * 2, footer_y, BTN_W, BTN_H),
            text="Apply", manager=self._ui)
        self._cancel_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD) * 3, footer_y, BTN_W, BTN_H),
            text="Cancel", manager=self._ui)

        # ── Per-category content widgets ──────────────────────────────────
        self._content    = []    # all current content-area widgets
        self._font_list  = None
        self._size_minus = self._size_plus = None
        self._delay_minus    = self._delay_plus    = None
        self._interval_minus = self._interval_plus = None
        self._r_minus = self._r_plus = None
        self._g_minus = self._g_plus = None
        self._b_minus = self._b_plus = None

        self._build_panel()

    # ── Panel management ──────────────────────────────────────────────────────

    def _btn(self, rect, text):
        b = pygame_gui.elements.UIButton(
            relative_rect=rect, text=text, manager=self._ui)
        self._content.append(b)
        return b

    def _build_panel(self):
        for widget in self._content:
            widget.kill()
        self._content.clear()
        self._font_list = None

        ox, oy = self._ox, self._oy
        px = ox + PANEL_X

        if self._category == "Display":
            self._font_list = pygame_gui.elements.UISelectionList(
                relative_rect=pygame.Rect(px, oy + FONT_LIST_TOP, PANEL_W, FONT_LIST_H),
                item_list=self._fonts,
                manager=self._ui,
                allow_multi_select=False,
            )
            self._content.append(self._font_list)
            bx = px
            by = oy + SIZE_ROW_TOP
            self._size_minus = self._btn(
                pygame.Rect(bx, by, SPIN_W_BTN, SPIN_H), "−")
            self._size_plus  = self._btn(
                pygame.Rect(bx + SPIN_W_BTN + SPIN_W_VAL + 4, by, SPIN_W_BTN, SPIN_H), "+")

        elif self._category == "Input":
            for i, field in enumerate(("delay", "interval")):
                by = oy + PANEL_TOP + 64 + i * (SPIN_H + SPIN_GAP)
                bx = px + 140
                minus = self._btn(pygame.Rect(bx, by, SPIN_W_BTN, SPIN_H), "−")
                plus  = self._btn(
                    pygame.Rect(bx + SPIN_W_BTN + SPIN_W_VAL + 4, by, SPIN_W_BTN, SPIN_H), "+")
                if field == "delay":
                    self._delay_minus, self._delay_plus = minus, plus
                else:
                    self._interval_minus, self._interval_plus = minus, plus

        elif self._category == "Map":
            for i, ch in enumerate(("r", "g", "b")):
                by = oy + PANEL_TOP + 64 + i * (SPIN_H + SPIN_GAP)
                bx = px + 100
                minus = self._btn(pygame.Rect(bx, by, SPIN_W_BTN, SPIN_H), "−")
                plus  = self._btn(
                    pygame.Rect(bx + SPIN_W_BTN + SPIN_W_VAL + 4, by, SPIN_W_BTN, SPIN_H), "+")
                if ch == "r":
                    self._r_minus, self._r_plus = minus, plus
                elif ch == "g":
                    self._g_minus, self._g_plus = minus, plus
                else:
                    self._b_minus, self._b_plus = minus, plus

    def _apply(self):
        self._pending.font_name           = self._font_sel
        self._pending.font_size           = self._font_size
        self._pending.key_repeat_delay    = self._key_delay
        self._pending.key_repeat_interval = self._key_interval
        self._pending.map_bg_color        = [self._map_r, self._map_g, self._map_b]
        from dataclasses import fields
        for f in fields(self._pending):
            setattr(self._prefs, f.name, getattr(self._pending, f.name))

    # ── Drawing ───────────────────────────────────────────────────────────────

    def _draw_background(self):
        ox, oy = self._ox, self._oy
        s  = self._screen
        px = ox + PANEL_X

        overlay = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        overlay.fill(C_OVERLAY)
        s.blit(overlay, (0, 0))

        pygame.draw.rect(s, C_DLG_BG,    (ox, oy, DLG_W, DLG_H))
        pygame.draw.rect(s, C_DLG_TITLE, (ox, oy, DLG_W, TITLE_H))
        title_surf = self._font.render("Preferences", True, C_TITLE_FG)
        s.blit(title_surf, (ox + 10, oy + (TITLE_H - title_surf.get_height()) // 2))

        pygame.draw.rect(s, C_SIDEBAR, (ox, oy + TITLE_H, SIDEBAR_W, DLG_H - TITLE_H))
        pygame.draw.line(s, C_BORDER,
                         (ox + SIDEBAR_W, oy + TITLE_H),
                         (ox + SIDEBAR_W, oy + DLG_H - FOOTER_H))
        pygame.draw.line(s, C_BORDER,
                         (ox, oy + DLG_H - FOOTER_H),
                         (ox + DLG_W, oy + DLG_H - FOOTER_H))
        pygame.draw.rect(s, C_BORDER, (ox, oy, DLG_W, DLG_H), 1)

        if self._category == "Display":
            heading = self._font.render("Font", True, C_LABEL)
            s.blit(heading, (px, oy + PANEL_TOP + 4))

            # Size spinner value display (manual; buttons drawn by UIManager)
            bx = px
            by = oy + SIZE_ROW_TOP
            val_rect = pygame.Rect(bx + SPIN_W_BTN + 2, by, SPIN_W_VAL, SPIN_H)
            pygame.draw.rect(s, C_DARK_BG, val_rect)
            pygame.draw.rect(s, C_BORDER,  val_rect, 1)
            val_surf = self._font.render(str(self._font_size), True, C_LIGHT_FG)
            s.blit(val_surf, (val_rect.x + (val_rect.w - val_surf.get_width()) // 2,
                               val_rect.y + (val_rect.h - val_surf.get_height()) // 2))
            hint = self._font.render("pt  (8–32)", True, C_LABEL)
            s.blit(hint, (bx + SPIN_W_BTN + SPIN_W_VAL + SPIN_W_BTN + 8,
                          by + (SPIN_H - hint.get_height()) // 2))

            # Font preview
            prev_rect = pygame.Rect(px, oy + PREVIEW_TOP, PANEL_W, PREVIEW_H)
            pygame.draw.rect(s, C_PREVIEW, prev_rect)
            pygame.draw.rect(s, C_BORDER,  prev_rect, 1)
            try:
                pf = pygame.font.SysFont(self._font_sel, self._font_size)
                sample = pf.render(
                    "AaBbCcDd  0123456789  !@#$%  The quick fox",
                    True, C_PREVIEW_FG)
                s.blit(sample, (prev_rect.x + 6,
                                prev_rect.y + (prev_rect.h - sample.get_height()) // 2))
            except Exception:
                pass

        elif self._category == "Input":
            heading = self._font.render("Key Repeat", True, C_LABEL)
            s.blit(heading, (px, oy + PANEL_TOP + 4))
            desc = self._font.render(
                "Hold a direction key to repeat movement.", True, C_LABEL)
            s.blit(desc, (px, oy + PANEL_TOP + 24))

            rows = [
                ("Initial delay:", self._key_delay,    "ms  (50–1000, step 50)",  0),
                ("Repeat rate:",   self._key_interval, "ms  (20–500, step 10)",   1),
            ]
            for label_text, value, hint_text, i in rows:
                by = oy + PANEL_TOP + 64 + i * (SPIN_H + SPIN_GAP)
                bx = px + 140
                lbl = self._font.render(label_text, True, C_LABEL)
                s.blit(lbl, (px, by + (SPIN_H - lbl.get_height()) // 2))
                val_rect = pygame.Rect(bx + SPIN_W_BTN + 2, by, SPIN_W_VAL, SPIN_H)
                pygame.draw.rect(s, C_DARK_BG, val_rect)
                pygame.draw.rect(s, C_BORDER,  val_rect, 1)
                val_surf = self._font.render(str(value), True, C_LIGHT_FG)
                s.blit(val_surf, (val_rect.x + (val_rect.w - val_surf.get_width()) // 2,
                                   val_rect.y + (val_rect.h - val_surf.get_height()) // 2))
                hint = self._font.render(hint_text, True, C_LABEL)
                s.blit(hint, (bx + SPIN_W_BTN + SPIN_W_VAL + SPIN_W_BTN + 6,
                              by + (SPIN_H - hint.get_height()) // 2))

        elif self._category == "Map":
            heading = self._font.render("Map Background Colour", True, C_LABEL)
            s.blit(heading, (px, oy + PANEL_TOP + 4))
            desc = self._font.render(
                "Fill colour drawn behind tiles on the map.", True, C_LABEL)
            s.blit(desc, (px, oy + PANEL_TOP + 24))

            channels = [
                ("Red:",   self._map_r, 0),
                ("Green:", self._map_g, 1),
                ("Blue:",  self._map_b, 2),
            ]
            last_by = oy + PANEL_TOP + 64
            for label_text, value, i in channels:
                by = oy + PANEL_TOP + 64 + i * (SPIN_H + SPIN_GAP)
                bx = px + 100
                last_by = by
                lbl = self._font.render(label_text, True, C_LABEL)
                s.blit(lbl, (px, by + (SPIN_H - lbl.get_height()) // 2))
                val_rect = pygame.Rect(bx + SPIN_W_BTN + 2, by, SPIN_W_VAL, SPIN_H)
                pygame.draw.rect(s, C_DARK_BG, val_rect)
                pygame.draw.rect(s, C_BORDER,  val_rect, 1)
                val_surf = self._font.render(str(value), True, C_LIGHT_FG)
                s.blit(val_surf, (val_rect.x + (val_rect.w - val_surf.get_width()) // 2,
                                   val_rect.y + (val_rect.h - val_surf.get_height()) // 2))

            swatch_y = last_by + SPIN_H + 16
            swatch_rect = pygame.Rect(px, oy + swatch_y, PANEL_W, 60)
            pygame.draw.rect(s, (self._map_r, self._map_g, self._map_b), swatch_rect)
            pygame.draw.rect(s, C_BORDER, swatch_rect, 1)
            hex_str  = "#%02X%02X%02X" % (self._map_r, self._map_g, self._map_b)
            hex_surf = self._font.render(hex_str, True, C_LABEL)
            s.blit(hex_surf, (px, oy + swatch_y + 60 + 4))

    # ── Event loop ────────────────────────────────────────────────────────────

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False

                self._ui.process_events(event)

                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return False

                elif event.type == UI_BUTTON_PRESSED:
                    el = event.ui_element
                    if el is self._ok_btn:
                        self._apply()
                        return True
                    elif el is self._apply_btn:
                        self._apply()
                    elif el is self._cancel_btn:
                        return False
                    # Display
                    elif el is self._size_minus:
                        self._font_size = max(8, self._font_size - 1)
                    elif el is self._size_plus:
                        self._font_size = min(32, self._font_size + 1)
                    # Input
                    elif el is self._delay_minus:
                        self._key_delay = max(50, self._key_delay - 50)
                    elif el is self._delay_plus:
                        self._key_delay = min(1000, self._key_delay + 50)
                    elif el is self._interval_minus:
                        self._key_interval = max(20, self._key_interval - 10)
                    elif el is self._interval_plus:
                        self._key_interval = min(500, self._key_interval + 10)
                    # Map
                    elif el is self._r_minus:
                        self._map_r = max(0, self._map_r - 1)
                    elif el is self._r_plus:
                        self._map_r = min(255, self._map_r + 1)
                    elif el is self._g_minus:
                        self._map_g = max(0, self._map_g - 1)
                    elif el is self._g_plus:
                        self._map_g = min(255, self._map_g + 1)
                    elif el is self._b_minus:
                        self._map_b = max(0, self._map_b - 1)
                    elif el is self._b_plus:
                        self._map_b = min(255, self._map_b + 1)

                elif event.type == UI_SELECTION_LIST_NEW_SELECTION:
                    if event.ui_element is self._cat_list:
                        self._category = event.text
                        self._build_panel()
                    elif event.ui_element is self._font_list:
                        self._font_sel = event.text

            self._ui.update(1 / 60)
            self._draw_background()
            self._ui.draw_ui(self._screen)
            pygame.display.flip()
            pygame.time.delay(16)
