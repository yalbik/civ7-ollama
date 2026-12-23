# Civ 7 Ollama Opponent — Implementation Plan

> **Revised after Phase 0 (2026-12-22).** The game is reached through the UI debugger (port 9444), not
> FireTuner (port 4318), and no `AppOptions.txt` edit is needed. Where the text below says FireTuner,
> Tuner4, `EnableTuner` or 4318, read the UI debugger; `bridge/tuner.py` is `bridge/cdp.py`, and
> `executor.py` is `bridge/engine.py` plus `bridge/agent.js`. See `DECISIONS.md`.

Companion to `spec.md`. Order matters: Phase 0 gates everything. Do not build the
full bridge before the seat and channel spikes pass. Each phase ends with a
checkpoint that must pass before the next begins.

## Phase 0 — Spikes (gate; ~days, no user-facing code)

### 0.1 FireTuner + UI operations smoke test
- Enable `EnableTuner 1` in `AppOptions.txt`, start Civ 7, connect from Python
  (port 4318, Tuner4 framing: 8-byte LE header, `CMD:<state-id>:…`, tagged
  percent-encoded eval — port the pattern from `petershk/civ7-autopilot/tuner.py`,
  do not copy wholesale without attribution).
- Verify: enumerate states (`LSQ:`), evaluate in `App UI`, read
  `GameplayMap.getGridWidth()`, `Players.getAliveMajorIds()`,
  `GameContext.localPlayerID`, and a no-op `canStart()` query.
- Checkpoint: script prints map size + player list; reconnect-after-UI-reload works.

### 0.2 Seat spike (the critical one)
- Start a hotseat/local game: human P0, P1 human seat (to be driven), rest AI.
- Drive P1's first turns entirely from Python: read snapshot, issue
  `Game.CityOperations`/`UnitOperations`/`PlayerOperations.sendRequest`, end with
  `GameContext.sendTurnComplete()`, confirm the game advances and P0's turn begins.
- Also probe (do not rely on): can any operation act for a true AI player ID?
  Record the answer; if yes and clean, note the seat-model switch option, but keep
  the hotseat-seat design unless it is demonstrably simpler.
- Checkpoint: a scripted (non-LLM) P1 completes 5 turns, founds a city, sets
  production, moves a unit. If this fails, stop — redesign around whatever the
  probe shows before writing the mod.

### 0.3 Ollama smoke test
- `GET /api/show` for `muse-glimmer-1.5:latest`: confirm thinking values, native
  context; `POST /api/chat` with `num_ctx: 262144`, `think: "high"`, `stream: false`,
  and a small JSON-schema `format`; confirm `message.thinking` and `message.content`
  arrive separately and `ollama ps` shows the model on GPU with CONTEXT 262144.
- Checkpoint: thinking trace logged; schema-constrained JSON parses.

### 0.4 In-game JS capabilities probe
- From FireTuner, probe `typeof fetch`, `typeof WebSocket`, `typeof localStorage`
  in `App UI` and shell contexts. Record results — they decide whether the
  in-game model picker can ever talk to Ollama directly (expected: no) and whether
  a file-bridge fallback is even possible (expected: no). Do not design around
  un-probed capabilities.

### 0.5 Game lifecycle harness spike (the quality gate's foundation)
- Build the prototype of `tests/game_harness.py`: resolve `SteamExe` from the
  registry, launch `steam.exe -applaunch 1295660`, poll TCP 4318, verify a
  probe eval in `App UI`, drive the setup screen + "Begin Game", then tear
  down (`taskkill /F /IM Civ7_*`, wait for process exit **and** port close).
  Probe whether the Steam launch option `-EnableTuner 1` works; if not,
  use backup-and-restore of `AppOptions.txt`.
- Checkpoint: **3 consecutive clean launch → ready → setup → teardown
  cycles** with no leftover `Civ7_*` processes, no open port 4318, and
  `AppOptions.txt` byte-identical to before. If this fails, no later phase
  may rely on manual playtesting to claim quality.

### 0.6 Baseline record
- Record in `DECISIONS.md`: exact Civ 7 patch/build, Ollama version, and
  `muse-glimmer-1.5:latest` digest; whether the Steam seed can be set
  deterministically for Tier 3 (probe `Configuration` seed fields; if it
  cannot, Tier 3 asserts invariants on a fixed small map size only and
  records that limitation); and the Phase 0.4 capability results.
  Later phases must not re-litigate these findings.

## Phase 1 — Bridge skeleton (no mod yet)

- Repo layout:
  ```
  bridge/  tuner.py  snapshot.py  prompts.py  ollama_client.py  actions.py
           executor.py  logger.py  config.py  main.py
  mod/     ollama-opponent.modinfo  ui/setup.js  ui/status.js  text/en_US.xml
  config.json  README.md  .gitignore  requirements.txt  LICENSE  CHANGELOG.md
  DECISIONS.md
  tests/       game_harness.py  conftest.py  unit/  integration/  fixtures/  fakes/
  ```
- Repo hygiene first: `.gitignore` covers `__pycache__/`, `venv/`, `logs/`,
  `state/`, `memory/lessons.md`, `config.json.bak`, and `*-debug.jsonl`;
  pinned `requirements.txt`; `LICENSE` and `CHANGELOG.md` present before any
  game-facing code is written.
- `tuner.py`: serialized, tagged, retried FireTuner client (0.1 pattern).
- `snapshot.py`: fog-of-war-filtered state extraction for one player ID
  (economy, cities, units, tech/civics, diplomacy, map window around settlements
  and units). Start with the §5 domains needed for early game; grow per phase.
- `prompts.py`: versioned prompt assembly — system prompt, legal-option
  menus, derived metrics, phase blocks (spec §4.3), persistent per-instance
  strategy state (§4.2), tactical vs strategist call types, and the
  coherence validator (§4.4). Turn-1 action is gated on the victory plan
  existing. Victory/legacy requirements are queried live from the game,
  never hardcoded. Fixture tests assert the plan is injected, the correct
  phase block appears, and a Science-victory plan rejects a Culture legacy
  pick (and vice versa).
- `ollama_client.py`: `/api/chat` + `/api/show` + `/api/tags`, config from
  `config.json`, validation of model/thinking, timeout, error types.
- `logger.py`: per-instance datetime log, thinking + bridge-authored summaries
  only; `debug.log_raw_json` sibling file, off by default.
- `actions.py`: action JSON schema + pure validation (unit-tested without the game).
- `executor.py`: action → FireTuner JS (`canStart` then `sendRequest`), re-verify,
  blocker detection (`Game.Notifications.findEndTurnBlocking`), legal end-turn.
- `main.py`: poll loop for Ollama-seat turn activation; one batch per turn;
  fallback ladder (§5.2); per-turn caps (§5.3).
- Tests: `pytest` for schema validation, prompt assembly (snapshot fixtures),
  logger formatting, Ollama client against a stub HTTP server. Game-dependent
  code is exercised only in Phase 2/3 playtests. See the Testing Strategy
  section below — integration tests are built alongside the bridge, not bolted
  on at the end.
- Checkpoint: against a live game launched and torn down **by the harness**
  (not started by hand), the bridge drives the seat through 10 turns with a
  *rule-based stub* standing in for Ollama (proves loop + executor), and with
  real Ollama for at least 3 turns on a small map. Teardown leaves no game
  process or open port behind.

## Phase 2 — The mod (setup + status)

- `ollama-opponent.modinfo`: shell ActionGroup (setup/status UIScripts) +
  game ActionGroup; `AffectsSavedGames 1` (setup choice is game-creation-time);
  unique id, version, text via `text/en_US.xml`.
- Shell UIScript: per-slot controller selector (Traditional AI / Ollama),
  max-1 enforcement, model picker (bridge-mediated; read-only + config path when
  bridge absent), readiness indicator (FireTuner + Ollama checks via bridge
  handshake — never direct fetch unless 0.4 proved it). Personality selector
  (default: historical leader; archetype override) and pacing preset selector,
  both setup-time only — the bridge snapshots model/personality/pacing at game
  creation and rejects mid-game changes to them.
- Game UIScript: small status banner (Ollama seat thinking / acting / waiting),
  dismissible; no gameplay mutation from the mod itself.
- Install instructions in README: extract `mod/` into the Mods folder, enable
  `EnableTuner 1`, run `python bridge/main.py --config config.json`.
- README (Definition-of-Done deliverable): complete **For Humans** section
  (prerequisites, install, model download, debug-port setup, startup order,
  game setup, playing, log reading, plain-language troubleshooting, uninstall)
  and complete dense **For AIs** section (canonical paths, exact commands,
  verification per step, config contract, runtime invariants, acceptance
  checks, rollback). An AI given only the README's AI section must be able to
  install and configure the mod for a non-technical user; a human given only
  the Human section must be able to do it alone.
- Checkpoint: new game created and torn down by the harness with P1 = Ollama;
  status banner appears on P1's turn; disabling the mod restores stock behaviour
  exactly; README walked end-to-end by a second reader (human and, separately,
  an AI agent) with no step left ambiguous.

## Phase 3 — Full decision coverage

Add action types domain by domain, each with: schema entry, snapshot fields,
prompt guidance, executor handler, fixture test, and a live playtest turn:
1. Economy/production/focus (early game).
2. Units: move/attack/fortify/improve/explore (warfare threat batches).
3. Tech/civics/policies/government.
4. Diplomacy + deals + city-states + religion.
5. Age transitions + narrative events.
6. Independent Powers (Influence/favour), espionage, and great people —
   each prompt-gated to the victory plan (no spy work or great-person
   assignments without a plan reason), with snapshot domains to match.
- **Prompt packs ship with their domains:** each domain lands with its phase
  block, golden/anti-examples, derived metrics, and coherence rules — not
  as prompt text written after the fact. A domain is not "done" until a
  Tier 3 harness run shows the opponent using it *in service of its
  victory plan* (e.g. diplomacy moves that help the plan, not random deals).
- Prompt changes are reviewed like code: Tier 1 fixture tests + a Tier 3
  harness run before acceptance; prompt version/hash recorded in the log
  header so any bad behaviour can be traced to the exact prompt that caused it.
- Quiet-turn optimisation (§5) only after correctness is proven, behind a flag.
- Checkpoint: one full Antiquity age vs traditional AIs, **launched and
  torn down by the harness**, no stall, log readable via `tail -f`, opponent
  founds/expands/builds/fights without human intervention.

## Phase 4 — Hardening & multi-opponent groundwork

- Save/load mid-game (bridge re-detects seat/turn on reload; UI re-injection;
  strategy state restored from `state/<game-id>.json` and re-validated
  against the live snapshot � Tier 3 test: save, reload, confirm the plan
  survives and no re-derivation is logged).
- Patch resilience: version pin in README; API probe at startup fails loudly
  with the offending call name instead of crashing mid-turn.
- N opponents: per-instance prompt history, per-instance log files, sequential
  turn processing (Ollama serialises anyway); lift `max_ollama_opponents` only
  after a 2-opponent playtest. Same model for all instances initially; per-instance
  model override is a config extension, not a redesign.
- Performance: delta snapshots, history summarisation, prompt-budget guard (§4.1).
- Checkpoint: 50+ turn session, 2 Ollama opponents, no stalls, logs separate.

## Phase 5 — Playability, personality, and learning (spec §10–11)

Only after Phases 1–4 are proven by the harness. This phase is about
*worth playing against*, not fixing correctness:

- **Personality and pacing:** default personality is the *historical
  leader* (spec §10): curated persona packs in `prompts/personas/
  <leader-id>.json` (parameters + signature behaviours/taboos, sourced and
  versioned), data-derived fallback from agenda/ability/attributes, then
  neutral `balanced`. Archetype presets (`balanced` / `aggressive` /
  `expansive` / `diplomatic` / `ruthless` / `chaotic`) are explicit
  overrides only, visible in setup. Pacing presets (`quick` / `standard` /
  `deep`) map to think level, temperature, and strategist cadence. City-role
  and military-doctrine fields in the strategy state, used by Phase 3
  domains. Persona fixture tests: curated pack loads and changes prompt
  parameters; unknown/modded leader falls back data-derived without
  crashing; persona never overrides coherence.
- **Launcher and doctor:** `bridge/launch.py` (Ollama → bridge → game, in
  order) and `bridge/doctor.py` (plain-language preflight: Python, Ollama +
  model, GPU context, `EnableTuner 1`, mod install, config validity).
  README Human section leads with the launcher; manual steps stay as fallback.
- **Cross-game learning:** `memory/lessons.md` — tagged, patch-versioned,
  strategist-only injection, one-command reset; debrief generator
  (`debrief-<datetime>.md`) from log + strategy state.
- **Robustness:** patch/Ollama version pinning + startup probe, conflicting-
  mod warnings, save/load and crash recovery without losing strategy state
  or the open log, config validation with `config.json.bak`.
- Checkpoint: two harness-run games with different personalities (one
  historical-leader default, one archetype override) show visibly different,
  plan-coherent behaviour; a modded/unknown leader falls back data-derived
  cleanly; doctor catches a deliberately broken setup (wrong model tag,
  tuner off) with a plain-language fix; a debrief is generated for a
  completed test game.

## Testing Strategy

Automated integration testing is feasible, but only locally and in layers.
The bridge's external design (FireTuner + HTTP, no in-mod networking) is what
makes it possible. There is no headless Civ 7, and the game is proprietary,
Steam/GUI-only, so **real-game tests cannot run in CI** — they are gated,
local-only tests run nightly or on demand, and CI runs everything below the
real-game layer.

### Layout

```
tests/
  unit/          # pure logic, no servers, no game
  integration/   # gated: @pytest.mark.integration, skipped unless CIV7_INTEGRATION=1
  fixtures/      # recorded snapshot JSON, recorded FireTuner responses, stub-model scripts
  fakes/
    fake_tuner.py   # Tuner4-protocol server replaying recorded game responses
    fake_ollama.py  # HTTP stub for /api/chat, /api/show, /api/tags
```

### Tier 1 — Unit / contract tests (CI-safe)

Schema validation, prompt assembly from snapshot fixtures, logger formatting,
config parsing, and the `canStart`-then-`sendRequest` decision logic in
`executor.py` (pure functions, no I/O). Fog-of-war filtering gets its own test:
a fixture snapshot containing hidden information must not leak into the prompt.

### Tier 2 — Bridge↔service integration (no game, CI-safe)

- `ollama_client` against `fake_ollama`: malformed JSON, unsupported `think`
  level (fallback to model default + warning), timeout, unknown model tag
  (fail loudly, never substitute), `num_ctx` actually sent as 262144.
- `executor` against `fake_tuner`: generated JS shape, tag/retry/reconnect
  behaviour, and — critically — illegal or unowned-target actions produce
  **no** `sendRequest`.
- Full turn loop with the deterministic rule-based stub model against
  `fake_tuner`: snapshot → prompt → actions → execution → blocker check →
  legal end-turn, including the fallback ladder (invalid batch → re-prompt →
  heuristic unstick) and the §5.3 caps.

### Game lifecycle harness (Tier 3 prerequisite)

`tests/game_harness.py` is the only code allowed to start or kill Civ 7.
It implements spec §9: Steam-registry `SteamExe` resolution,
`-applaunch 1295660`, readiness gating on port 4318 + `LSQ:` + a probe eval
in `App UI` (never a fixed sleep), reversible `EnableTuner 1` (launch option
first, backup-and-restore `AppOptions.txt` fallback), FireTuner-driven setup
and "Begin Game", and unconditional teardown in a pytest fixture finalizer
(graceful quit → `taskkill /F /IM Civ7_*` + stray `FiraxisCrashReporter.exe`
→ wait for process exit and port close → restore `AppOptions.txt` → clean up
test saves). It refuses to run if a Civ 7 process is already running unless
`--adopt-running-game` is passed, and holds a single-instance lock file.
The harness must itself be tested (Phase 0.5: 3 consecutive clean cycles)
before any Tier 3 test trusts it.

### Tier 3 — Real-game integration (local only, gated, harness-owned)

Requires `CIV7_INTEGRATION=1` and a Civ 7 install; the harness brings the
game up and down itself — tests never assume a manually started game and
never hand-kill processes. Use a fixed small map and seed, the stub model
(never the real LLM for determinism), and assert **invariants, not exact
moves**: turns advance, a city is founded, production is set, a unit moves,
`sendTurnComplete` never fires while blockers exist or the seat is not ours,
and the game never stalls across 5–10 turns. The Phase 0.2 seat spike is
this test, formalised — promote its script into
`tests/integration/test_seat_turns.py` rather than leaving it as a one-off.
A Tier 3 test is accepted only after **≥3 consecutive clean runs from a
fresh launch each time**; one green run proves nothing. These tests are
expected to be flaky after game patches; quarantine (skip with a
`spikes.md` note) instead of weakening assertions to make them pass.

### Tier 4 — Real-Ollama smoke (local only, occasional)

Three turns against `muse-glimmer-1.5:latest`: assert `ollama ps` shows the
model on GPU at CONTEXT 262144, `message.thinking` is present and lands in the
log, and the response parses against the action schema. Assert invariants
only — the model is non-deterministic. Do not gate merges on this tier.

### Tier 5 — Mod UI (manual checklist, not automated)

Setup-screen selection (Traditional AI / Ollama, max-1 enforcement), status
banner on the Ollama seat's turn, and stock behaviour when the mod is disabled.
FireTuner DOM probing may work but is brittle against patches; keep a short
manual checklist in `tests/manual-checklist.md` and run it at each phase
checkpoint. Automate only if probing proves stable across two patches.

### Rules

- **Quality gate:** no phase checkpoint passes on manual playtesting alone.
  Every checkpoint that touches the game must be demonstrated by a harness
  run (Tier 3), repeated ≥3 times from a clean launch. Manual play is for
  discovery only; the harness run is the evidence.
- Every new action type (Phase 3) ships with a Tier 1 fixture test **and** a
  Tier 2 fake-tuner test in the same commit; the Tier 3 playtest proves it in
  the real game.
- Record new fixtures from real games (via FireTuner) whenever a snapshot or
  response shape changes; never hand-invent fixture shapes.
- Default `pytest` run must pass with no game, no Ollama, and no GPU. The
  integration tiers opt in explicitly.

## Risks & mitigations

| Risk | Mitigation |
|---|---|
| FireTuner removed/changed in a patch | Phase 0 gate; startup probe; keep executor JS isolated in one module for re-probing; file-bridge only if 0.4 shows FS access |
| Game will not launch / port never opens (Steam, crash reporter, tuner off) | Harness readiness polling with diagnostics, crash-reporter cleanup, reversible tuner enable; never a fixed-sleep launch |
| Test kills the user's own game | Harness refuses to run with a pre-existing `Civ7_*` process unless `--adopt-running-game`; only kills processes it launched |
| AI-seat actuation impossible | v1 hotseat-seat design (proven pattern); document "driven human seat" honestly |
| 256k context too slow / OOM on second GPU | `ollama ps` check; delta snapshots; history cap; `num_ctx` configurable; GPU pinning documented |
| Model emits invalid actions | Schema + `canStart` validation, one re-prompt, heuristic unstick, turn caps |
| End-turn stall from popup | Blocker detection loop, popup actions, §5.3 caps |
| Fog-of-war leak makes opponent unfair | Snapshot filtered by player knowledge only; test by inspecting prompts |
| Mod breaks stock setup screen | Shell script is additive only; checkpoint: disable → stock behaviour |

## Definition of done (v1)

A fresh player can: install the mod + bridge, pick "Ollama opponent" for one
slot, watch `muse-glimmer-1.5:latest` play a full Antiquity age as a credible
opponent, and read a single human-readable log file per game explaining (via its
own thinking) why it did what it did. The README's Human section alone suffices
for a non-technical user to install and run it, and its AI section alone suffices
for an AI assistant to install and configure it for them. And the quality of
all of the above is demonstrated by the harness: Tier 3 tests that launch the
game, play it, and tear it down automatically, passing ≥3 consecutive times
from a clean launch — not by a developer's manual playtest. Phase 5 adds the
make-it-awesome layer without weakening any of it: distinct personalities
that still play coherently, a one-click launcher, cross-game lessons, and a
post-game debrief.
