"""Map pygame key events to NetHack key characters.

Supports both NetHack input modes:

  numpad (number_pad:1) — digits move, letters are commands (k=kick, j=jump).
    Shift+dir → "G"+digit (run).  Ctrl+dir → "F"+digit (fight).

  vi-key (number_pad:0) — hjklyubn move, letters have their vi meanings.
    Shift+dir → uppercase letter (run).  Ctrl+dir → control char (fight).

key_to_char() takes a numpad_mode flag; the caller (main.py) passes the
current preference.  Multi-char returns (run/fight prefix sequences) are
sent as a sequence of single-key messages by the caller.
"""

import pygame

# ---------------------------------------------------------------------------
# Direction tables — numpad / digit mode
# ---------------------------------------------------------------------------
# Arrow + diagonal navigation keys.  Home/End/PgUp/PgDn map to the corner
# directions on a full keyboard, matching tty NetHack convention.
_NUM_DIRS = {
    pygame.K_UP:       "8",
    pygame.K_DOWN:     "2",
    pygame.K_LEFT:     "4",
    pygame.K_RIGHT:    "6",
    pygame.K_HOME:     "7",   # NW
    pygame.K_PAGEUP:   "9",   # NE
    pygame.K_END:      "1",   # SW
    pygame.K_PAGEDOWN: "3",   # SE
    # Numeric keypad — direct digit mapping
    pygame.K_KP7: "7", 
    pygame.K_KP8: "8", 
    pygame.K_KP9: "9",
    pygame.K_KP4: "4",                     
    pygame.K_KP6: "6",
    pygame.K_KP1: "1", 
    pygame.K_KP2: "2", 
    pygame.K_KP3: "3",
    pygame.K_KP5: ".",   # wait
}

# ---------------------------------------------------------------------------
# Direction tables — vi-key mode
# ---------------------------------------------------------------------------
# Arrow keys map to cardinal vi-keys; Home/End/PgUp/PgDn map to diagonals.
# The numpad is NOT used for movement here — those keys produce digit chars
# via the unicode passthrough below, which NetHack interprets as count prefix.
_VI_DIRS = {
    pygame.K_UP:       "k",
    pygame.K_DOWN:     "j",
    pygame.K_LEFT:     "h",
    pygame.K_RIGHT:    "l",
    pygame.K_HOME:     "y",   # NW
    pygame.K_PAGEUP:   "u",   # NE
    pygame.K_END:      "b",   # SW
    pygame.K_PAGEDOWN: "n",   # SE
}

# Ctrl+vi-direction → fight-without-confirm control char.
_VI_CTRL_CHARS = {
    "h": "\x08", "j": "\x0a", "k": "\x0b", "l": "\x0c",
    "y": "\x19", "u": "\x15", "b": "\x02", "n": "\x0e",
}

# ---------------------------------------------------------------------------
# Non-direction special keys
# ---------------------------------------------------------------------------
# K_TAB and the numpad operators get explicit entries because pygame's
# event.unicode is empty for them on some Linux/SDL2 builds.
_KEY_MAP = {
    pygame.K_RETURN:      "\r",
    pygame.K_KP_ENTER:    "\r",
    pygame.K_ESCAPE:      "\033",
    pygame.K_SPACE:       " ",
    pygame.K_BACKSPACE:   "\010",
    pygame.K_TAB:         "\t",
    pygame.K_PERIOD:      ".",
    pygame.K_KP_PERIOD:   ".",
    pygame.K_KP_PLUS:     "+",
    pygame.K_KP_MINUS:    "-",
    pygame.K_KP_MULTIPLY: "*",
    pygame.K_KP_DIVIDE:   "/",
}


def key_to_char(event, numpad_mode=True):
    """Convert a pygame KEYDOWN event to NetHack key char(s), or None.

    May return a multi-char string for compound commands (e.g. "G8" for
    "run north" in numpad mode).  The caller is responsible for sending
    each character as a separate player.key message.
    """
    has_ctrl_modifier = bool(event.mod & pygame.KMOD_CTRL)
    has_alt_modifier = bool(event.mod & pygame.KMOD_ALT)
    has_shift_modifier = bool(event.mod & pygame.KMOD_SHIFT)

    direction_map = _NUM_DIRS if numpad_mode else _VI_DIRS
    if event.key in direction_map:
        direction_key = direction_map[event.key]
        if direction_key == ".":
            return "."              # wait — modifiers don't apply
        if numpad_mode:
            if has_ctrl_modifier:
                return "F" + direction_key   # fight that direction
            if has_shift_modifier:
                return "G" + direction_key   # run that direction
            return direction_key
        else:
            if has_ctrl_modifier:
                return _VI_CTRL_CHARS[direction_key]
            if has_shift_modifier:
                return direction_key.upper()
            return direction_key

    # Printable ASCII via unicode first — this correctly handles shift variants
    # like Shift+. → '>' and Shift+, → '<'.  Non-printable keys (Enter, Escape,
    # Backspace) have ordinals outside 32–126 and fall through to _KEY_MAP.
    if not has_ctrl_modifier and not has_alt_modifier:
        if event.unicode and 32 <= ord(event.unicode[0]) <= 126:
            return event.unicode[0]

    # Non-direction specials (Enter, Escape, Backspace, bare period/KP-period
    # for key-repeat events where event.unicode may be empty).
    if event.key in _KEY_MAP:
        return _KEY_MAP[event.key]

    # Fallback for printable keys with empty unicode (synthetic key-repeat).
    if not has_ctrl_modifier and not has_alt_modifier:
        if 32 <= event.key <= 126:
            ch = chr(event.key)
            return ch.upper() if (has_shift_modifier and ch.isalpha()) else ch

    # Ctrl+letter → NetHack control character (e.g. Ctrl+P = \x10 doprev_message).
    if has_ctrl_modifier and not has_alt_modifier and ord('a') <= event.key <= ord('z'):
        return chr(event.key & 0x1f)

    # Alt+<printable> → NetHack meta byte M(c) = 0x80 | c.
    # Sent as a single character; protocol.fmt_key encodes it as its decimal
    # ordinal, so the high bit survives the protocol round-trip cleanly.
    if has_alt_modifier and not has_ctrl_modifier:
        # Letters: build from event.key so we can apply shift consistently.
        if ord('a') <= event.key <= ord('z'):
            ch = chr(event.key)
            if has_shift_modifier:
                ch = ch.upper()
            return chr(0x80 | ord(ch))
        # Digits: M-0, M-2, M-5 are real NetHack commands in numpad mode.
        if ord('0') <= event.key <= ord('9'):
            return chr(0x80 | event.key)
        # Symbols (M-? especially): prefer event.unicode because pygame
        # delivers the shifted symbol there (e.g. Alt+Shift+/ → unicode "?")
        # while event.key stays as K_SLASH.
        if event.unicode and 32 <= ord(event.unicode[0]) <= 126:
            return chr(0x80 | ord(event.unicode[0]))
        if 32 <= event.key <= 126 and event.key != ord(' '):
            return chr(0x80 | event.key)

    return None
