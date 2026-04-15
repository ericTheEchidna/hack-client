"""Tombstone death screen for the hack2 pygame frontend.

Shown when the engine emits `< game.end ...` (player died, quit, escaped,
or ascended).  A blocking modal that draws the classic NetHack RIP graphic
with score, turn count, and cause of death.  Dismissed on any key.
"""

import os

import pygame

from ui_chrome import C_LABEL

# ── Colours ──────────────────────────────────────────────────────────────
C_BACKDROP   = (0,   0,   0,   200)
C_STONE      = (180, 180, 175)
C_STONE_DARK = (110, 110, 105)
C_GROUND     = (60,  45,  30)
C_GRASS      = (40,  90,  40)
C_TEXT       = (230, 220, 200)   # warm cream — readable on dark panel
C_TEXT_DIM   = (170, 160, 140)   # dimmer for secondary lines
C_HINT       = C_LABEL
C_TITLE      = (220,  60,  50)   # vivid red for R.I.P.
C_PANEL      = (0,   0,   0,   175)  # dark semi-transparent banner
C_PANEL_BORDER = (80, 60, 40)

_DEATH_IMAGE_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "images", "death.png")
)

# ── Layout ───────────────────────────────────────────────────────────────
STONE_W  = 460
STONE_H  = 320
LINE_H   = 20
PANEL_PAD_X = 32
PANEL_PAD_Y = 20


class DeathScreen:
    """Modal tombstone overlay.

    Construct with the parsed `game.end` params, call `run()` — blocks until
    the player presses any key, then returns.
    """

    def __init__(self, screen, game_end, bg_image=None):
        self._screen = screen
        self._score  = int(game_end.score) if game_end.score else 0
        self._turn   = int(game_end.turn)  if game_end.turn  else 0
        self._role   = game_end.role or "?"
        self._race   = game_end.race or "?"
        self._name   = game_end.name or "?"
        self._reason = game_end.reason or "(unknown)"
        self._font_big   = pygame.font.SysFont("monospace", 22, bold=True)
        self._font       = pygame.font.SysFont("monospace", 14)
        self._font_small = pygame.font.SysFont("monospace", 12)
        self._bg_image   = bg_image

    def run(self):
        """Block until any key/click; then return."""
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN:
                    return
            self._draw()
            pygame.time.delay(16)

    # ── Drawing ──────────────────────────────────────────────────────────

    def _draw(self):
        screen_width, screen_height = self._screen.get_size()

        # Background: death image or darkened fallback overlay
        if self._bg_image is not None:
            # Rescale if the window was resized since __init__
            if self._bg_image.get_size() != (screen_width, screen_height):
                self._bg_image = pygame.transform.scale(
                    self._bg_image, (screen_width, screen_height))
            self._screen.blit(self._bg_image, (0, 0))
            # Heavier tint so the image reads as atmosphere, not noise
            tint = pygame.Surface((screen_width, screen_height), pygame.SRCALPHA)
            tint.fill((0, 0, 0, 150))
            self._screen.blit(tint, (0, 0))
        else:
            overlay = pygame.Surface((screen_width, screen_height), pygame.SRCALPHA)
            overlay.fill(C_BACKDROP)
            self._screen.blit(overlay, (0, 0))

        # Stone position
        stone_x = (screen_width - STONE_W) // 2
        stone_y = (screen_height - STONE_H) // 2 - 20

        if self._bg_image is None:
            self._draw_ground(stone_x, stone_y)
            self._draw_stone(stone_x, stone_y)

        self._draw_inscription(stone_x, stone_y)
        self._draw_hint(screen_width, screen_height)

        pygame.display.flip()

    def _draw_ground(self, stone_x, stone_y):
        # Mound of dirt under the stone
        ground_top = stone_y + STONE_H - 30
        pygame.draw.ellipse(self._screen, C_GROUND,
                            (stone_x - 30, ground_top, STONE_W + 60, 80))
        # A few grass tufts
        for tuft_index in range(7):
            grass_x = stone_x + 20 + tuft_index * (STONE_W // 7)
            pygame.draw.line(self._screen, C_GRASS,
                             (grass_x,     ground_top + 8),
                             (grass_x - 3, ground_top + 2), 2)
            pygame.draw.line(self._screen, C_GRASS,
                             (grass_x + 4, ground_top + 8),
                             (grass_x + 7, ground_top + 2), 2)

    def _draw_stone(self, stone_x, stone_y):
        # Tombstone shape: rectangle with rounded top
        top_arc_h = 60
        body_top = stone_y + top_arc_h // 2
        body_rect = pygame.Rect(stone_x, body_top, STONE_W, STONE_H - top_arc_h // 2)
        pygame.draw.rect(self._screen, C_STONE, body_rect)
        # Rounded top
        pygame.draw.ellipse(self._screen, C_STONE,
                            (stone_x, stone_y, STONE_W, top_arc_h * 2))
        # Outline
        pygame.draw.rect(self._screen, C_STONE_DARK, body_rect, 3)
        pygame.draw.arc(self._screen, C_STONE_DARK,
                        (stone_x, stone_y, STONE_W, top_arc_h * 2),
                        0, 3.1416, 3)

    def _draw_inscription(self, stone_x, stone_y):
        center_x = stone_x + STONE_W // 2
        reason_lines = self._wrap(self._reason, STONE_W - PANEL_PAD_X * 2, self._font)

        # ── Measure total text block height ──────────────────────────────
        rip_h    = self._font_big.get_linesize()
        body_h   = (LINE_H            # name
                    + LINE_H          # role/race
                    + 12              # gap
                    + LINE_H * len(reason_lines)
                    + 12              # gap
                    + LINE_H          # score
                    + LINE_H)         # turn
        block_h  = rip_h + 16 + body_h

        # ── Dark panel behind the text ────────────────────────────────────
        panel_w = STONE_W
        panel_h = block_h + PANEL_PAD_Y * 2
        panel_x = stone_x
        panel_y = stone_y + 36
        panel   = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill(C_PANEL)
        self._screen.blit(panel, (panel_x, panel_y))
        pygame.draw.rect(self._screen, C_PANEL_BORDER,
                         (panel_x, panel_y, panel_w, panel_h), 1)

        # ── Text ─────────────────────────────────────────────────────────
        row_y = panel_y + PANEL_PAD_Y

        rip = self._font_big.render("✝  R . I . P .  ✝", True, C_TITLE)
        self._screen.blit(rip, (center_x - rip.get_width() // 2, row_y))
        row_y += rip_h + 16

        name_s = self._font.render(self._name, True, C_TEXT)
        self._screen.blit(name_s, (center_x - name_s.get_width() // 2, row_y))
        row_y += LINE_H

        role_s = self._font_small.render(
            f"the {self._race.title()} {self._role.title()}", True, C_TEXT_DIM)
        self._screen.blit(role_s, (center_x - role_s.get_width() // 2, row_y))
        row_y += LINE_H + 12

        for line in reason_lines:
            s = self._font.render(line, True, C_TEXT)
            self._screen.blit(s, (center_x - s.get_width() // 2, row_y))
            row_y += LINE_H

        row_y += 12

        score_s = self._font_small.render(f"Score:  {self._score:,}", True, C_TEXT_DIM)
        self._screen.blit(score_s, (center_x - score_s.get_width() // 2, row_y))
        row_y += LINE_H
        turn_s  = self._font_small.render(f"Turn:   {self._turn:,}", True, C_TEXT_DIM)
        self._screen.blit(turn_s,  (center_x - turn_s.get_width()  // 2, row_y))

    def _draw_hint(self, screen_width, screen_height):
        hint_surface = self._font_small.render(
            "Press any key to continue…", True, C_HINT)
        self._screen.blit(hint_surface,
                          ((screen_width - hint_surface.get_width()) // 2,
                           screen_height - 40))

    def _wrap(self, text, max_width, font):
        """Wrap text to lines that fit max_width in the given font."""
        words = text.split()
        lines = []
        current_line = ""
        for word in words:
            candidate = (current_line + " " + word).strip()
            if font.size(candidate)[0] <= max_width:
                current_line = candidate
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
        return lines or [""]
