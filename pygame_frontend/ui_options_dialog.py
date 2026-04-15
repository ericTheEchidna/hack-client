"""NetHack options dialog — rebuilt on pygame-gui.

Usage:
    from nethackrc import load_nethackrc, save_nethackrc
    from ui_options_dialog import OptionsDialog

    dlg = OptionsDialog(screen, load_nethackrc())
    if dlg.run():
        save_nethackrc(dlg.opts)
"""

import os

import pygame
import pygame_gui
from pygame_gui import UI_BUTTON_PRESSED, UI_DROP_DOWN_MENU_CHANGED
from pygame_gui import UI_SELECTION_LIST_NEW_SELECTION
from pygame_gui import UI_CHECK_BOX_CHECKED, UI_CHECK_BOX_UNCHECKED

from options_data import OPTIONS, CATEGORIES
from ui_chrome import (C_OVERLAY, C_DLG_BG, C_DLG_TITLE, C_TITLE_FG,
                       C_SIDEBAR, C_BORDER, C_LABEL)

# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
DLG_W     = 640
DLG_H     = 480
TITLE_H   = 32
SIDEBAR_W = 120
BTN_H     = 28
BTN_W     = 80
BTN_PAD   = 8
FOOTER_H  = BTN_H + BTN_PAD * 2   # 44
TIP_H     = 52
ROW_H     = 26
CONTENT_H = DLG_H - TITLE_H - FOOTER_H - TIP_H   # 352

# Options-dialog-specific chrome colours
C_ROW_BG  = (45,  45,  50)
C_ROW_ALT = (50,  50,  56)
C_ROW_HOV = (60,  70,  110)
C_KEY_FG  = C_LABEL
C_TIP_BG  = (30,  30,  34)


class OptionsDialog:
    """Blocking modal NetHack options editor."""

    def __init__(self, screen, opts):
        self._screen   = screen
        self.opts      = dict(opts)
        self._category = CATEGORIES[0]

        sw, sh   = screen.get_size()
        self._ox = (sw - DLG_W) // 2
        self._oy = (sh - DLG_H) // 2

        theme_path = os.path.join(os.path.dirname(__file__), "theme.json")
        self._ui   = pygame_gui.UIManager(screen.get_size(), theme_path)
        self._font = pygame.font.SysFont("monospace", 13)

        # ── Category sidebar ──────────────────────────────────────────────
        self._cat_list = pygame_gui.elements.UISelectionList(
            relative_rect=pygame.Rect(
                self._ox, self._oy + TITLE_H,
                SIDEBAR_W, CONTENT_H + TIP_H,
            ),
            item_list=CATEGORIES,
            manager=self._ui,
            allow_multi_select=False,
        )

        # ── Tooltip labels ────────────────────────────────────────────────
        tip_y = self._oy + TITLE_H + CONTENT_H
        self._tip_desc   = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(
                self._ox + SIDEBAR_W + 8, tip_y + 6,
                DLG_W - SIDEBAR_W - 16, 20,
            ),
            text="",
            manager=self._ui,
        )
        self._tip_choice = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(
                self._ox + SIDEBAR_W + 8, tip_y + 28,
                DLG_W - SIDEBAR_W - 16, 20,
            ),
            text="",
            manager=self._ui,
        )

        # ── Footer buttons ────────────────────────────────────────────────
        footer_y = self._oy + DLG_H - FOOTER_H + BTN_PAD
        self._ok_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD), footer_y, BTN_W, BTN_H),
            text="OK",
            manager=self._ui,
        )
        self._apply_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD) * 2, footer_y, BTN_W, BTN_H),
            text="Apply",
            manager=self._ui,
        )
        self._cancel_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD) * 3, footer_y, BTN_W, BTN_H),
            text="Cancel",
            manager=self._ui,
        )

        # ── Per-category row widgets ──────────────────────────────────────
        self._row_widgets = []   # [(widget, OptionDef), ...]
        self._row_rects   = []   # [(pygame.Rect, OptionDef), ...] for hover
        self._build_rows()

    # ── Row management ────────────────────────────────────────────────────────

    def _build_rows(self):
        for widget, _ in self._row_widgets:
            widget.kill()
        self._row_widgets = []
        self._row_rects   = []

        rows      = [o for o in OPTIONS if o.category == self._category]
        content_x = self._ox + SIDEBAR_W + 1
        content_y = self._oy + TITLE_H

        for i, opt in enumerate(rows):
            row_y = content_y + i * ROW_H
            self._row_rects.append(
                (pygame.Rect(content_x, row_y, DLG_W - SIDEBAR_W - 1, ROW_H), opt)
            )

            val_x = content_x + 200
            val_y = row_y + 2
            val_h = ROW_H - 4
            cur   = self.opts.get(opt.key, opt.default)

            if opt.type == "bool":
                widget = pygame_gui.elements.UICheckBox(
                    relative_rect=pygame.Rect(val_x, val_y, 80, val_h),
                    text="",
                    initial_state=bool(cur),
                    manager=self._ui,
                )

            elif opt.type == "enum":
                cur_str = str(cur)
                if cur_str not in opt.choices:
                    cur_str = opt.choices[0]
                widget = pygame_gui.elements.UIDropDownMenu(
                    options_list=opt.choices,
                    starting_option=cur_str,
                    relative_rect=pygame.Rect(val_x, val_y, 160, val_h),
                    manager=self._ui,
                )

            else:  # str
                widget = pygame_gui.elements.UITextEntryLine(
                    relative_rect=pygame.Rect(val_x, val_y, 180, val_h),
                    manager=self._ui,
                )
                widget.set_text(str(cur) if cur else "")

            self._row_widgets.append((widget, opt))

    def _commit(self):
        """Flush current widget values into self.opts."""
        for widget, opt in self._row_widgets:
            if opt.type == "str":
                self.opts[opt.key] = widget.get_text()
            elif opt.type == "enum":
                self.opts[opt.key] = widget.selected_option[0]
            # bool: already written immediately on toggle

    # ── Background drawing ────────────────────────────────────────────────────

    def _draw_background(self, mouse_pos):
        ox, oy = self._ox, self._oy
        s      = self._screen

        overlay = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        overlay.fill(C_OVERLAY)
        s.blit(overlay, (0, 0))

        pygame.draw.rect(s, C_DLG_BG,    (ox, oy, DLG_W, DLG_H))
        pygame.draw.rect(s, C_DLG_TITLE, (ox, oy, DLG_W, TITLE_H))
        title_surf = self._font.render("NetHack Options", True, C_TITLE_FG)
        s.blit(title_surf, (ox + 10, oy + (TITLE_H - title_surf.get_height()) // 2))

        pygame.draw.rect(s, C_SIDEBAR,
                         (ox, oy + TITLE_H, SIDEBAR_W, DLG_H - TITLE_H))
        pygame.draw.line(s, C_BORDER,
                         (ox + SIDEBAR_W, oy + TITLE_H),
                         (ox + SIDEBAR_W, oy + DLG_H - FOOTER_H))

        content_x = ox + SIDEBAR_W + 1
        for i, (row_rect, opt) in enumerate(self._row_rects):
            if row_rect.collidepoint(mouse_pos):
                pygame.draw.rect(s, C_ROW_HOV, row_rect)
            elif i % 2 == 0:
                pygame.draw.rect(s, C_ROW_BG, row_rect)
            else:
                pygame.draw.rect(s, C_ROW_ALT, row_rect)
            key_surf = self._font.render(opt.key, True, C_KEY_FG)
            s.blit(key_surf,
                   (content_x + 8,
                    row_rect.y + (ROW_H - key_surf.get_height()) // 2))

        tip_y = oy + TITLE_H + CONTENT_H
        pygame.draw.rect(s, C_TIP_BG,
                         (ox + SIDEBAR_W, tip_y, DLG_W - SIDEBAR_W, TIP_H))
        pygame.draw.line(s, C_BORDER,
                         (ox + SIDEBAR_W, tip_y), (ox + DLG_W, tip_y))

        pygame.draw.line(s, C_BORDER,
                         (ox, oy + DLG_H - FOOTER_H),
                         (ox + DLG_W, oy + DLG_H - FOOTER_H))
        pygame.draw.rect(s, C_BORDER, (ox, oy, DLG_W, DLG_H), 1)

    def _update_tooltip(self, mouse_pos):
        for row_rect, opt in self._row_rects:
            if row_rect.collidepoint(mouse_pos):
                self._tip_desc.set_text(opt.desc)
                if opt.choice_desc:
                    cur     = str(self.opts.get(opt.key, opt.default))
                    meaning = opt.choice_desc.get(cur, "")
                    self._tip_choice.set_text(f"{cur}: {meaning}" if meaning else "")
                else:
                    self._tip_choice.set_text("")
                return
        self._tip_desc.set_text("")
        self._tip_choice.set_text("")

    # ── Main event loop ───────────────────────────────────────────────────────

    def run(self):
        while True:
            mouse_pos = pygame.mouse.get_pos()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False

                self._ui.process_events(event)

                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return False

                elif event.type == UI_BUTTON_PRESSED:
                    if event.ui_element is self._ok_btn:
                        self._commit()
                        return True
                    elif event.ui_element is self._apply_btn:
                        self._commit()
                    elif event.ui_element is self._cancel_btn:
                        return False

                elif event.type in (UI_CHECK_BOX_CHECKED, UI_CHECK_BOX_UNCHECKED):
                    for widget, opt in self._row_widgets:
                        if event.ui_element is widget:
                            self.opts[opt.key] = (event.type == UI_CHECK_BOX_CHECKED)
                            break

                elif event.type == UI_DROP_DOWN_MENU_CHANGED:
                    for widget, opt in self._row_widgets:
                        if event.ui_element is widget:
                            self.opts[opt.key] = event.text
                            break

                elif event.type == UI_SELECTION_LIST_NEW_SELECTION:
                    if event.ui_element is self._cat_list:
                        self._commit()
                        self._category = event.text
                        self._build_rows()

            self._update_tooltip(mouse_pos)
            self._ui.update(1 / 60)
            self._draw_background(mouse_pos)
            self._ui.draw_ui(self._screen)
            pygame.display.flip()
            pygame.time.delay(16)
