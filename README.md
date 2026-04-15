# hack-client

Standalone Python client for the `hack2bridge` stdio protocol.

This project was extracted from the Hack2 repository so that the pygame
frontend — and the protocol layer it stands on — can evolve independently
of the C engine. The long-term plan is to replace the C NetHack binary with
a GURPS-inspired Python engine that speaks the same protocol.

## Layout

```
hack-client/
├── bridge_ui/          # Pure-Python protocol + subprocess layer (stdlib only)
│   ├── __init__.py
│   ├── protocol.py     # Parser and serialiser for `< event k=v` lines
│   └── engine_client.py  # Non-blocking subprocess wrapper
├── pygame_frontend/    # Pygame UI that depends on bridge_ui
│   ├── main.py
│   └── ui_*.py, theme.json, ...
├── tests/
│   └── test_protocol_safety.py
└── pyproject.toml
```

`bridge_ui` is the only installable package. Any frontend — pygame, textual,
an AI driver, the future Python engine impersonator — should import from it
rather than reinventing the parser.

## Setup

```sh
python -m venv .venv
source .venv/bin/activate
pip install -e '.[pygame,dev]'
```

## Running the pygame frontend

Point `HACK2_ENGINE` at a compiled NetHack binary built with the
`hack2bridge` window port, then launch `pygame_frontend/main.py`:

```sh
export HACK2_ENGINE=/path/to/nethack
export HACK2_TILESET=/path/to/duskhack16x-1.bmp
python pygame_frontend/main.py
```

## Running the tests

```sh
pytest
```
