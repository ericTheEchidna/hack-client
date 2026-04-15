"""Parse and write ~/.nethackrc OPTIONS lines.

Only touches OPTIONS= lines.  All other content (comments, AUTOPICKUP_EXCEPTION,
BINDINGS, etc.) is preserved verbatim on save.
"""

import os
import re

_RC_PATH = os.path.expanduser("~/.nethackrc")


def load_nethackrc(path=_RC_PATH):
    """Return dict of option name → value (str or bool).

    Bool options are True/False.  String/enum options are strings.
    Missing file returns {}.
    """
    opts = {}
    try:
        with open(path) as f:
            lines = f.readlines()
    except (FileNotFoundError, OSError):
        return opts

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not line.upper().startswith("OPTIONS="):
            continue
        payload = line[len("OPTIONS="):]
        for token in _split_options(payload):
            token = token.strip()
            if not token:
                continue
            if ":" in token:
                k, v = token.split(":", 1)
                opts[k.strip()] = v.strip()
            elif token.startswith("!"):
                opts[token[1:].strip()] = False
            else:
                opts[token] = True
    return opts


def save_nethackrc(opts, path=_RC_PATH):
    """Write opts back into path, replacing OPTIONS= lines.

    Non-OPTIONS lines are preserved verbatim.  If no OPTIONS line exists
    one is appended.  Silently ignores write errors.
    """
    try:
        with open(path) as f:
            lines = f.readlines()
    except (FileNotFoundError, OSError):
        lines = []

    # Remove existing OPTIONS= lines
    kept = [l for l in lines if not l.strip().upper().startswith("OPTIONS=")]

    # Build new OPTIONS lines (one per option for readability)
    new_lines = []
    for k, v in sorted(opts.items()):
        if isinstance(v, bool):
            new_lines.append(f"OPTIONS={'!' if not v else ''}{k}\n")
        else:
            if v in ("", "ask"):
                continue
            new_lines.append(f"OPTIONS={k}:{v}\n")

    # Insert before the first blank-after-comments block, or append
    output = kept + (["\n"] if kept and kept[-1].strip() else []) + new_lines
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w") as f:
            f.writelines(output)
    except OSError:
        pass


def _split_options(payload):
    """Split a comma-separated OPTIONS payload, respecting quoted strings."""
    tokens = []
    current = []
    in_quote = False
    for ch in payload:
        if ch == '"':
            in_quote = not in_quote
            current.append(ch)
        elif ch == "," and not in_quote:
            tokens.append("".join(current))
            current = []
        else:
            current.append(ch)
    if current:
        tokens.append("".join(current))
    return tokens
