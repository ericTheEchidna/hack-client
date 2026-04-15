"""Load the hack-client config file.

The config names exactly one engine and one skin.  Running a different
game means pointing at a different config file (HACK_CLIENT_CONFIG), not
multiplexing profiles inside one file — the same way Slitherine ships
Panzer Corps and Order of Battle as separate executables on top of a
shared hex engine.  Client, skin, and engine are orthogonal pieces that
get wired together once at launch.

Schema:

    [engine]
    command = /path/to/executable
    args    = -whack2bridge --other-flag
    env.SOME_VAR = value        # any "env.*" key is a subprocess env
                                # override, merged on top of os.environ

    [skin]
    tileset = /path/to/tileset.bmp
    theme   = /path/to/theme.json

`args` is shell-split (shlex).  Missing file / sections / keys are
silently empty; callers layer their own defaults on top.
"""

import configparser
import os
import shlex
from dataclasses import dataclass, field


_XDG = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
DEFAULT_CONFIG_PATH = os.path.join(_XDG, "hack-client", "config.ini")


def config_path():
    """Resolve the active config path ($HACK_CLIENT_CONFIG or XDG default)."""
    return os.environ.get("HACK_CLIENT_CONFIG") or DEFAULT_CONFIG_PATH


@dataclass
class EngineConfig:
    command: str | None = None
    args: tuple[str, ...] = field(default_factory=tuple)
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class SkinConfig:
    tileset: str | None = None
    theme: str | None = None


@dataclass
class ClientConfig:
    engine: EngineConfig = field(default_factory=EngineConfig)
    skin: SkinConfig = field(default_factory=SkinConfig)


def load_client_config(path=None):
    if path is None:
        path = config_path()

    cfg = ClientConfig()
    # interpolation=None so values containing % don't trip ConfigParser.
    parser = configparser.ConfigParser(interpolation=None)
    # Preserve case — env var names are case-sensitive on POSIX.
    parser.optionxform = str
    try:
        with open(path) as f:
            parser.read_file(f)
    except (FileNotFoundError, OSError):
        return cfg

    if parser.has_section("engine"):
        eng = parser["engine"]
        cmd = eng.get("command", "").strip()
        if cmd:
            cfg.engine.command = os.path.expanduser(cmd)
        args = eng.get("args", "").strip()
        if args:
            cfg.engine.args = tuple(shlex.split(args))
        for key, value in eng.items():
            if key.startswith("env."):
                cfg.engine.env[key[len("env."):]] = value

    if parser.has_section("skin"):
        skin = parser["skin"]
        tileset = skin.get("tileset", "").strip()
        if tileset:
            cfg.skin.tileset = os.path.expanduser(tileset)
        theme = skin.get("theme", "").strip()
        if theme:
            cfg.skin.theme = os.path.expanduser(theme)

    return cfg
