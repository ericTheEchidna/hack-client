"""Wire-protocol parser for the hack2bridge '< ns.event k=v' format."""

import logging
import re
from dataclasses import dataclass

_log = logging.getLogger(__name__)
_KV_RE = re.compile(r'(\w+)=("(?:[^"\\]|\\.)*"|[^\s"]+)')


# ── Item structs (accumulated state consumed by UI) ──────────────────

@dataclass
class MenuItem:
    acc: str
    tile: int
    text: str
    sel: bool


@dataclass
class InvItem:
    slot: str
    tile: int
    cls: int
    worn: int
    name: str
    quan: int = 1
    buc: str = "unknown"
    clean_name: str = ""


CLS_COIN = 12


class Inventory:
    """Structured inventory with derived queries.

    Wraps a list of InvItem and provides filtered views, equipment lookup,
    and gold total without recomputing on every frame.
    """

    def __init__(self, items=None):
        self._items = list(items) if items else []
        self._gold = self._compute_gold()

    def _compute_gold(self):
        return sum(item.quan for item in self._items if item.cls == CLS_COIN)

    @property
    def items(self):
        return self._items

    @property
    def gold(self):
        return self._gold

    def worn_item(self, mask):
        """Return the first item whose worn bits overlap *mask*, or None."""
        for item in self._items:
            if item.worn & mask:
                return item
        return None

    def filtered(self, category):
        """Return items matching a category filter (int, tuple, or None for all).

        Always excludes gold (CLS_COIN).
        """
        if category is None:
            return [item for item in self._items if item.cls != CLS_COIN]
        if isinstance(category, tuple):
            return [item for item in self._items
                    if item.cls != CLS_COIN and item.cls in category]
        return [item for item in self._items
                if item.cls != CLS_COIN and item.cls == category]

    def __len__(self):
        return len(self._items)

    def __iter__(self):
        return iter(self._items)

    def __bool__(self):
        return bool(self._items)


# ── Protocol events ──────────────────────────────────────────────────

@dataclass
class EngineHello:
    version: int
    caps: frozenset   # set of capability token strings

@dataclass
class MapCell:
    x: int
    y: int
    glyph: str
    tile: int

@dataclass
class MapClear:
    pass

@dataclass
class MapEnd:
    pass

@dataclass
class GameTurn:
    n: int

@dataclass
class GameEnd:
    score: str
    turn: str
    role: str
    race: str
    name: str
    reason: str

@dataclass
class MsgLine:
    text: str

@dataclass
class MsgYn:
    text: str
    keys: str

@dataclass
class MsgGetlin:
    text: str

@dataclass
class MsgExtcmd:
    pass

@dataclass
class MsgPrev:
    pass

@dataclass
class MenuStart:
    id: int

@dataclass
class MenuItemEvent:
    acc: str
    tile: int
    text: str
    sel: bool

@dataclass
class MenuEnd:
    prompt: str

@dataclass
class MenuSelect:
    id: int
    how: int

@dataclass
class TextStart:
    id: int

@dataclass
class TextLine:
    id: int
    text: str

@dataclass
class TextShow:
    id: int

@dataclass
class TextEnd:
    id: int

@dataclass
class StatusLine:
    n: int
    text: str

@dataclass
class StatusUpdate:
    stats: "PlayerStats"

@dataclass
class InvBegin:
    pass

@dataclass
class InvItemEvent:
    slot: str
    tile: int
    cls: int
    worn: int
    name: str
    quan: int = 1
    buc: str = "unknown"
    clean_name: str = ""

@dataclass
class InvEnd:
    pass

@dataclass
class SoundPlay:
    file: str
    vol: int = 100

@dataclass
class AnimFrame:
    delay_ms: int = 50


# ── Parsed status ────────────────────────────────────────────────────

@dataclass
class PlayerStats:
    name: str = ""
    title: str = ""
    st: int = 0
    dx: int = 0
    co: int = 0
    in_: int = 0
    wi: int = 0
    ch: int = 0
    hp: int = 0
    hpmax: int = 0
    pw: int = 0
    pwmax: int = 0
    ac: int = 0
    xp: int = 0
    xp_pts: int = 0
    dlvl: int = 0
    time: int = 0
    props: frozenset = frozenset()


def st_display(st):
    """Format raw ACURR(A_STR) integer as a NetHack strength string.

    ACURR(A_STR) encoding: 3-18 = normal; 19-118 = 18/01-18/100; >118 = 18/**.
    """
    if st <= 18:
        return str(st)
    if st <= 118:
        return "18/%02d" % (st - 18)
    return "18/**"


def format_status_lines(stats):
    """Render two display lines from structured PlayerStats data."""
    id_prefix = (stats.name + " " + stats.title).strip()
    attr_line = "St:%s Dx:%d Co:%d In:%d Wi:%d Ch:%d" % (
        st_display(stats.st),
        stats.dx,
        stats.co,
        stats.in_,
        stats.wi,
        stats.ch,
    )
    line0 = (id_prefix + "  " + attr_line).strip() if id_prefix else attr_line

    xp_field = "Xp:%d" % stats.xp
    if stats.xp_pts:
        xp_field += "/%d" % stats.xp_pts
    line1_parts = [
        "HP:%d(%d)" % (stats.hp, stats.hpmax),
        "Pw:%d(%d)" % (stats.pw, stats.pwmax),
        "AC:%d" % stats.ac,
        xp_field,
        "Dlvl:%d" % stats.dlvl,
    ]
    if stats.time:
        line1_parts.append("T:%d" % stats.time)

    return line0, " ".join(line1_parts)


# ── Parsing helpers ──────────────────────────────────────────────────

def _safe_int(value, fallback=0):
    """Parse *value* as an integer, returning *fallback* on failure."""
    try:
        return int(value)
    except (ValueError, TypeError):
        _log.warning("malformed integer %r, using fallback %d", value, fallback)
        return fallback


_EVENT_FACTORIES = {
    ("engine", "hello"): lambda p: EngineHello(
        version=_safe_int(p.get("version", 0)),
        caps=frozenset(filter(None, p.get("caps", "").split())),
    ),
    ("map", "cell"):    lambda p: MapCell(x=_safe_int(p.get("x", 0)), y=_safe_int(p.get("y", 0)),
                                          glyph=p.get("glyph", " "), tile=_safe_int(p.get("tile", 0))),
    ("map", "clear"):   lambda p: MapClear(),
    ("map", "end"):     lambda p: MapEnd(),
    ("game", "turn"):   lambda p: GameTurn(n=_safe_int(p.get("n", 0))),
    ("game", "end"):    lambda p: GameEnd(score=p.get("score", "0"), turn=p.get("turn", "0"),
                                          role=p.get("role", "?"), race=p.get("race", "?"),
                                          name=p.get("name", "?"), reason=p.get("reason", "(unknown)")),
    ("msg", "line"):    lambda p: MsgLine(text=p.get("text", "")),
    ("msg", "yn"):      lambda p: MsgYn(text=p.get("text", ""), keys=p.get("keys", "")),
    ("msg", "getlin"):  lambda p: MsgGetlin(text=p.get("text", "")),
    ("msg", "extcmd"):  lambda p: MsgExtcmd(),
    ("msg", "prev"):    lambda p: MsgPrev(),
    ("menu", "start"):  lambda p: MenuStart(id=_safe_int(p.get("id", 0))),
    ("menu", "item"):   lambda p: MenuItemEvent(acc=p.get("acc", ""), tile=_safe_int(p.get("tile", -1)),
                                                 text=p.get("text", ""), sel=p.get("sel", "0") == "1"),
    ("menu", "end"):    lambda p: MenuEnd(prompt=p.get("prompt", "")),
    ("menu", "select"): lambda p: MenuSelect(id=_safe_int(p.get("id", 0)), how=_safe_int(p.get("how", 0))),
    ("text", "start"):  lambda p: TextStart(id=_safe_int(p.get("id", 0))),
    ("text", "line"):   lambda p: TextLine(id=_safe_int(p.get("id", 0)), text=p.get("text", "")),
    ("text", "show"):   lambda p: TextShow(id=_safe_int(p.get("id", 0))),
    ("text", "end"):    lambda p: TextEnd(id=_safe_int(p.get("id", 0))),
    ("status", "line"):   lambda p: None,
    ("status", "update"): lambda p: StatusUpdate(stats=PlayerStats(
        name=p.get("name", ""),
        title=p.get("title", ""),
        st=_safe_int(p.get("st", 0)),
        dx=_safe_int(p.get("dx", 0)),
        co=_safe_int(p.get("co", 0)),
        in_=_safe_int(p.get("in", 0)),
        wi=_safe_int(p.get("wi", 0)),
        ch=_safe_int(p.get("ch", 0)),
        hp=_safe_int(p.get("hp", 0)),
        hpmax=_safe_int(p.get("hpmax", 0)),
        pw=_safe_int(p.get("pw", 0)),
        pwmax=_safe_int(p.get("pwmax", 0)),
        ac=_safe_int(p.get("ac", 0)),
        xp=_safe_int(p.get("xp", 0)),
        xp_pts=_safe_int(p.get("xp_pts", 0)),
        dlvl=_safe_int(p.get("dlvl", 0)),
        time=_safe_int(p.get("time", 0)),
        props=frozenset(filter(None, p.get("props", "").split(","))),
    )),
    ("sound", "play"):  lambda p: SoundPlay(file=p.get("file", ""),
                                            vol=_safe_int(p.get("vol", 100))),
    ("anim", "frame"):  lambda p: AnimFrame(delay_ms=_safe_int(p.get("delay_ms", 50))),
    ("inv", "begin"):   lambda p: InvBegin(),
    ("inv", "item"):    lambda p: InvItemEvent(slot=p.get("slot", "?"), tile=_safe_int(p.get("tile", -1)),
                                               cls=_safe_int(p.get("cls", 0)), worn=_safe_int(p.get("worn", 0)),
                                               name=p.get("name", ""), quan=_safe_int(p.get("quan", 1)),
                                               buc=p.get("buc", "unknown"),
                                               clean_name=p.get("clean_name", "")),
    ("inv", "end"):     lambda p: InvEnd(),
}


def parse_engine_line(line):
    """Parse '< ns.event k=v ...' into a dataclass event, or None."""
    line = line.strip()
    if not line.startswith("< "):
        return None
    payload_text = line[2:]
    namespace_and_event, _, payload = payload_text.partition(" ")
    if "." not in namespace_and_event:
        return None
    namespace, _, event_name = namespace_and_event.partition(".")
    params = {}
    for match in _KV_RE.finditer(payload):
        key, value = match.group(1), match.group(2)
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
            value = re.sub(r'\\(.)', lambda matched_group: matched_group.group(1), value)
        params[key] = value
    factory = _EVENT_FACTORIES.get((namespace, event_name))
    if factory:
        return factory(params)
    _log.warning("unknown protocol event: %s.%s", namespace, event_name)
    return None


# ── Outbound formatting ──────────────────────────────────────────────

def fmt_key(key):
    """Format a keypress as '> player.key key=N\\n' (N = decimal ordinal)."""
    return "> player.key key=%d\n" % ord(key)


def fmt_line(text):
    """Format a text line as '> player.line text="..."\\n' (bridge requires quoted text)."""
    escaped = text.replace('\\', '\\\\').replace('"', '\\"')
    return '> player.line text="%s"\n' % escaped


def fmt_menu_done(win_id, accs):
    """Format a menu selection response with the chosen accelerator letters."""
    escaped_accelerators = accs.replace('\\', '\\\\').replace('"', '\\"')
    return '> menu.done id=%d items="%s"\n' % (win_id, escaped_accelerators)


def fmt_menu_cancel(win_id):
    """Format a menu cancellation response."""
    return "> menu.cancel id=%d\n" % win_id


def fmt_text_dismiss(win_id):
    """Format a text-window dismiss response."""
    return "> text.dismiss id=%d\n" % win_id


def fmt_anim_ack():
    """Acknowledge an anim.frame event, unblocking the engine."""
    return "> anim.ack\n"
