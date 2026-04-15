# hack-client

Standalone Python frontend extracted from `Hack2-1/frontends/pygame/`. It
talks to a NetHack binary over the `hack2bridge` stdio protocol. The
long-term plan is to replace the C engine with a Python GURPS-inspired
engine that speaks the same protocol.

## Related repos

- `/home/eric/source/Hack2-1/` — original project. `frontends/pygame/` is
  the source this client was copied from. `hack2bridge.c` and
  `PROTOCOL.md` in that repo are the canonical reference for event shapes,
  the `hack2b_emit_quoted` escaping rules, and the handshake sequence.
- Memex project slug: `hack-client`. Five open tasks, HACK-CLIENT-001..005,
  captured below.

## Layout

```
hack-client/
├── bridge_ui/              # stdlib-only protocol + subprocess layer
│   ├── __init__.py         # public re-exports
│   ├── protocol.py         # parse_engine_line, fmt_*, dataclasses
│   └── engine_client.py    # Engine: subprocess.Popen wrapper
├── pygame_frontend/        # pygame UI (depends on bridge_ui)
│   ├── main.py             # entrypoint
│   ├── protocol_events.py  # ProtocolRuntimeState — dispatches parsed events to UI
│   └── ui_*.py, theme.json, config.py, nethackrc.py, options_data.py
├── tests/
│   └── test_protocol_safety.py   # pytest-style
├── pyproject.toml          # hatchling, bridge_ui is the wheel; pygame/dev extras
├── run.sh
└── README.md
```

`bridge_ui` is the only installable package. Any future frontend (textual,
AI driver, engine impersonator) imports from it.

## State at handoff (2026-04-15)

- Scaffold complete: files copied, imports rewritten to use
  `bridge_ui.protocol` / `bridge_ui.engine_client`.
- `python -m compileall` passes on the whole tree.
- `python -c "from bridge_ui import Engine, parse_engine_line, ..."` loads
  the full public surface.
- The original `Hack2-1/frontends/pygame/` copy is still live and
  unchanged. Do NOT delete it until hack-client runs end-to-end against
  a real NetHack binary.
- No venv yet. No git init yet. `pytest` is not in system Python.

## Known caveats

- **Tasks 001 and 002 are audit-and-gap-fill, not rewrites.** `protocol.py`
  and the `Engine` class were copied intact from the pygame frontend and
  already work. In particular, Task 002 specs a `send_command(event, **kwargs)`
  API that `Engine` does not have yet — it currently exposes raw `send(text)`.
  Adding the structured method is real work. Replacing the whole class is not.
- `protocol_events.py` imports pygame and UI modules — it **cannot** move
  into `bridge_ui/`. It is the dispatch layer between parsed events and
  the pygame UI and stays in `pygame_frontend/`.
- `hack2bridge.c` in Hack2-1 is the source of truth for the wire format.
  When in doubt about an event shape or escaping rule, read the C, not the
  Python.
- The Python engine work (Tasks 003–005) is greenfield — nothing exists yet.
- The 3d6 bell curve is load-bearing for GURPS feel. Do not substitute d20.

## Workflow

1. Create a venv and install editable with extras:
   ```
   python -m venv .venv
   source .venv/bin/activate
   pip install -e '.[pygame,dev]'
   ```
2. Run tests: `pytest` from the repo root.
3. To drive the pygame frontend against the real engine, either run `run.sh`
   (defaults `HACK2_ENGINE` to `../Hack2-1/nethack/src/nethack`) or set
   `HACK2_ENGINE` yourself and launch `python pygame_frontend/main.py`.

## Memex tasks

Use the `memex-api` MCP tools to update status as you work. Full bodies are
in Memex; the done-when criteria below are the load-bearing summary.

### HACK-CLIENT-001 — Protocol parser (audit + gap-fill, high)

A parser already exists at `bridge_ui/protocol.py`. This task is to audit
it against the hack2bridge spec and harden it, not rewrite it.

Done when:
- Every event emitted by `hack2bridge.c` has a corresponding dataclass and
  factory entry in `_EVENT_FACTORIES`. Unknown events log a warning and
  return None (already the case — verify).
- A symmetric serialiser exists so the client can emit `> command k=v`
  lines through the same module. (Today there are `fmt_key`, `fmt_line`,
  `fmt_menu_done`, `fmt_menu_cancel`, `fmt_text_dismiss` — confirm this
  covers every outbound command the pygame frontend sends.)
- `parse("< engine.hello version=1 caps=\"status_update\"")` roundtrips
  cleanly, including embedded `\"` and `\\`.
- `tests/test_protocol_safety.py` expands to cover at least one example
  per event type, runs green under `pytest`.
- Reference: `hack2b_emit_quoted` in `Hack2-1/nethack/win/hack2bridge/` (or
  wherever it lives — grep for it).

### HACK-CLIENT-002 — BridgeClient subprocess orchestrator (audit + API, high)

The existing `Engine` class already does non-blocking reads via
`os.set_blocking(..., False)` and cooperative `pump_output()`. This task
adds a structured command API and confirms clean shutdown.

Done when:
- `Engine` (or a renamed `BridgeClient`) exposes `send_command(event, **kwargs)`
  that formats `> event k=v` lines through the protocol serialiser from
  Task 001. The raw `send(text)` stays available but callers migrate where
  it's safe.
- `iter_events()` / `poll_event()` yields parsed dataclasses (from
  Task 001) rather than raw `(line, parsed)` tuples. Main.py's consumer
  updates accordingly.
- Context-manager support: `with Engine(binary) as eng:` terminates the
  child cleanly and drains stderr for diagnostics.
- End-to-end smoke test: launches `../Hack2-1/nethack/src/nethack
  -whack2bridge`, sends a few keys via `send_command`, observes
  `map.cell` / `status.update` events in the returned dataclasses.

### HACK-CLIENT-003 — Python engine handshake and turn heartbeat (medium)

Greenfield. Create `engine_main.py` (location TBD — probably a new
`py_engine/` package alongside `bridge_ui/`) that can be launched by
`Engine` in place of the NetHack binary.

Done when:
- On launch, emits `< engine.hello version=1` before reading input.
- Reads `> player.key` commands; per valid key, increments a turn counter
  and emits `< game.turn n=X`.
- Uses the same protocol serialiser as the client (shared module, no
  duplicated escaping logic).
- `Engine` launches `python -m py_engine` (or similar) with no client-side
  changes, and the pygame frontend shows a blank screen with a working
  turn counter.
- Exits cleanly on EOF or `> client.bye`.

### HACK-CLIENT-004 — GURPS 3d6 roll-under core and status updates (medium)

Extends Task 003.

Done when:
- Player entity has ST, DX, IQ, HT, plus HP and XP.
- Attribute mapping: GURPS `ST`→`st`, `DX`→`dx`, `IQ`→`in` (not `iq`,
  the protocol uses `in`), `HT`→`co`.
- `roll_under(skill)` helper: 3d6, success when `roll <= skill`, crit
  success on 3/4, crit failure on 17/18. Seedable RNG for tests.
- On each `> player.key`, a representative check (e.g. DX) runs and
  HP/XP adjust based on outcome.
- Emits `< status.update` with the full attribute/HP/XP payload after each
  change. Pygame client shows the deltas.
- Unit tests exercise the success, crit-success, and crit-failure branches.

### HACK-CLIENT-005 — Square-grid movement and bump-to-attack (medium)

Extends Task 004.

Done when:
- Grid with width/height and per-cell terrain (floor/wall minimum).
- Entities carry `(x, y)` and a glyph; player `@`, stationary dummy `m`.
- `h,j,k,l` (plus `y,u,b,n` if trivial) compute target cells.
  - Empty walkable → move, emit `< map.cell` for vacated + entered cells.
  - Occupied → GURPS Melee `roll_under` (reuse Task 004), emit
    `< msg.line` with the hit/miss/crit outcome.
  - Wall → emit a bump `< msg.line`, no movement.
- Grid math isolated behind `neighbours(x,y)` / `step(x,y,direction)` so
  the eventual hex shift is a localised rewrite, not a sprawling one.
- Pygame client visibly moves the `@` around and shows combat results in
  the message log.
- No NetHack-specific assumptions leak into the grid module — it's a
  generic square grid.

## Don'ts

- Don't delete `Hack2-1/frontends/pygame/` until hack-client is proven
  end-to-end against a real NetHack binary.
- Don't move `protocol_events.py` into `bridge_ui/` — it depends on
  pygame and UI modules.
- Don't hardcode GURPS content into the Python engine source — per the
  parent project's conventions, monster/item/room data should be external.
  Build the engine to read from data files from day one.
- Don't add fallbacks or compatibility shims for the C engine when
  building the Python engine. They speak the same protocol by design —
  if they diverge, fix the divergence, don't paper over it.
