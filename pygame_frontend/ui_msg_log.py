"""Colour-classified scrollable message log for hack2 frontend.

Each entry is a (text, colour, turn) tuple.  Entries are kept newest-last.
Classification uses word-boundary patterns to avoid false positives.
"""

import re
import collections
from dataclasses import dataclass

# Colours
C_MSG_FG     = (200, 200, 200)
C_MSG_COMBAT = (220,  90,  90)
C_MSG_ITEM   = (160, 210, 120)
C_MSG_SYSTEM = (130, 160, 220)
C_MSG_PROMPT = (255, 255, 100)

_COMBAT_RE = re.compile(
    r'\byou hit\b|\bhits you\b|\bis killed\b|\bkills\b|\bstrike\b'
    r'|\bmiss\b|\bblock\b|\bdodge\b|\bparry\b|\binjure\b',
    re.IGNORECASE,
)
_ITEM_RE = re.compile(
    r'\bpick up\b|\byou drop\b|\byou eat\b|\byou drink\b|\byou read\b'
    r'|\byou zap\b|\byou wear\b|\byou wield\b|\byou put on\b|\byou take off\b',
    re.IGNORECASE,
)
_SYSTEM_RE = re.compile(
    r'\bwelcome\b|\byou descend\b|\byou ascend\b|\blevel\b|\bexperience\b'
    r'|\badvance\b',
    re.IGNORECASE,
)


@dataclass
class MsgLogEntry:
    text: str
    color: tuple
    turn: int


def _classify(text):
    if text.endswith("?") or "[yn" in text or text.endswith("]"):
        return C_MSG_PROMPT
    if _COMBAT_RE.search(text):
        return C_MSG_COMBAT
    if _ITEM_RE.search(text):
        return C_MSG_ITEM
    if _SYSTEM_RE.search(text):
        return C_MSG_SYSTEM
    return C_MSG_FG


class MsgLog:
    def __init__(self, maxlen=300):
        self._entries  = collections.deque(maxlen=maxlen)
        self._sent     = 0     # entries already pushed to UITextBox via append_html_text
        self.needs_reset = True  # UITextBox should be cleared before next drain

    def append(self, text, turn):
        self._entries.append(MsgLogEntry(text, _classify(text), turn))

    def clear(self):
        self._entries.clear()
        self._sent = 0
        self.needs_reset = True

    def drain_pending_html(self):
        """Return HTML for entries not yet sent to UITextBox, or None if nothing new."""
        entries = list(self._entries)
        new_entries = entries[self._sent:]
        if not new_entries:
            return None
        prev_turn = entries[self._sent - 1].turn if self._sent > 0 else None
        parts = []
        for entry in new_entries:
            if entry.turn != prev_turn and prev_turn is not None:
                parts.append('<font color="#404060">\u2500 T:{} \u2500</font><br>'.format(entry.turn))
            prev_turn = entry.turn
            hex_color = "#{:02x}{:02x}{:02x}".format(*entry.color)
            safe = (entry.text[:160]
                    .replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;"))
            parts.append('<font color="{}">{}</font><br>'.format(hex_color, safe))
        self._sent = len(entries)
        return "".join(parts)
