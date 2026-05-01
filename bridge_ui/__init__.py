"""bridge_ui — protocol + subprocess layer for the hack2bridge stdio protocol.

Any frontend (pygame, textual, AI agent, test harness) that speaks the
hack2bridge `< event k=v` / `> command k=v` protocol should import from
this package rather than reinventing the parser or process wrapper.
"""

from .engine_client import Engine
from .protocol import (
    AnimFrame,
    Inventory,
    InvItem,
    MenuItem,
    MsgLine,
    SoundPlay,
    format_status_lines,
    fmt_anim_ack,
    fmt_key,
    fmt_line,
    fmt_menu_done,
    parse_engine_line,
    st_display,
)

__all__ = [
    "AnimFrame",
    "Engine",
    "Inventory",
    "InvItem",
    "MenuItem",
    "MsgLine",
    "SoundPlay",
    "format_status_lines",
    "fmt_anim_ack",
    "fmt_key",
    "fmt_line",
    "fmt_menu_done",
    "parse_engine_line",
    "st_display",
]
