"""Equipment tooltip: data lookup and popup rendering for right-click info.

Loads nethack_equipment_tooltip_data.json once at import time and exposes:
  - EquipmentTooltip.lookup(clean_name) -> list[str] or None
  - EquipmentTooltip.draw_popup(surface, font, lines, anchor_pos, screen_w, screen_h)

Name matching strips enchantment (+N/-N), BUC words, and erosion prefixes before
doing a case-insensitive lookup against both the identified name and the
unidentified description stored in the JSON.
"""

import json
import os
import re

import pygame

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
C_TIP_BG     = (20,  22,  28)
C_TIP_BORDER = (90, 100, 130)
C_TIP_TITLE  = (220, 215, 170)
C_TIP_LABEL  = (130, 130, 120)
C_TIP_VALUE  = (200, 200, 180)
C_TIP_DIV    = (50,  55,  70)

# ---------------------------------------------------------------------------
# Path to data file (two directories up from this file, then config/)
# ---------------------------------------------------------------------------
_DATA_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "config",
    "nethack_equipment_tooltip_data.json"
)

# ---------------------------------------------------------------------------
# Name normalisation
# ---------------------------------------------------------------------------
_ENCHANT_RE = re.compile(r'^[+\-]\d+\s+')

_STRIP_PREFIXES = re.compile(
    r'^(blessed|uncursed|cursed|rustproof|poisoned|very|thoroughly|'
    r'rusty|corroded|burnt|rotted|eroded|fixed|partly|diluted)\s+',
    re.IGNORECASE,
)


def _normalize_name(name):
    """Return a lowercase, prefix-stripped version of an item name for lookup."""
    name = name.lower().strip()
    name = _ENCHANT_RE.sub("", name)
    # strip condition/BUC prefixes repeatedly (some items have several)
    changed = True
    while changed:
        stripped = _STRIP_PREFIXES.sub("", name)
        changed = stripped != name
        name = stripped
    return name.strip()


# ---------------------------------------------------------------------------
# Skill name pretty-printing
# ---------------------------------------------------------------------------
def _format_skill(skill_token):
    """Turn 'P_LONG_SWORD' or '-P_BOW' into a readable string."""
    token = skill_token.lstrip("-")
    if token.startswith("P_"):
        token = token[2:]
    return token.replace("_", " ").title()


# ---------------------------------------------------------------------------
# Damage type pretty-printing
# ---------------------------------------------------------------------------
_DAMAGE_TYPE_LABELS = {
    "PIERCE": "Pierce",
    "SLASH":  "Slash",
    "BLUNT":  "Blunt",
    "STNG":   "Sting",
    "EXPL":   "Explosion",
    "BURN":   "Fire",
    "ELEC":   "Lightning",
    "COLD":   "Cold",
    "ACID":   "Acid",
}


def _fmt_damage_type(flags):
    return " / ".join(_DAMAGE_TYPE_LABELS.get(f, f) for f in flags) if flags else "—"


# ---------------------------------------------------------------------------
# Tooltip line builders
# ---------------------------------------------------------------------------
def _weapon_lines(weapon):
    dmg_small = weapon.get("damage_small", 0)
    dmg_large = weapon.get("damage_large", 0)
    to_hit    = weapon.get("to_hit_bonus", 0)
    dmg_flags = weapon.get("damage_type_flags", [])
    skill     = weapon.get("skill", "")
    material  = weapon.get("material", "").replace("_", " ").title()
    weight    = weapon.get("weight", "?")
    cost      = weapon.get("cost", "?")
    bimanual  = weapon.get("bimanual", False)

    to_hit_str = ("+%d" % to_hit) if to_hit >= 0 else str(to_hit)

    lines = [
        ("Damage",    "1d%d / 1d%d  (sm/lg)" % (dmg_small, dmg_large)),
        ("To hit",    to_hit_str),
        ("Type",      _fmt_damage_type(dmg_flags)),
        ("Skill",     _format_skill(skill) if skill else "—"),
        ("Two-handed", "Yes" if bimanual else "No"),
        ("Material",  material or "—"),
        ("Weight",    str(weight)),
        ("Value",     "%d gp" % cost),
    ]
    return lines


def _armor_lines(armor):
    ac_bonus  = armor.get("stored_a_ac", 0)
    mc        = armor.get("magic_cancellation", 0)
    category  = armor.get("armor_category", "").replace("ARM_", "").replace("_", " ").title()
    material  = armor.get("material", "").replace("_", " ").title()
    weight    = armor.get("weight", "?")
    cost      = armor.get("cost", "?")
    delay     = armor.get("delay", 0)
    magical   = armor.get("magical", False)

    lines = [
        ("AC bonus",  "+%d" % ac_bonus),
        ("MC",        str(mc)),
        ("Category",  category or "—"),
        ("Put-on",    "%d turn%s" % (delay, "s" if delay != 1 else "")),
        ("Magical",   "Yes" if magical else "No"),
        ("Material",  material or "—"),
        ("Weight",    str(weight)),
        ("Value",     "%d gp" % cost),
    ]
    return lines


# ---------------------------------------------------------------------------
# Main class
# ---------------------------------------------------------------------------
class EquipmentTooltip:
    """Loads equipment data and renders right-click popups."""

    def __init__(self):
        self._weapons = {}   # normalized name -> weapon dict
        self._armors  = {}   # normalized name -> armor dict
        self._load()

    def _load(self):
        try:
            with open(_DATA_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except OSError:
            return

        for weapon in data.get("weapons", []):
            self._weapons[_normalize_name(weapon["name"])] = weapon

        for armor in data.get("armors", []):
            self._armors[_normalize_name(armor["name"])] = armor

    def lookup(self, item_name):
        """Return a list of (label, value) pairs for item_name, or None if unknown."""
        normalized = _normalize_name(item_name)
        if normalized in self._weapons:
            return ("weapon", item_name, _weapon_lines(self._weapons[normalized]))
        if normalized in self._armors:
            return ("armor", item_name, _armor_lines(self._armors[normalized]))
        return None

    def draw_popup(self, surface, font, tooltip_data, anchor_pos, screen_w, screen_h):
        """Draw the tooltip popup near anchor_pos, staying within the screen."""
        _kind, title, lines = tooltip_data

        padding   = 6
        line_h    = font.get_linesize()
        title_h   = line_h + padding
        divider_h = 1
        row_h     = line_h

        label_width = max((font.size(label)[0] for label, _val in lines), default=0)
        value_width = max((font.size(val)[0]   for _lbl, val  in lines), default=0)
        content_w   = label_width + padding * 2 + value_width
        title_w     = font.size(title)[0]
        popup_w     = max(content_w, title_w) + padding * 2
        popup_h     = title_h + divider_h + padding + len(lines) * row_h + padding

        # Position: try left of cursor, then right; try above, then below.
        cursor_x, cursor_y = anchor_pos
        popup_x = cursor_x - popup_w - 8
        if popup_x < 0:
            popup_x = cursor_x + 8
        popup_y = cursor_y - popup_h // 2
        popup_y = max(0, min(popup_y, screen_h - popup_h))

        rect = pygame.Rect(popup_x, popup_y, popup_w, popup_h)

        pygame.draw.rect(surface, C_TIP_BG, rect)
        pygame.draw.rect(surface, C_TIP_BORDER, rect, 1)

        # Title
        title_surf = font.render(title, True, C_TIP_TITLE)
        surface.blit(title_surf, (popup_x + padding, popup_y + padding // 2))

        # Divider
        div_y = popup_y + title_h
        pygame.draw.line(surface, C_TIP_DIV,
                         (popup_x + 2, div_y), (popup_x + popup_w - 3, div_y))

        # Rows
        row_y = div_y + padding
        for label, value in lines:
            surface.blit(font.render(label, True, C_TIP_LABEL),
                         (popup_x + padding, row_y))
            surface.blit(font.render(value, True, C_TIP_VALUE),
                         (popup_x + padding + label_width + padding, row_y))
            row_y += row_h
