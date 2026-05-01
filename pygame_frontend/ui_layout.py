"""Dynamic layout calculator for the hack2 pygame frontend.

All panel geometry is derived from the window size and two flags.
Import Layout and rebuild it whenever the window is resized or the
debug/panel flags change.  Use layout.* properties everywhere instead
of hardcoded constants.
"""

from ui_tileset import TILE_W, TILE_H

MAP_COLS    = 80
MAP_ROWS    = 21
MENU_H      = 24
STATUS_H    = 38
MSG_H       = 160
CHAR_H      = 260   # height of the bottom char-sheet strip (3 sections side-by-side)
CHAR_GAP    = 8     # gap above the char-sheet strip
PANEL_W_DEFAULT = 280    # right-panel width when active


class Layout:
    def __init__(self, win_w, win_h, show_debug=True, show_panel=True):
        self.show_debug = show_debug
        self.show_panel = show_panel

        # Right panel — now shows the protocol log (show_debug).
        min_w = MAP_COLS * TILE_W + PANEL_W_DEFAULT
        self.panel_w = PANEL_W_DEFAULT if (show_debug and win_w >= min_w) else 0
        self.panel_x = win_w - self.panel_w

        # Map — left side, fixed tile dimensions.
        self.map_x  = 0
        self.map_y  = MENU_H
        self.map_w  = max(MAP_COLS * TILE_W, win_w - self.panel_w)
        self.map_h  = MAP_ROWS * TILE_H

        self.menu_h   = MENU_H
        # Status strip hidden when the char-sheet panel is showing (redundant).
        self.status_h = 0 if show_panel else STATUS_H
        self.msg_h    = MSG_H
        _gap          = CHAR_GAP if show_panel else 0
        self.char_h   = CHAR_H if show_panel else 0

        self.status_y = self.map_y + self.map_h
        self.msg_y    = self.status_y + self.status_h
        self.char_y   = self.msg_y + self.msg_h + _gap

        # Char-sheet strip occupies the full left-column width, split into 3.
        self.char_x = 0
        self.char_w = self.map_w   # finalised below after content_w is set

        self.win_w = win_w
        self.win_h = MENU_H + self.map_h + STATUS_H + MSG_H + _gap + self.char_h

        # Right panel — full height below the menu bar.
        self.panel_y = MENU_H
        self.panel_h = self.win_h - MENU_H

        # Width of the left content column (map, status, msg, char).
        self.content_w = self.map_w
        self.char_w    = self.content_w
