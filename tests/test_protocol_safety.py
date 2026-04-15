"""Tests for protocol escaping roundtrips, safe int parsing, and menu.done."""

import logging
import re

from bridge_ui.protocol import parse_engine_line, fmt_menu_done, MsgLine, _safe_int


# ── Quote / backslash escaping roundtrips ──────────────────────────────────


def _simulate_emit_quoted(s):
    """Reproduce the C hack2b_emit_quoted logic in Python for testing."""
    out = ['"']
    if s:
        for ch in s:
            if ch in ('"', '\\'):
                out.append('\\')
            out.append(ch)
    out.append('"')
    return "".join(out)


def test_plain_text_roundtrip():
    raw = "a blessed +1 long sword"
    line = '< msg.line text=%s' % _simulate_emit_quoted(raw)
    ev = parse_engine_line(line)
    assert isinstance(ev, MsgLine)
    assert ev.text == raw


def test_embedded_quotes_roundtrip():
    raw = 'called "Excalibur"'
    line = '< msg.line text=%s' % _simulate_emit_quoted(raw)
    ev = parse_engine_line(line)
    assert ev.text == raw


def test_embedded_backslash_roundtrip():
    raw = 'path\\to\\thing'
    line = '< msg.line text=%s' % _simulate_emit_quoted(raw)
    ev = parse_engine_line(line)
    assert ev.text == raw


def test_mixed_special_chars():
    raw = 'He said "hello\\world"'
    line = '< msg.line text=%s' % _simulate_emit_quoted(raw)
    ev = parse_engine_line(line)
    assert ev.text == raw


def test_empty_string_roundtrip():
    line = '< msg.line text=%s' % _simulate_emit_quoted("")
    ev = parse_engine_line(line)
    assert ev.text == ""


def test_null_string_roundtrip():
    line = '< msg.line text=%s' % _simulate_emit_quoted(None)
    ev = parse_engine_line(line)
    assert ev.text == ""


# ── Malformed integer handling ─────────────────────────────────────────────


def test_safe_int_valid():
    assert _safe_int("42") == 42
    assert _safe_int("-3") == -3
    assert _safe_int("0") == 0


def test_safe_int_garbage(caplog):
    with caplog.at_level(logging.WARNING):
        assert _safe_int("abc", 99) == 99
    assert "malformed integer" in caplog.text


def test_safe_int_empty(caplog):
    with caplog.at_level(logging.WARNING):
        assert _safe_int("", 5) == 5
    assert "malformed integer" in caplog.text


def test_safe_int_none(caplog):
    with caplog.at_level(logging.WARNING):
        assert _safe_int(None, 0) == 0
    assert "malformed integer" in caplog.text


# ── menu.done escaped payload parsing ─────────────────────────────────────

# The Python side sends escaped items via fmt_menu_done.  The C side must
# parse them correctly.  We test the Python escaping here and simulate the
# C-side parsing logic to verify the roundtrip.


def _simulate_c_menu_done_parse(line):
    """Reproduce the C menu.done items= parser (escape-aware version)."""
    marker = 'items="'
    idx = line.find(marker)
    if idx < 0:
        return ""
    idx += len(marker)
    picks = []
    while idx < len(line) and line[idx] != '"':
        if line[idx] == '\\' and idx + 1 < len(line):
            idx += 1  # skip backslash
        picks.append(line[idx])
        idx += 1
    return "".join(picks)


def test_menu_done_simple():
    line = fmt_menu_done(1, "abc")
    assert _simulate_c_menu_done_parse(line) == "abc"


def test_menu_done_with_backslash():
    line = fmt_menu_done(1, "a\\b")
    assert _simulate_c_menu_done_parse(line) == "a\\b"


def test_menu_done_with_quote():
    # Unlikely in practice but must not break the parser.
    line = fmt_menu_done(1, 'a"b')
    assert _simulate_c_menu_done_parse(line) == 'a"b'


def test_menu_done_empty():
    line = fmt_menu_done(1, "")
    assert _simulate_c_menu_done_parse(line) == ""
