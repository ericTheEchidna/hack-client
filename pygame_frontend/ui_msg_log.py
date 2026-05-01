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
        self._entries = collections.deque(maxlen=maxlen)
        self._scroll  = 0   # 0 = bottom (newest); positive = scrolled back

    def append(self, text, turn):
        self._entries.append(MsgLogEntry(text, _classify(text), turn))
        self._scroll = 0   # new message resets to bottom

    def scroll_by(self, delta):
        """Positive delta scrolls toward older messages."""
        max_scroll = max(0, len(self._entries) - 1)
        self._scroll = max(0, min(max_scroll, self._scroll + delta))

    @property
    def scroll_offset(self):
        return self._scroll

    def clear(self):
        self._entries.clear()
        self._scroll = 0

    def visible_lines(self, max_lines):
        """Return up to max_lines entries newest-last, respecting scroll."""
        entries = list(self._entries)
        total_entries = len(entries)
        end_index = total_entries - self._scroll
        start_index = max(0, end_index - max_lines)
        return entries[start_index:end_index]
