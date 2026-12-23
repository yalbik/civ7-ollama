# Phase 0 spike results

Run on 2026-12-22 against the real game. Civ VII engine **1.5.1 (1334128)**, DX12 exe 1.5.1.41,
Steam build 26660673, Windows 11, two AMD GPUs (RX 7800 XT, AI PRO R9700), Ollama 0.40.25,
`muse-glimmer-1.5:latest` digest `3f2693b5ab12`.

**Gate status: passed after revising the spec.** 0.2 showed the planned channel cannot work, so the
owner chose the UI debugger (port 9444) and the spec was revised (`DECISIONS.md`). The open items below
were closed afterwards; see "Closing the gate". Some spike scripts named here were superseded by
`tests/` and removed.

| Spike | Result |
|---|---|
| 0.1 FireTuner + UI operations | Partial |
| 0.2 Seat | **FAIL over FireTuner**, pass over the UI debugger (port 9444) |
| 0.3 Ollama | Pass |
| 0.4 In-game JS capabilities | Pass (probe complete) |
| 0.5 Lifecycle harness | Partial |
| 0.6 Baseline record | Recorded in `DECISIONS.md` |

## 0.1 FireTuner + UI operations — partial

- `LSQ:` returns `App UI` = 65535 in the shell; a game adds `Tuner` = 1.
- Evaluating in `App UI` works: grid size, `Players.getAliveMajorIds()`,
  `GameContext.localPlayerID`, `canStart()`.
- Still open: reconnect of one long-lived client across a UI reload. The probes opened a new
  connection each time, so they do not prove it.

## 0.2 Seat spike

### A hotseat game closes FireTuner

`Network.hostMultiplayerGame(SERVER_TYPE_HOTSEAT)` succeeds, and within seconds nothing listens on
4318 (connection refused). It stayed closed for the whole game. `ghost-ng/FiretunerTerminal`
reported the same on an earlier patch. **Spec §2.3/§2.4 (hotseat seat driven over FireTuner) cannot
be built.**

### Alternatives that do not work

- **True AI seat:** from player 0, `canStart(FOUND_CITY)` and `canStart(SKIP_TURN)` are false for
  player 1's settler. Sending `FOUND_CITY` anyway had no effect.
- **Two human seats in a single-player game:** the lobby accepts `SS_TAKEN` for player 1, but the
  started game has only player 0 as human.

### Hotseat over the UI debugger works

The Cohtml debugger (`Runtime.evaluate` on port 9444) stays up in hotseat and sees the same UI
context. `spikes/seat_spike.py` drove both human seats through turn 7:

- player 1 founded a city (turn 1), set production (turns 1 and 5), moved a scout every turn,
  chose research, placed population, and ended turns 1–7;
- the hotseat curtain was dismissed with the game's own `accept` input;
- AI turns ran in between.

Findings the executor must respect:

- `NEW_POPULATION` blocks end-turn (`CityCommands` `EXPAND`).
- `canStart` true and a sent request do **not** prove the action happened: player 0's scout
  "moved" from (53,20) on several turns and never left. Re-read state after every action.

Not yet done: a harness-owned, repeatable version of this run (it was driven in one held session).

## 0.3 Ollama — pass

`/api/show`: capabilities completion, vision, tools, thinking; thinking `low|medium|high|xhigh`,
default `xhigh`; native context 1,048,576. `/api/chat` with `num_ctx` 262144, `think: "high"`,
`stream: false` and a JSON-schema `format`: thinking and content arrive separately, content parses
(`spikes/ollama_smoke.py`: 22.8 s, 189 prompt tokens, 1180 output tokens, for a two-option choice).
`/api/ps` reports context 262144 and `size_vram == size` (fully on GPU).

Unverified: Ollama reports only 2.8 GB loaded for a 19 GB model, and which of the two GPUs it uses
was not checked.

## 0.4 In-game JS capabilities — pass

| API | Result |
|---|---|
| `fetch`, `require`, `process`, `Worker`, `FileReader`, `indexedDB` | undefined |
| `XMLHttpRequest` | exists; returns status 404 and **nothing reaches the server** (shell and game) |
| `WebSocket` | exists; no events fire and nothing reaches the server |
| `localStorage` | works (shell) |

Verified against a local logging server (`spikes/echo_server.py`). Mod JS has no network access, so
an external bridge is required.

### Debug ports (not anticipated by the plan)

| AppOptions / launch option | 4318 | 9444 |
|---|---|---|
| Stock (`;UIDebugger 1` commented), tuner off | closed | **open** |
| `EnableTuner 1`, `UIDebugger 0` | open | closed |
| `EnableTuner 0` + `-EnableTuner 1` | open | open |
| `UIDebugger 0` + `-UIDebugger 1` | open | open |

**Security:** with stock settings the game listens on `0.0.0.0:9444` and runs JavaScript without
authentication (`spikes/stock_debugger.py`). Windows Firewall can have inbound Allow rules for Civ VII
on Public networks (it did on the test machine), in which case other devices on that network can probably
connect. Not tested from a second machine. `UIDebugger 0` closes the port.

## 0.5 Lifecycle harness — partial

`tests/game_harness.py`:

- One `cycle` run passed: ready 9 s after launch, graceful `exitToDesktop`, no process or port
  left, user files byte-identical.
- Later sessions, including hotseat and seven launch-option cases, all tore down cleanly.
- The hotseat session overwrote 8 of the user's autosaves and created 8 more. All were restored;
  the Saves tree matched an independent pre-launch backup (17 files).

Still open:

- the checkpoint itself: 3 consecutive clean launch → ready → setup → Begin Game → teardown cycles;
- graceful quit fails in hotseat (FireTuner is closed), so the game is force-killed.

## 0.6 Baseline

See `DECISIONS.md`. `GameRandomSeed` and `MapRandomSeed` are settable setup parameters; whether a
fixed pair reproduces the same map has not been verified.

## Closing the gate

- **0.1:** replaced by the port-9444 client, which opens a connection per call, so a UI reload cannot leave
  a stale one.
- **0.2:** harness-owned as `tests/integration/test_seat_turns.py`.
- **0.5:** `python -m tests.game_harness cycle --count 3` passed (launch, hotseat setup, Begin Game,
  graceful quit; saves and options identical each time).

## Found while building

- A hotseat game with the curtain left up adds another curtain every turn.
- At difficulty King or lower the game opens a "Choose your advisors" popup on turn 4, even with tutorials
  off.
- The game can silently ignore `sendTurnComplete` (seen on turn 10 of the seeded test game, consistently).
  The bridge now confirms the turn ended and sends again if not.
- A `TRADITIONS` end-turn blocker clears only when an empty policy slot is filled.
- With fixed seeds the test game replayed the same way across runs.
