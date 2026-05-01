# Hack2 Pygame Frontend

This directory will contain the pygame-based frontend for Hack2.

## Role in the Architecture

The pygame frontend launches NetHack (compiled with the `hack2bridge` window
port) as a subprocess and communicates via the Hack2 wire protocol:

```
< ns.event key=value [key=value ...]   # events from NetHack → frontend
> command key=value [key=value ...]    # input from frontend → NetHack
```

The frontend renders the game state using pygame, handling:
- Map display (tiles or ASCII)
- Status bar (HP, AC, level, gold, etc.)
- Message log
- Inventory / menu overlays
- Keyboard / mouse input

## Planned Structure

```
frontends/pygame/
├── main.py          # entry point, subprocess management
├── renderer.py      # pygame rendering loop
├── protocol.py      # wire-protocol parser/emitter
├── state.py         # game state model updated from events
└── assets/          # tiles, fonts, UI graphics
```

## Dependencies

- Python 3.10+
- pygame-ce 2.5.7+ (a drop-in replacement for pygame; upstream pygame 2.6.1
  has a circular-import bug under Python 3.14)
- A NetHack binary built with the hack2bridge window port
  (see `nethack/win/hack2bridge/`)

Install Python deps into a venv:

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```
