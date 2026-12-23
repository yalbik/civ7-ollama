# Decisions and baseline

Evidence is in `spikes.md`.

## Baseline (2026-12-22)

| Item | Value |
|---|---|
| Civ VII | engine 1.5.1 (1334128), DX12 exe 1.5.1.41, Steam build 26660673 |
| Ollama | 0.40.25 |
| Model | `muse-glimmer-1.5:latest`, digest `3f2693b5ab12fd2daa553a1ea6f1866cde3c0e3687283c31a637ffdff82e2edf` |
| Seeds | `GameRandomSeed`, `MapRandomSeed` settable; the seeded test game replayed the same way across runs |

## Settled by Phase 0 (do not re-litigate)

1. A true AI seat cannot be actuated. The opponent must be a driven human seat.
2. A second human seat exists only in hotseat, and hotseat closes FireTuner.
3. Mod JavaScript cannot reach the network. All model calls live in an external bridge.
4. `-EnableTuner 1` and `-UIDebugger 1` work as launch options. `UIDebugger` is on by default.

## Transport: the Cohtml UI debugger (owner decision, 2026-12-22)

The bridge and the harness use only the UI debugger on port 9444; no FireTuner code remains. This
replaces FireTuner in spec §2–§13 and in build-prompt constraint 1.

## The Ollama seat's screen

- While the model plays, the agent shows an opaque cover and dismisses the game's hotseat curtain.
  Leaving the curtain up instead stacked one more curtain every turn.
- The cover is lifted only once the next player's curtain is up.

## The mod

- A shell-only UI script adds the panel to the hotseat lobby. `AffectsSavedGames` is 0 (plan said 1):
  it changes no gameplay data, so saves load without it.
- Model and thinking level are the in-game choices built so far. `num_ctx`, personality and pacing stay
  in `config.json` or are not built.
- `fxs-dropdown` still shows a selection whose change event was cancelled, so refusals revert it.

## Long-game testing

- `spikes/fastforward.py` plays both human seats with the agent's own decisions (no model) to reach late
  game quickly. Its Autoplay mode is only for reaching a position: across an age change Autoplay turns seat 2
  into a computer player, which does not happen in a real game, so transitions are tested with
  `--manual-after 0`.
- Turn numbers restart each age, so a lower turn number means a loaded save only within the same age.
- A peace offer is not repeated to the same leader for 6 turns, so the human is not pestered.

## Harness deviations from spec §9

- Kills only the process IDs it launched, never `taskkill /IM Civ7_*`, so it cannot kill a game the
  user started.
- Backs up and restores the whole `Saves` tree and the option files, because test games overwrite
  the user's autosaves. "Delete only what the harness created" is not enough.
- The lock file and backups live in `%LOCALAPPDATA%\ollama-civ7-harness\`, outside the repository:
  one lock per machine, and copies of user saves can never be committed.
- Test games use difficulty Emperor and tutorial level 0: at King or lower the game opens a "Choose
  your advisors" popup on turn 4 that covers the screen.
