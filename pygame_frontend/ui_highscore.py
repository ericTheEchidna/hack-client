"""High-score viewer for the hack2 pygame frontend.

Reads NetHack's `record` file (top-ten list).  The format is one entry per
line, space-separated:

    ver_major.ver_minor.patchlevel points dnum dlev maxlvl hp maxhp deaths
    deathdate birthdate uid role race gender align name,death

The trailing `name,death` is comma-separated and the only field that may
contain spaces.  All other fields are simple tokens.
"""

import os
from dataclasses import dataclass

import pygame
import pygame_gui
from pygame_gui import UI_BUTTON_PRESSED

from ui_chrome import C_OVERLAY, C_DLG_BG, C_BORDER, C_LABEL

# ── Dialog-specific colours ───────────────────────────────────────────────
C_TITLE   = (220, 220, 200)
C_HEADER  = (160, 160, 180)
C_ROW_FG  = (210, 210, 210)
C_ROW_ALT = (28,  28,  35)
C_RANK    = (180, 160,  90)
C_EMPTY   = (160, 160, 140)

# ── Layout ────────────────────────────────────────────────────────────────
DLG_W    = 720
DLG_H    = 460
PAD      = 16
ROW_H    = 22
HEADER_H = 60
BTN_H    = 28
BTN_W    = 80
BTN_PAD  = 8
FOOTER_H = BTN_H + BTN_PAD * 2

MAX_ROWS_VISIBLE = (DLG_H - HEADER_H - FOOTER_H - PAD * 2) // ROW_H


@dataclass
class HighScoreEntry:
    points:   int
    deathlev: int
    maxlvl:   int
    hp:       int
    maxhp:    int
    role:     str
    race:     str
    name:     str
    death:    str


def parse_record_file(path):
    """Return a list of HighScoreEntry, sorted highest-first.

    Returns [] if the file is missing or empty.
    """
    entries = []
    try:
        with open(path) as f:
            for raw_line in f:
                line = raw_line.rstrip("\n")
                if not line:
                    continue
                split_fields = line.split(None, 15)
                if len(split_fields) < 16:
                    continue
                fixed_fields = split_fields[:15]
                trailing = split_fields[15]
                if "," in trailing:
                    name, _, death = trailing.partition(",")
                else:
                    name, death = trailing, ""
                try:
                    points = int(fixed_fields[1])
                except ValueError:
                    continue
                entries.append(HighScoreEntry(
                    points=points,
                    deathlev=_safe_int(fixed_fields[3]),
                    maxlvl=_safe_int(fixed_fields[4]),
                    hp=_safe_int(fixed_fields[5]),
                    maxhp=_safe_int(fixed_fields[6]),
                    role=fixed_fields[11] if len(fixed_fields) > 11 else "?",
                    race=fixed_fields[12] if len(fixed_fields) > 12 else "?",
                    name=name,
                    death=death.strip(),
                ))
    except (FileNotFoundError, OSError):
        return []
    entries.sort(key=lambda e: e.points, reverse=True)
    return entries


def _safe_int(s):
    try:
        return int(s)
    except (ValueError, TypeError):
        return 0


# ── Dialog ────────────────────────────────────────────────────────────────
class HighScoreDialog:
    def __init__(self, screen, record_path):
        self._screen  = screen
        self._entries = parse_record_file(record_path)
        self._scroll  = 0

        self._title_font  = pygame.font.SysFont("monospace", 18, bold=True)
        self._header_font = pygame.font.SysFont("monospace", 12, bold=True)
        self._row_font    = pygame.font.SysFont("monospace", 13)

        sw, sh = screen.get_size()
        self._ox = (sw - DLG_W) // 2
        self._oy = (sh - DLG_H) // 2

        theme_path = os.path.join(os.path.dirname(__file__), "theme.json")
        self._ui = pygame_gui.UIManager(screen.get_size(), theme_path)

        footer_y = self._oy + DLG_H - FOOTER_H + BTN_PAD
        self._close_btn = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(
                self._ox + DLG_W - (BTN_W + BTN_PAD), footer_y, BTN_W, BTN_H),
            text="Close",
            manager=self._ui,
        )

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return

                self._ui.process_events(event)

                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_q):
                        return
                    elif event.key == pygame.K_UP:
                        self._scroll = max(0, self._scroll - 1)
                    elif event.key == pygame.K_DOWN:
                        self._scroll = min(
                            max(0, len(self._entries) - MAX_ROWS_VISIBLE),
                            self._scroll + 1)
                    elif event.key == pygame.K_PAGEUP:
                        self._scroll = max(0, self._scroll - MAX_ROWS_VISIBLE)
                    elif event.key == pygame.K_PAGEDOWN:
                        self._scroll = min(
                            max(0, len(self._entries) - MAX_ROWS_VISIBLE),
                            self._scroll + MAX_ROWS_VISIBLE)

                elif event.type == pygame.MOUSEWHEEL:
                    self._scroll = max(
                        0,
                        min(max(0, len(self._entries) - MAX_ROWS_VISIBLE),
                            self._scroll - event.y))

                elif event.type == UI_BUTTON_PRESSED:
                    if event.ui_element is self._close_btn:
                        return

            self._ui.update(1 / 60)
            self._draw()
            self._ui.draw_ui(self._screen)
            pygame.display.flip()
            pygame.time.delay(16)

    # ── Drawing ──────────────────────────────────────────────────────────

    def _draw(self):
        ox, oy = self._ox, self._oy
        s = self._screen

        overlay = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        overlay.fill(C_OVERLAY)
        s.blit(overlay, (0, 0))

        dlg = pygame.Surface((DLG_W, DLG_H))
        dlg.fill(C_DLG_BG)
        pygame.draw.rect(dlg, C_BORDER, (0, 0, DLG_W, DLG_H), 1)

        # Title
        title_surf = self._title_font.render("High Scores", True, C_TITLE)
        dlg.blit(title_surf, ((DLG_W - title_surf.get_width()) // 2, PAD))

        # Column headers
        columns = self._columns()
        header_y = HEADER_H
        for label, col_x, _ in columns:
            dlg.blit(self._header_font.render(label, True, C_HEADER), (col_x, header_y))
        pygame.draw.line(dlg, C_BORDER,
                         (PAD, header_y + 18), (DLG_W - PAD, header_y + 18))

        # Rows
        if not self._entries:
            empty = self._row_font.render(
                "No high score entries yet — go die heroically.", True, C_EMPTY)
            dlg.blit(empty, ((DLG_W - empty.get_width()) // 2, header_y + 60))
        else:
            row_y = header_y + 24
            visible = self._entries[self._scroll : self._scroll + MAX_ROWS_VISIBLE]
            for i, entry in enumerate(visible):
                if i % 2 == 1:
                    pygame.draw.rect(dlg, C_ROW_ALT,
                                     (PAD - 2, row_y - 2, DLG_W - PAD * 2 + 4, ROW_H))
                self._draw_row(dlg, entry, self._scroll + i + 1, row_y, columns)
                row_y += ROW_H

        # Scroll hint
        if len(self._entries) > MAX_ROWS_VISIBLE:
            hint_text = (f"{self._scroll + 1}–"
                         f"{min(self._scroll + MAX_ROWS_VISIBLE, len(self._entries))}"
                         f" of {len(self._entries)}  ↑↓ PgUp/PgDn")
            hint_surf = self._header_font.render(hint_text, True, C_LABEL)
            dlg.blit(hint_surf, (PAD, DLG_H - FOOTER_H + (FOOTER_H - hint_surf.get_height()) // 2))

        s.blit(dlg, (ox, oy))

    def _columns(self):
        return [
            ("#",     PAD,       "rank"),
            ("Score", PAD + 36,  "points"),
            ("Lv",    PAD + 116, "deathlev"),
            ("Class", PAD + 154, "role"),
            ("Race",  PAD + 210, "race"),
            ("Name",  PAD + 270, "name"),
            ("Cause", PAD + 410, "death"),
        ]

    def _draw_row(self, dlg, entry, rank, row_y, columns):
        for i, (_, col_x, key) in enumerate(columns):
            if key == "rank":
                txt, col = str(rank), C_RANK
            elif key == "points":
                txt, col = f"{entry.points:,}", C_ROW_FG
            else:
                txt, col = str(getattr(entry, key, "")), C_ROW_FG

            max_w = (columns[i + 1][1] - col_x - 6
                     if i < len(columns) - 1
                     else DLG_W - col_x - PAD)
            surf = self._row_font.render(txt, True, col)
            if surf.get_width() > max_w:
                avg = max(6, surf.get_width() // max(1, len(txt)))
                cut = max(1, max_w // avg - 1)
                surf = self._row_font.render(txt[:cut] + "…", True, col)
            dlg.blit(surf, (col_x, row_y))
