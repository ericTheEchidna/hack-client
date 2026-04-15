"""Persistent preferences for the Hack2 pygame frontend.

Saves/loads a JSON file at $XDG_CONFIG_HOME/hack2/prefs.json
(falls back to ~/.config/hack2/prefs.json).
"""

import json
import os
from dataclasses import dataclass, field, fields, asdict


@dataclass
class Prefs:
    font_name: str = "monospace"
    font_size: int = 13
    key_repeat_delay: int = 200        # ms before first repeat fires
    key_repeat_interval: int = 50      # ms between subsequent repeats
    map_bg_color: list = field(default_factory=lambda: [0, 0, 0])


def _config_path():
    base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, "hack2", "prefs.json")


def load_prefs():
    """Return a Prefs instance, merging saved values over defaults."""
    prefs = Prefs()
    path = _config_path()
    field_names = {f.name for f in fields(Prefs)}
    try:
        with open(path) as f:
            saved = json.load(f)
        for key, value in saved.items():
            if key in field_names and type(value) is type(getattr(prefs, key)):
                setattr(prefs, key, value)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return prefs


def save_prefs(prefs):
    """Write Prefs to disk. Silently ignores errors."""
    path = _config_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(asdict(prefs), f, indent=2)
    except OSError:
        pass
