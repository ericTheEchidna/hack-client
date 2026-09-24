# hack-client

Python frontend(s) for Protohack engines. Contains `bridge_ui` (the
protocol + subprocess library) and `pygame_frontend` (the pygame UI).

This repo lives at `protohack/hack-client/`. See `../LAYOUT.md` for the
workspace layout. Design docs are in `../protohack/docs/`.

## Related repos

- `../Hack2-1/` — original combined repo. `hack2bridge.c` is the
  canonical reference for wire format and escaping rules until
  `nethack-protohack` supersedes it.
- `../nethack-protohack/` — NetHack fork; the engine this frontend drives.
- Memex project: `protohack`. Tasks PROTOHACK-005 and 006 cover this repo.

## Layout

```
hack-client/
├── bridge_ui/              # stdlib-only protocol + subprocess layer
│   ├── __init__.py
│   ├── protocol.py         # parse_engine_line, fmt_*, dataclasses
│   └── engine_client.py    # Engine: subprocess.Popen wrapper
├── pygame_frontend/        # pygame UI (depends on bridge_ui)
│   ├── main.py             # entrypoint
│   ├── protocol_events.py  # ProtocolRuntimeState — event dispatch
│   └── ui_*.py, theme.json, config.py, nethackrc.py, options_data.py
├── tests/
│   └── test_protocol_safety.py
├── pyproject.toml          # bridge_ui is the installable wheel
└── run.sh
```

`bridge_ui` is the only installable package. Frontends import from it;
nothing else crosses that boundary.

## Workflow

```
python -m venv .venv
source .venv/bin/activate
pip install -e '.[pygame,dev]'
pytest
```

Run against the engine: `run.sh` (defaults `HACK2_ENGINE` to
`../../Hack2-1/nethack/src/nethack`) or set `HACK2_ENGINE` and launch
`python pygame_frontend/main.py` directly.

## Caveats

- `protocol.py` and `Engine` were copied from Hack2-1 and already work —
  PROTOHACK-005/006 are audit-and-extend, not rewrites.
- `protocol_events.py` imports pygame — it cannot move into `bridge_ui/`.
- `hack2bridge.c` in Hack2-1 is the escaping source of truth. When in
  doubt, read the C.
- Do not move `Hack2-1/frontends/pygame/` until this repo runs end-to-end
  against a real NetHack binary.
- Do not add fallbacks or compatibility shims between Python and C engines
  — they speak the same protocol by design.
