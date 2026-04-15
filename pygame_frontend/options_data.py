"""Known NetHack options, grouped by category."""

from dataclasses import dataclass, field


@dataclass
class OptionDef:
    key: str
    type: str                # "bool", "str", or "enum"
    default: object          # bool, str, or other matching type
    category: str
    desc: str
    choices: list = field(default_factory=list)
    choice_desc: dict = field(default_factory=dict)


OPTIONS = [
    # ── Identity ────────────────────────────────────────────────────────────
    OptionDef("name",      "str",  "",       "Identity",
              "Character name (leave blank to be asked on start)"),
    OptionDef("race",      "enum", "ask",    "Identity",
              "Starting race",
              choices=["ask", "human", "elf", "dwarf", "gnome", "orc"]),
    OptionDef("role",      "enum", "ask",    "Identity",
              "Starting role (class)",
              choices=["ask", "random", "Archeologist", "Barbarian", "Caveman", "Healer",
                       "Knight", "Monk", "Priest", "Rogue", "Ranger", "Samurai",
                       "Tourist", "Valkyrie", "Wizard"]),
    OptionDef("gender",    "enum", "ask",    "Identity",
              "Character gender",
              choices=["ask", "random", "male", "female"]),
    OptionDef("align",     "enum", "ask",    "Identity",
              "Starting alignment",
              choices=["ask", "random", "lawful", "neutral", "chaotic"]),
    OptionDef("dogname",   "str",  "",       "Identity",
              "Name for your starting dog"),
    OptionDef("catname",   "str",  "",       "Identity",
              "Name for your starting cat"),
    OptionDef("fruit",     "str",  "slime mold", "Identity",
              "Name of the fruit in the dungeon"),

    # ── Gameplay ─────────────────────────────────────────────────────────────
    OptionDef("autopickup",  "bool", True,  "Gameplay",
              "Automatically pick up items you walk over"),
    OptionDef("pickup_types","str",  "$",   "Gameplay",
              "Item classes to autopickup (e.g. $!?/ for gold, potions, scrolls, wands)"),
    OptionDef("autodig",    "bool", False,  "Gameplay",
              "Automatically dig through soft walls when moving into them"),
    OptionDef("confirm",    "bool", True,   "Gameplay",
              "Ask for confirmation before dangerous actions"),
    OptionDef("safe_pet",   "bool", True,   "Gameplay",
              "Prevent attacking your pet accidentally"),
    OptionDef("sortloot",   "enum", "full", "Gameplay",
              "How to sort items in selection menus",
              choices=["none", "loot", "full"],
              choice_desc={
                  "none": "No sorting — items appear in pickup order",
                  "loot": "Sort only pickup/container menus; inventory stays unsorted",
                  "full": "Sort every item menu (inventory, drop, pickup, loot)",
              }),
    OptionDef("menustyle",  "enum", "full", "Gameplay",
              "How selection prompts are presented",
              choices=["traditional", "combination", "full", "partial"],
              choice_desc={
                  "traditional": "Text prompt asks a letter (e.g. 'what to wear? [abc]')",
                  "combination":  "Letter prompt first; press '*' to pop up a menu window",
                  "full":         "Always open a full menu window (recommended for tiles)",
                  "partial":      "Prompt for simple choices, window for complex ones",
              }),
    OptionDef("number_pad", "enum", "0",    "Gameplay",
              "Which keys move the @ around the map",
              choices=["0", "1", "2"],
              choice_desc={
                  "0": "vi-keys (hjklyubn) move; digits are count prefixes",
                  "1": "Numpad digits move; letters keep vi meanings (k=kick, j=jump)",
                  "2": "Numpad digits move; MSDOS-compatible variant",
              }),

    # ── Display ──────────────────────────────────────────────────────────────
    OptionDef("color",      "bool", True,  "Display",
              "Use colour in the terminal display"),
    OptionDef("showexp",    "bool", True,  "Display",
              "Show experience points in the status bar"),
    OptionDef("showscore",  "bool", False, "Display",
              "Show current score in the status bar"),
    OptionDef("time",       "bool", False, "Display",
              "Show the turn count in the status bar"),
    OptionDef("hilite_pet", "bool", True,  "Display",
              "Highlight your pet on the map"),
    OptionDef("lit_corridor","bool", False, "Display",
              "Show lit corridors differently from dark ones"),
    OptionDef("boulder",    "str",  "0",   "Display",
              "Character used to display boulders (0 or `)"),

    # ── Messages ─────────────────────────────────────────────────────────────
    OptionDef("msg_window",  "enum", "single",  "Messages",
              "How Ctrl+P shows recent messages",
              choices=["single", "combination", "full", "reversed"],
              choice_desc={
                  "single":      "Each Ctrl+P steps back one older message on the top line",
                  "combination": "First Ctrl+P replays the latest; more presses open a window",
                  "full":        "Ctrl+P opens a window with all recent messages (oldest first)",
                  "reversed":    "Same as 'full' but newest messages appear at the top",
              }),
    OptionDef("verbose",    "bool", True,  "Messages",
              "Show verbose combat messages"),
    OptionDef("silent",     "bool", False, "Messages",
              "Suppress most in-game sound and beeps"),
    OptionDef("pushweapon", "bool", False, "Messages",
              "Wielding a new weapon pushes the old one to alternate weapon slot"),
]

CATEGORIES = ["Identity", "Gameplay", "Display", "Messages"]
