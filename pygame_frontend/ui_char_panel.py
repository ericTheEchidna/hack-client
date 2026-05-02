"""Character sheet panel for hack2 pygame frontend.

Renders into the right panel rect supplied by Layout.  Three sections:
  - Stats: name/title, attributes, HP/Pw bars, AC, XL, gold, dlvl
  - Equipment slots: worn/wielded items keyed by owornmask bits
  - Inventory list: scrollable; category filter tabs; per-tab scroll memory

Call update_status(lines) and update_inventory(items) from main.py
whenever the engine sends new data.  draw() renders the current state.

Toggle with F2.
"""

from dataclasses import dataclass
import pygame
from bridge_ui.protocol import Inventory

# ---------------------------------------------------------------------------
# Worn-mask bits (prop.h W_* constants)
# ---------------------------------------------------------------------------
W_ARM    = 0x00000001
W_ARMC   = 0x00000002
W_ARMH   = 0x00000004
W_ARMS   = 0x00000008
W_ARMG   = 0x00000010
W_ARMF   = 0x00000020
W_ARMU   = 0x00000040   # undershirt
W_WEP    = 0x00000100
W_SWAPWEP= 0x00000400
W_AMUL   = 0x00010000
W_RINGL  = 0x00020000
W_RINGR  = 0x00040000
W_QUIVER = 0x00000200   # quivered/readied missile (NetHack 3.7 prop.h)

EQUIP_SLOTS = [
    ("Weapon",   W_WEP),
    ("Alt",      W_SWAPWEP),
    ("Armor",    W_ARM),
    ("Cloak",    W_ARMC),
    ("Helmet",   W_ARMH),
    ("Shield",   W_ARMS),
    ("Gloves",   W_ARMG),
    ("Boots",    W_ARMF),
    ("Shirt",    W_ARMU),
    ("Amulet",   W_AMUL),
    ("Ring L",   W_RINGL),
    ("Ring R",   W_RINGR),
    ("Quiver",   W_QUIVER),
]

# Short worn-location labels shown in the inventory list.
_WORN_LOCATION_SHORT_LABELS = {
    W_WEP:     "(wield)",
    W_SWAPWEP: "(alt)",
    W_ARM:     "(worn)",
    W_ARMC:    "(cloak)",
    W_ARMH:    "(helm)",
    W_ARMS:    "(shld)",
    W_ARMG:    "(glove)",
    W_ARMF:    "(boot)",
    W_ARMU:    "(shirt)",
    W_AMUL:    "(amul)",
    W_RINGL:   "(L ring)",
    W_RINGR:   "(R ring)",
    W_QUIVER:  "(quivr)",
}

# ---------------------------------------------------------------------------
# Paper-doll equipment grid layout (3 rows × 4 columns)
# None marks an intentionally empty cell.
# ---------------------------------------------------------------------------
#   col 0       col 1       col 2       col 3
#  [Amulet]   [Helmet]   [Quiver]   [ Shirt  ]   row 0
#  [Weapon]   [ Armor]   [Shield]   [    Alt ]   row 1
#  [Ring L]   [ Boots]   [Ring R]   [ Cloak  ]   row 2
PAPER_DOLL_GRID_ROWS    = 3
PAPER_DOLL_GRID_COLUMNS = 4

PAPER_DOLL_GRID = [
    [("Amulet", W_AMUL),  ("Helmet", W_ARMH),  ("Quiver", W_QUIVER), ("Shirt", W_ARMU)],
    [("Weapon", W_WEP),   ("Armor",  W_ARM),    ("Shield", W_ARMS),   ("Alt",   W_SWAPWEP)],
    [("Ring L", W_RINGL), ("Boots",  W_ARMF),   ("Ring R", W_RINGR),  ("Cloak", W_ARMC)],
]

# Scale factor applied to tile images inside paper-doll boxes.
PAPER_DOLL_TILE_SCALE = 2

# ---------------------------------------------------------------------------
# oclass constants (objclass.h)
# ---------------------------------------------------------------------------
CLS_WEAPON = 2
CLS_ARMOR  = 3
CLS_RING   = 4
CLS_TOOL   = 6
CLS_FOOD   = 7
CLS_POTION = 8
CLS_SCROLL = 9
CLS_BOOK   = 10   # spell book
CLS_WAND   = 11

# (label, cls, tile_index)  — tile_index None = render label text instead
# Tile indices: 789 + objects.txt tile serial number for a real (identified) item.
# Generics (791-800) look like ASCII chars; these use actual graphical tiles.
CATEGORY_TABS = [
    ("All",  None,       None),
    ("Wpn",  CLS_WEAPON, 823),   # dagger (serial 34)
    ("Arm",  CLS_ARMOR,  925),   # leather armor (serial 136)
    ("Food", CLS_FOOD,   1084),  # food ration (serial 295)
    ("Scrl", (CLS_SCROLL, CLS_BOOK), 1114),  # scroll ZELGO MER (serial 325)
    ("Pot",  CLS_POTION, 1089),  # pink potion (serial 300)
    ("Ring", CLS_RING,   977),   # ruby ring (serial 188)
    ("Wand", CLS_WAND,   1201),  # glass wand (serial 412)
    ("Tool", CLS_TOOL,   1012),  # skeleton key (serial 223)
]

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
C_PANEL_BG              = (28,  30,  35)
C_PANEL_HEADER          = (42,  48,  62)
C_PANEL_FG              = (215, 210, 190)
C_PANEL_DIM             = (130, 130, 120)
C_PANEL_DIVIDER         = (50,  55,  70)
C_BAR_BG                = (45,  45,  48)
C_HP_GREEN              = (100, 220, 100)
C_HP_YELLOW             = (220, 220,  80)
C_HP_RED                = (220,  80,  80)
C_PW_BLUE               = ( 80, 140, 220)
C_SLOT_EMPTY            = (32,  34,  40)
C_SLOT_FILL             = (45,  55,  78)
C_SLOT_LABEL            = (110, 115, 130)
C_SLOT_DIVIDER          = (38,  42,  52)
C_TAB_ACTIVE            = (65,  78, 120)
C_TAB_BG                = (36,  38,  46)
C_TAB_FOREGROUND        = (160, 160, 160)
C_TAB_FOREGROUND_ACTIVE = (220, 220, 210)
C_INVENTORY_ROW_A       = (30,  32,  38)
C_INVENTORY_ROW_B       = (26,  28,  34)
# BUC colours
C_BUC_BLESSED           = (255, 255, 255)   # bold white
C_BUC_UNCURSED          = (160, 160, 155)   # light grey
C_BUC_CURSED            = (210,  65,  65)   # red
C_BUC_UNKNOWN           = (205, 205, 185)   # same as default
C_SCROLLBAR_TRACK       = (35,  37,  44)
C_SCROLLBAR_THUMB       = (80,  90, 120)
C_STAT_IMPROVED         = (100, 220, 100)   # stat went up
C_STAT_WORSENED         = (220,  80,  80)   # stat went down


_BUC_STATUS_COLORS = {
    "blessed":  C_BUC_BLESSED,
    "uncursed": C_BUC_UNCURSED,
    "cursed":   C_BUC_CURSED,
}

def _get_buc_status_color(buc_status):
    """Map a BUC string from the protocol to its display colour."""
    return _BUC_STATUS_COLORS.get(buc_status, C_BUC_UNKNOWN)


def _item_display_name(item):
    """Return a display name for an InvItem that includes erosion and enchantment.

    Prefers item.name (doname) over item.clean_name (xname) because doname
    includes rust/erosion prefixes and enchantment (+N/-N), which xname omits.
    Strips the leading article (a/an/the) and trailing worn-status parenthetical
    produced by doname (e.g. "(being worn)", "(wielded)").
    """
    name = item.name
    if name:
        for art in ("an ", "a ", "the "):
            if name.lower().startswith(art):
                name = name[len(art):]
                break
        paren = name.rfind(" (")
        if paren >= 0:
            name = name[:paren]
        if name:
            return name
    return item.clean_name


# ── Player condition display ──────────────────────────────────────────────────

# Colour for each condition tag.  Ungrouped → C_PANEL_DIM fallback.
_CONDITION_COLORS = {
    # Lethal / severe — red
    "stoned":     (220,  80,  80),
    "slimed":     (220,  80,  80),
    "strangled":  (220,  80,  80),
    "foodpois":   (220,  80,  80),
    "termill":    (220,  80,  80),
    "weak":       (220,  80,  80),
    "fainting":   (220,  80,  80),
    "overloaded": (220,  80,  80),
    # Serious — orange
    "strained":   (220, 140,  60),
    "overtaxed":  (220, 140,  60),
    # Problematic — yellow
    "blind":      (220, 200,  60),
    "deaf":       (220, 200,  60),
    "stunned":    (220, 200,  60),
    "confused":   (220, 200,  60),
    "halluc":     (220, 200,  60),
    "hungry":     (220, 200,  60),
    "burdened":   (220, 200,  60),
    "stressed":   (220, 200,  60),
    # Neutral / informational — dim
    "satiated":   (130, 130, 120),
    "invisible":  (130, 130, 120),
    "levitating": (130, 130, 120),
    "flying":     (130, 130, 120),
    "riding":     (130, 130, 120),
}

# Display order: most urgent first (mirrors botl.c ordering).
_CONDITION_DISPLAY_ORDER = {condition: index for index, condition in enumerate([
    "stoned", "slimed", "strangled", "foodpois", "termill",
    "fainting", "weak", "overloaded", "overtaxed", "strained",
    "stressed", "burdened", "hungry", "satiated",
    "blind", "deaf", "stunned", "confused", "halluc",
    "invisible", "levitating", "flying", "riding",
])}


# Stats where *lower* is better (AC); all others higher is better.
_STATS_WHERE_LOWER_IS_BETTER = {"ac"}

# Stat keys tracked for highlight; mapped from panel key to comparator key.
_STAT_KEYS_TRACKED_FOR_HIGHLIGHT = {"st", "dx", "co", "in_", "wi", "ch", "ac", "xp", "hpmax", "pwmax"}

STAT_HIGHLIGHT_DURATION_TURNS = 10


@dataclass
class StatHighlight:
    baseline_value: int           # value before the highlight began
    turn_number_when_changed: int # turn when the change was detected
    highlight_color: tuple        # C_STAT_IMPROVED or C_STAT_WORSENED


def _stat_change_is_improvement(stat_key, old_value, new_value):
    """Return True if the change is an improvement for this stat."""
    value_increased = new_value > old_value
    return not value_increased if stat_key in _STATS_WHERE_LOWER_IS_BETTER else value_increased


def _draw_section_header(surface, font, x, y, width, label, padding=4):
    """Draw a filled header bar with a label; returns the y below it."""
    line_h = font.get_linesize()
    bar_h = line_h + padding * 2
    pygame.draw.rect(surface, C_PANEL_HEADER, (x, y, width, bar_h))
    surface.blit(font.render(label, True, C_PANEL_FG), (x + padding, y + padding))
    return y + bar_h


def _draw_fill_bar(surface, rect, current_value, maximum_value, full_color, empty_color=C_BAR_BG):
    """Draw a horizontal fill bar where current_value is clamped to maximum_value."""
    pygame.draw.rect(surface, empty_color, rect)
    if maximum_value > 0 and current_value >= 0:
        fill_width = max(1, int(rect.width * min(current_value, maximum_value) / maximum_value))
        pygame.draw.rect(surface, full_color, (rect.x, rect.y, fill_width, rect.height))


def _draw_scrollbar(surface, rect, total_item_count, visible_row_count, scroll_offset):
    """Draw a minimal scrollbar inside rect."""
    if total_item_count <= visible_row_count:
        return
    pygame.draw.rect(surface, C_SCROLLBAR_TRACK, rect)
    thumb_height = max(8, int(rect.height * visible_row_count / total_item_count))
    thumb_y_position = rect.y + int(
        (rect.height - thumb_height) * scroll_offset / max(1, total_item_count - visible_row_count)
    )
    pygame.draw.rect(surface, C_SCROLLBAR_THUMB,
                     pygame.Rect(rect.x, thumb_y_position, rect.width, thumb_height),
                     border_radius=2)


class CharPanel:
    def __init__(self, layout, tiles):
        self._layout                        = layout
        self._tiles                         = tiles
        self._stats                         = None          # PlayerStats from protocol
        self._inv                           = Inventory()
        self._active_category_filter        = None          # current category filter
        self._scroll_offset_per_category    = {}            # {category_key: scroll_offset} — persists per tab
        self._tab_click_regions             = []            # [(pygame.Rect, cls)] filled during draw
        self._inventory_row_click_regions   = []            # [(pygame.Rect, InvItem)] filled during draw
        self._equipment_slot_click_regions  = []            # [(pygame.Rect, InvItem | None)] filled during draw
        self._last_seen_stat_values         = {}            # last-seen stat values for diffing
        self._stat_highlight_history        = {}            # {key: StatHighlight}

    def update_layout(self, layout):
        self._layout = layout

    def reset_stat_highlights(self):
        """Clear stat history — call on New Game / Restart so turn-0 diffs don't flash."""
        self._last_seen_stat_values  = {}
        self._stat_highlight_history = {}

    def update_status(self, stats, current_turn=0):
        self._stats = stats
        for stat_key in _STAT_KEYS_TRACKED_FOR_HIGHLIGHT:
            new_value      = getattr(stats, stat_key, 0)
            previous_value = self._last_seen_stat_values.get(stat_key)
            if previous_value is None:
                # First update — seed without highlighting
                self._last_seen_stat_values[stat_key] = new_value
                continue
            if new_value == previous_value:
                continue
            # Value changed — check for revert to the original baseline first
            existing_highlight = self._stat_highlight_history.get(stat_key)
            if existing_highlight and existing_highlight.baseline_value == new_value:
                del self._stat_highlight_history[stat_key]
            else:
                new_highlight_color = (
                    C_STAT_IMPROVED
                    if _stat_change_is_improvement(stat_key, previous_value, new_value)
                    else C_STAT_WORSENED
                )
                baseline_value = (existing_highlight.baseline_value
                                  if existing_highlight else previous_value)
                self._stat_highlight_history[stat_key] = StatHighlight(
                    baseline_value, current_turn, new_highlight_color
                )
            self._last_seen_stat_values[stat_key] = new_value

    def update_inventory(self, inventory):
        self._inv = inventory
        # Don't reset scroll — preserve per-tab positions

    # ── Public: event handling ───────────────────────────────────────────────

    def handle_mouse_click(self, click_position):
        mouse_x, mouse_y = click_position
        for tab_rect, tab_category_filter in self._tab_click_regions:
            if tab_rect.collidepoint(mouse_x, mouse_y):
                self._active_category_filter = tab_category_filter
                return True
        return False

    def scroll_inventory_list(self, scroll_delta):
        current_offset = self._scroll_offset_per_category.get(self._active_category_filter, 0)
        self._scroll_offset_per_category[self._active_category_filter] = max(0, current_offset + scroll_delta)

    def item_at_screen_position(self, screen_position):
        """Return the InvItem under screen_position (inventory list or equipment slot), or None."""
        for row_rect, inventory_item in self._inventory_row_click_regions:
            if inventory_item is not None and row_rect.collidepoint(screen_position):
                return inventory_item
        for slot_rect, equipped_item in self._equipment_slot_click_regions:
            if equipped_item is not None and slot_rect.collidepoint(screen_position):
                return equipped_item
        return None

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _get_stat_highlight_color(self, stat_key, current_turn):
        """Return the active highlight colour for a stat key, or None if expired."""
        highlight_entry = self._stat_highlight_history.get(stat_key)
        if highlight_entry is None:
            return None
        if current_turn - highlight_entry.turn_number_when_changed >= STAT_HIGHLIGHT_DURATION_TURNS:
            del self._stat_highlight_history[stat_key]
            return None
        return highlight_entry.highlight_color

    def _get_worn_item_for_slot_mask(self, worn_mask):
        return self._inv.worn_item(worn_mask)

    # ── Drawing ──────────────────────────────────────────────────────────────

    def draw(self, surface, font, current_turn=0):
        layout               = self._layout
        panel_left_x         = layout.char_x
        panel_top_y          = layout.char_y
        panel_total_width    = layout.char_w
        panel_total_height   = layout.char_h
        line_height          = font.get_linesize()
        padding              = 4
        scrollbar_pixel_width = 6

        # Divide into 3 equal columns.
        column_width          = panel_total_width // 3
        stats_column_x        = panel_left_x
        equipment_column_x    = panel_left_x + column_width
        inventory_column_x    = panel_left_x + 2 * column_width
        inventory_column_width = panel_total_width - 2 * column_width   # absorbs any rounding remainder

        # Background and borders.
        pygame.draw.rect(surface, C_PANEL_BG,
                         (panel_left_x, panel_top_y, panel_total_width, panel_total_height))
        pygame.draw.line(surface, C_PANEL_DIVIDER,
                         (panel_left_x, panel_top_y),
                         (panel_left_x + panel_total_width, panel_top_y))
        pygame.draw.line(surface, C_PANEL_DIVIDER,
                         (equipment_column_x, panel_top_y),
                         (equipment_column_x, panel_top_y + panel_total_height))
        pygame.draw.line(surface, C_PANEL_DIVIDER,
                         (inventory_column_x, panel_top_y),
                         (inventory_column_x, panel_top_y + panel_total_height))

        stats = self._stats
        if stats is None:
            return

        # ── Stats (left column) ───────────────────────────────────────────────
        current_draw_y = panel_top_y

        current_draw_y = _draw_section_header(
            surface, font, stats_column_x, current_draw_y, column_width, "Character", padding)

        # Name and title
        surface.blit(font.render(stats.name[:28], True, C_PANEL_FG),
                     (stats_column_x + padding, current_draw_y))
        current_draw_y += line_height
        title_text = stats.title.split("  ")[0].strip()
        if title_text:
            surface.blit(font.render(title_text[:28], True, C_PANEL_DIM),
                         (stats_column_x + padding, current_draw_y))
        current_draw_y += line_height + 3

        # Two-column grid: each column has a left-aligned label and a
        # right-aligned value.  Positions are fixed pixel offsets so values
        # always align regardless of their width.
        half_column_width        = (column_width - padding * 2) // 2
        left_column_label_x      = stats_column_x + padding
        left_column_value_right_x  = stats_column_x + padding + half_column_width - padding
        right_column_label_x     = stats_column_x + padding + half_column_width
        right_column_value_right_x = stats_column_x + column_width - padding

        def _render_stat_pair(left_label, left_stat_key, left_value_text,
                              right_label, right_stat_key, right_value_text):
            for stat_label, stat_key, stat_value_text, label_draw_x, value_right_edge_x in (
                (left_label,  left_stat_key,  left_value_text,
                 left_column_label_x,  left_column_value_right_x),
                (right_label, right_stat_key, right_value_text,
                 right_column_label_x, right_column_value_right_x),
            ):
                highlight_color = self._get_stat_highlight_color(stat_key, current_turn)
                surface.blit(font.render(stat_label, True, highlight_color or C_PANEL_DIM),
                             (label_draw_x, current_draw_y))
                value_text_surface = font.render(stat_value_text, True,
                                                 highlight_color or C_PANEL_FG)
                surface.blit(value_text_surface,
                             (value_right_edge_x - value_text_surface.get_width(), current_draw_y))

        def _render_section_divider():
            pygame.draw.line(surface, C_PANEL_DIVIDER,
                             (stats_column_x + padding, current_draw_y),
                             (stats_column_x + column_width - padding, current_draw_y))

        # ── Attributes ───────────────────────────────────────────────────────
        from bridge_ui.protocol import st_display
        _render_stat_pair("St", "st",  st_display(stats.st), "In", "in_", str(stats.in_))
        current_draw_y += line_height
        _render_stat_pair("Dx", "dx",  str(stats.dx),        "Wi", "wi",  str(stats.wi))
        current_draw_y += line_height
        _render_stat_pair("Co", "co",  str(stats.co),        "Ch", "ch",  str(stats.ch))
        current_draw_y += line_height + 2

        _render_section_divider()
        current_draw_y += 4

        # ── Secondary stats ───────────────────────────────────────────────────
        xp_display_text = ("%d/%d" % (stats.xp, stats.xp_pts) if stats.xp_pts else str(stats.xp))
        _render_stat_pair("AC",   "ac", str(stats.ac),    "XP",   "xp", xp_display_text)
        current_draw_y += line_height
        _render_stat_pair("Dlvl", "",   str(stats.dlvl),  "Gold", "",   str(self._inv.gold))
        current_draw_y += line_height
        if stats.time:
            time_text_surface = font.render("T: %d" % stats.time, True, C_PANEL_DIM)
            surface.blit(time_text_surface, (stats_column_x + padding, current_draw_y))
            current_draw_y += line_height
        current_draw_y += 2

        _render_section_divider()
        current_draw_y += 4

        # ── HP / Pw bars ──────────────────────────────────────────────────────
        bar_row_height    = line_height + 2
        bar_total_width   = column_width - padding * 2 - scrollbar_pixel_width
        bar_label_pixel_width = font.size("HP ")[0]

        hp_fill_fraction = stats.hp / max(stats.hpmax, 1)
        hp_bar_color = (C_HP_GREEN if hp_fill_fraction >= 0.75 else
                        (C_HP_YELLOW if hp_fill_fraction >= 0.40 else C_HP_RED))
        hp_label_color = self._get_stat_highlight_color("hpmax", current_turn) or hp_bar_color
        surface.blit(font.render("HP", True, hp_label_color),
                     (stats_column_x + padding, current_draw_y))
        _draw_fill_bar(surface,
                       pygame.Rect(stats_column_x + padding + bar_label_pixel_width,
                                   current_draw_y + 2,
                                   bar_total_width - bar_label_pixel_width,
                                   bar_row_height - 4),
                       stats.hp, stats.hpmax, hp_bar_color)
        hp_fraction_text_surface = font.render("%d/%d" % (stats.hp, stats.hpmax), True, C_PANEL_BG)
        surface.blit(hp_fraction_text_surface,
                     (stats_column_x + padding + bar_label_pixel_width + 2, current_draw_y + 2))
        current_draw_y += bar_row_height

        pw_label_color = self._get_stat_highlight_color("pwmax", current_turn) or C_PW_BLUE
        surface.blit(font.render("Pw", True, pw_label_color),
                     (stats_column_x + padding, current_draw_y))
        _draw_fill_bar(surface,
                       pygame.Rect(stats_column_x + padding + bar_label_pixel_width,
                                   current_draw_y + 2,
                                   bar_total_width - bar_label_pixel_width,
                                   bar_row_height - 4),
                       stats.pw, stats.pwmax, C_PW_BLUE)
        pw_fraction_text_surface = font.render("%d/%d" % (stats.pw, stats.pwmax), True, C_PANEL_BG)
        surface.blit(pw_fraction_text_surface,
                     (stats_column_x + padding + bar_label_pixel_width + 2, current_draw_y + 2))
        current_draw_y += bar_row_height + 4

        # ── Conditions ────────────────────────────────────────────────────────
        if stats.props:
            sorted_conditions  = sorted(stats.props,
                                        key=lambda condition: _CONDITION_DISPLAY_ORDER.get(condition, 99))
            condition_cursor_x = stats_column_x + padding
            for condition_name in sorted_conditions:
                condition_text_color   = _CONDITION_COLORS.get(condition_name, C_PANEL_DIM)
                condition_text_surface = font.render(condition_name, True, condition_text_color)
                if condition_cursor_x + condition_text_surface.get_width() > stats_column_x + column_width - padding:
                    condition_cursor_x = stats_column_x + padding
                    current_draw_y += line_height
                surface.blit(condition_text_surface, (condition_cursor_x, current_draw_y))
                condition_cursor_x += condition_text_surface.get_width() + padding

        # ── Equipment (middle column) — paper-doll grid ──────────────────────
        current_draw_y = panel_top_y

        current_draw_y = _draw_section_header(
            surface, font, equipment_column_x, current_draw_y, column_width, "Equipment", padding)

        from ui_tileset import TILE_W, TILE_H
        scaled_tile_size     = TILE_W * PAPER_DOLL_TILE_SCALE   # square tiles
        grid_available_height = (panel_top_y + panel_total_height) - current_draw_y
        box_pixel_width      = column_width // PAPER_DOLL_GRID_COLUMNS
        box_pixel_height     = grid_available_height // PAPER_DOLL_GRID_ROWS

        self._equipment_slot_click_regions = []
        for grid_row_index, grid_row in enumerate(PAPER_DOLL_GRID):
            for grid_col_index, slot_definition in enumerate(grid_row):
                box_left_x = equipment_column_x + grid_col_index * box_pixel_width
                box_top_y  = current_draw_y + grid_row_index * box_pixel_height
                box_rect   = pygame.Rect(box_left_x, box_top_y, box_pixel_width, box_pixel_height)

                slot_label, worn_mask = slot_definition
                equipped_item = self._get_worn_item_for_slot_mask(worn_mask)

                slot_background_color = C_SLOT_FILL if equipped_item else C_SLOT_EMPTY
                pygame.draw.rect(surface, slot_background_color, box_rect)
                pygame.draw.rect(surface, C_SLOT_DIVIDER, box_rect, 1)

                self._equipment_slot_click_regions.append((box_rect, equipped_item))

                # Slot label centred at top of box
                slot_label_surface = font.render(slot_label, True, C_SLOT_LABEL)
                slot_label_x = box_left_x + (box_pixel_width - slot_label_surface.get_width()) // 2
                surface.blit(slot_label_surface, (slot_label_x, box_top_y + 2))

                if equipped_item:
                    # Tile: centred in the space between the label and the name row
                    tile_area_top_y    = box_top_y + line_height + 4
                    tile_area_bottom_y = box_top_y + box_pixel_height - line_height - 4
                    tile_center_y      = (tile_area_top_y + tile_area_bottom_y) // 2
                    tile_blit_x = box_left_x + (box_pixel_width - scaled_tile_size) // 2
                    tile_blit_y = tile_center_y - scaled_tile_size // 2
                    raw_tile_surface    = self._tiles.get_tile(equipped_item.tile)
                    scaled_tile_surface = pygame.transform.scale(
                        raw_tile_surface, (scaled_tile_size, scaled_tile_size)
                    )
                    surface.blit(scaled_tile_surface, (tile_blit_x, tile_blit_y))

                    # Item name centred at bottom of box
                    item_display_name = _item_display_name(equipped_item)
                    item_buc_color    = _get_buc_status_color(equipped_item.buc)
                    max_name_pixel_width = box_pixel_width - 4
                    while item_display_name and font.size(item_display_name)[0] > max_name_pixel_width:
                        item_display_name = item_display_name[:-1]
                    item_name_surface = font.render(item_display_name, True, item_buc_color)
                    item_name_x = box_left_x + (box_pixel_width - item_name_surface.get_width()) // 2
                    item_name_y = box_top_y + box_pixel_height - line_height - 2
                    surface.blit(item_name_surface, (item_name_x, item_name_y))

        # ── Inventory (right column) ──────────────────────────────────────────
        current_draw_y = panel_top_y

        current_draw_y = _draw_section_header(
            surface, font, inventory_column_x, current_draw_y, inventory_column_width, "Inventory", padding)

        # Category tabs
        self._tab_click_regions = []
        from ui_tileset import TILE_W, TILE_H
        tab_row_height    = max(line_height + 2, TILE_H + 2)
        tile_display_size = TILE_H
        tab_cursor_x      = inventory_column_x
        current_tab_row_y = current_draw_y
        for tab_label, tab_class_filter, tab_tile_index in CATEGORY_TABS:
            tab_pixel_width = (tile_display_size + padding * 2 if tab_tile_index is not None
                               else font.size(tab_label)[0] + padding * 2)
            if tab_cursor_x + tab_pixel_width > inventory_column_x + inventory_column_width:
                tab_cursor_x      = inventory_column_x
                current_tab_row_y += tab_row_height
            tab_hit_rect = pygame.Rect(tab_cursor_x, current_tab_row_y,
                                       tab_pixel_width, tab_row_height)
            tab_is_active = (
                (tab_class_filter == self._active_category_filter)
                if not isinstance(tab_class_filter, tuple)
                else (self._active_category_filter == tab_class_filter)
            )
            pygame.draw.rect(surface, C_TAB_ACTIVE if tab_is_active else C_TAB_BG, tab_hit_rect)
            if tab_tile_index is not None:
                tile_surface        = self._tiles.get_tile(tab_tile_index)
                tile_vertical_offset = (tab_row_height - tile_display_size) // 2
                tile_blit_x         = tab_cursor_x + (tab_pixel_width - tile_display_size) // 2
                tile_blit_y         = current_tab_row_y + tile_vertical_offset
                tile_frame_rect     = pygame.Rect(tile_blit_x - 1, tile_blit_y - 1,
                                                  tile_display_size + 2, tile_display_size + 2)
                tile_frame_color    = (90, 100, 140) if tab_is_active else (60, 65, 80)
                pygame.draw.rect(surface, tile_frame_color, tile_frame_rect)
                surface.blit(tile_surface, (tile_blit_x, tile_blit_y))
            else:
                surface.blit(
                    font.render(tab_label, True,
                                C_TAB_FOREGROUND_ACTIVE if tab_is_active else C_TAB_FOREGROUND),
                    (tab_cursor_x + padding,
                     current_tab_row_y + (tab_row_height - line_height) // 2)
                )
            self._tab_click_regions.append((tab_hit_rect, tab_class_filter))
            tab_cursor_x += tab_pixel_width
        current_draw_y = current_tab_row_y + tab_row_height + 2

        # Scrollable list
        filtered_items         = self._inv.filtered(self._active_category_filter)
        list_top_y             = current_draw_y
        list_pixel_height      = (panel_top_y + panel_total_height) - list_top_y
        max_visible_rows       = max(1, list_pixel_height // line_height)
        total_item_count       = len(filtered_items)
        maximum_scroll_offset  = max(0, total_item_count - max_visible_rows)

        current_scroll_offset = min(
            self._scroll_offset_per_category.get(self._active_category_filter, 0),
            maximum_scroll_offset
        )
        self._scroll_offset_per_category[self._active_category_filter] = current_scroll_offset

        self._inventory_row_click_regions = []
        surface.set_clip(pygame.Rect(inventory_column_x, list_top_y,
                                     inventory_column_width, list_pixel_height))
        visible_items = filtered_items[current_scroll_offset:current_scroll_offset + max_visible_rows]
        for row_index, inventory_item in enumerate(visible_items):
            row_background_color = C_INVENTORY_ROW_A if row_index % 2 == 0 else C_INVENTORY_ROW_B
            row_rect = pygame.Rect(inventory_column_x, current_draw_y,
                                   inventory_column_width - scrollbar_pixel_width - 1, line_height)
            pygame.draw.rect(surface, row_background_color, row_rect)
            self._inventory_row_click_regions.append((row_rect, inventory_item))

            slot_letter_char = chr(inventory_item.slot) if isinstance(inventory_item.slot, int) else inventory_item.slot

            # BUC colour; full word prefix when status is known
            item_buc_color   = _get_buc_status_color(inventory_item.buc)
            buc_status_prefix = inventory_item.buc if inventory_item.buc != "unknown" else ""

            # Worn location label (right-aligned)
            worn_location_label = ""
            for _, worn_mask in EQUIP_SLOTS:
                if inventory_item.worn & worn_mask:
                    worn_location_label = _WORN_LOCATION_SHORT_LABELS.get(worn_mask, "")
                    break

            # Full name: [buc word] [quantity] item-name
            item_base_display_name = inventory_item.clean_name or inventory_item.name
            if inventory_item.quan > 1:
                item_base_display_name = "%d %s" % (inventory_item.quan, item_base_display_name)
            item_display_name = ("%s %s" % (buc_status_prefix, item_base_display_name)).strip()

            slot_letter_surface = font.render(slot_letter_char + " ", True, C_PANEL_DIM)
            worn_label_surface  = (font.render(" " + worn_location_label, True, C_PANEL_DIM)
                                   if worn_location_label else None)

            item_name_start_x    = inventory_column_x + padding + slot_letter_surface.get_width()
            list_content_right_x = inventory_column_x + inventory_column_width - scrollbar_pixel_width - padding
            available_name_width = (list_content_right_x - item_name_start_x
                                    - (worn_label_surface.get_width() if worn_label_surface else 0))

            while item_display_name and font.size(item_display_name)[0] > available_name_width:
                item_display_name = item_display_name[:-1]

            surface.blit(slot_letter_surface, (inventory_column_x + padding, current_draw_y))
            surface.blit(font.render(item_display_name, True, item_buc_color),
                         (item_name_start_x, current_draw_y))
            if worn_label_surface:
                surface.blit(worn_label_surface,
                             (list_content_right_x - worn_label_surface.get_width(), current_draw_y))

            current_draw_y += line_height
        surface.set_clip(None)

        if total_item_count > max_visible_rows:
            scrollbar_rect = pygame.Rect(
                inventory_column_x + inventory_column_width - scrollbar_pixel_width - 1,
                list_top_y, scrollbar_pixel_width, list_pixel_height
            )
            _draw_scrollbar(surface, scrollbar_rect,
                            total_item_count, max_visible_rows, current_scroll_offset)
