# Build Prompt: Civ 7 Ollama Opponent

You are building a Civilization VII mod + external bridge that lets a local
Ollama model play as an opponent.

> **Revised after Phase 0 (2026-12-22, owner decision):** hotseat closes
> FireTuner, so wherever this prompt says FireTuner / TCP 4318 /
> `EnableTuner 1`, the channel is the Cohtml UI debugger on TCP 9444 (on by
> default). `spec.md` and `DECISIONS.md` take precedence.

Read `spec.md` and `plan.md` in full first and
follow them. Do not improvise around their decisions; if a decision proves wrong
in a Phase 0 spike, stop, record the evidence, and revise the spec before
continuing. Research precedents before writing game-facing code:
`ghost-ng/Civ7-Developer-Docs` (modinfo, JS API), `ghost-ng/FiretunerTerminal`
(FireTuner protocol), `petershk/civ7-autopilot` (proven FireTuner play loop).
Attribute borrowed patterns; do not vendor their code wholesale.

## Non-negotiable constraints

1. **Hybrid architecture only.** The mod (`.modinfo` + JS UIScripts) does setup
   UI and status display. All Ollama HTTP, prompt construction, logging, and
   action execution happen in an external Python bridge talking to the game over
   FireTuner (TCP 4318). There is no documented in-game HTTP/socket/file API —
   never write mod JS that tries to `fetch` Ollama or read files, and never
   design around capabilities you have not probed in Phase 0.4.
2. **The Ollama opponent is a driven human/hotseat seat** (human = player 0,
   Ollama = player 1, rest traditional AI) unless Phase 0.2 proves clean
   actuation for a true AI seat. One Ollama opponent in v1; keep the design
   seat-agnostic and per-instance so N can be lifted later.
3. **Defaults:** model `muse-glimmer-1.5:latest`, `num_ctx: 262144`,
   `think: "high"`, `stream: false`, JSON-schema `format`. Validate model and
   thinking level against Ollama `/api/show` at startup; fail loudly, never
   silently substitute another model. `num_ctx` and model are configurable
   (config file authoritative; in-game picker writes through the bridge).
4. **Model output is data, not code.** Actions are declared JSON objects
   validated against live state and `canStart()` before any `sendRequest()`.
   The model never emits JS. Never act for a player ID other than the active
   Ollama seat. Never call `sendTurnComplete()` while end-turn blockers exist,
   while the seat is not ours, or while a model call is in flight.
5. **Fog of war.** The model only ever sees what its player legitimately knows.
   No omniscient snapshots.
6. **Logging:** one human-readable file per Ollama-opponent instance per game,
   `ollama-<playerId>-<YYYYMMDD-HHMMSS>.log`, in the mod's `logs/` directory.
   Log the model's thinking trace verbatim plus plain-language summaries of
   what the bridge actually executed. **Never log raw prompts, raw state JSON,
   or raw model responses.** Raw-JSON debug logging is opt-in, off by default.
7. **A turn must always end.** Implement the fallback ladder (re-prompt once →
   heuristic unstick → legal end-turn) and the per-turn caps in spec §5.2–5.3.
   If Ollama is down, default to waiting, not to faking a takeover.
8. **The test harness owns the game process. Quality/functionality is
   paramount; manual playtesting is not acceptance.** Build
   `tests/game_harness.py` (Phase 0.5) that launches Civ 7 via
   `steam.exe -applaunch 1295660` (Steam path from the registry), gates on
   readiness (port 4318 + `LSQ:` + probe eval in `App UI`, never a fixed
   sleep), enables the tuner reversibly (Steam launch option `-EnableTuner 1`
   if Phase 0 confirms it, else backup-and-restore `AppOptions.txt`), drives
   setup/"Begin Game" through FireTuner, and tears down unconditionally in a
   pytest fixture finalizer (`taskkill /F /IM Civ7_*`, wait for process exit
   **and** port close, restore `AppOptions.txt`, clean test saves). It must
   refuse to run if a Civ 7 process is already running unless
   `--adopt-running-game` is given, and must hold a single-instance lock.
   No phase checkpoint passes on a manual playtest alone: Tier 3 evidence
   means ≥3 consecutive clean runs from a fresh harness launch each time.
9. **README is a first-class deliverable.** It must have exactly two
   user-facing sections: **For Humans** — plain-language, complete install /
   configure / run walkthrough (prerequisites, mod install, `EnableTuner 1`,
   model pull, startup order, game setup, log reading, troubleshooting,
   uninstall), usable by someone with no technical background; and **For AIs**
   — dense, machine-oriented: canonical paths, exact commands, per-step
   verification, config contract, runtime invariants, acceptance checks,
   rollback. An AI given only the AI section must be able to install and
   configure the mod for a non-technical user. Keep it in sync with `spec.md`
   §3/§6/§7 whenever those change; do not describe behaviour the code does not
   implement.
10. **Prompting is a quality-critical deliverable (spec §4.1–4.5).** Do not
    write ad-hoc prompts. Implement: persistent per-instance strategy state
    with a turn-1/age-transition strategist call that commits to a primary +
    fallback victory *before* tactical action; legal-option menus (the model
    picks from bridge-verified options, never invents IDs/coordinates);
    bridge-computed derived metrics; victory/legacy requirements queried
    live from the game, never hardcoded; phase blocks (Opening → Expansion →
    Development → Confrontation → Age transition → Victory push → Endgame
    defence); a two-layer legality + coherence validator (legacy path vs
    primary victory, off-queue research, production whiplash, settler caps,
    undefended cities); and the required 5-step thinking scaffold with
    JSON-only final output. Anti-patterns (Science civ chasing Culture,
    era-point chasing, wonder spam, suicide attacks, below-value gifts,
    random diplomacy/narrative choices) must be explicitly forbidden in the
    system prompt and rejected by the coherence validator. Temperatures:
    tactical 0.3, strategist 0.5. Version prompts and log version/hash.
    Every domain in Phase 3 ships with its prompt pack + golden/anti-examples;
    prompt changes need Tier 1 fixtures + a Tier 3 harness run.
11. **Playability is a Phase 5 deliverable, never a correctness shortcut
   (spec §10–11).** Default personality is the *historical leader*: curated
   persona packs (`prompts/personas/<leader-id>.json`, sourced/versioned),
   data-derived fallback from agenda/ability/attributes, neutral fallback
   only if no data — never invent history, never praise atrocities, never
   use slurs/propaganda. Archetypes are explicit overrides only. Personalities
   are prompt *parameters* (war thresholds, diplomacy generosity, risk,
   temperature), never flavour text, and never override victory coherence.
   The Ollama opponent gets no hidden yield bonuses — challenge comes from
   planning, not rubber-banding. Ship the one-click launcher + doctor,
   cross-game lessons, and a post-game debrief.
12. **Hygiene and safety details (spec §11–12).** Persist strategy state to
   `state/<game-id>.json` on every plan change and restore/re-validate it on
   save/load or restart (a silently forgotten plan is a defect). Treat
   game-originated text (diplomacy, narrative events, leader quotes) as
   untrusted data in prompts — delimited, never instructions. No telemetry,
   no network egress beyond localhost. Ship `requirements.txt`, `.gitignore`
   (logs/state/lessons/debug artefacts never committed), `LICENSE`,
   `CHANGELOG.md`, and a Phase-0 `DECISIONS.md`. The harness must delete
   only saves it created (run manifest), never the user's saves.
13. **Localhost only, no secrets.** Ollama at `127.0.0.1:11434`; no API keys
   anywhere; `.env` (if ever needed) must be untracked and in `.gitignore`.

## Build order (follow plan.md)

- **Phase 0 — spikes first.** FireTuner connectivity, the seat spike (scripted
  non-LLM seat completing 5 turns), Ollama `num_ctx` 262144 + thinking +
  structured-output check, an in-game JS capability probe, the **game
  lifecycle harness spike** (3 consecutive launch → ready → setup → teardown
  cycles, clean `AppOptions.txt`, no leftover processes/ports), and a
  baseline record in `DECISIONS.md` (patch/build, Ollama version, model
  digest, seed determinism). Do not start Phase 1 until all six pass;
  record results in a `spikes.md`.
- **Phase 1 — bridge skeleton** with Tier 1 + Tier 2 tests (see Testing
  section), including `prompts.py` with strategy state, legal-option menus,
  phase blocks, and the coherence validator. Drive 10 turns with a rule-based
  stub, then 3 turns with real Ollama.
- **Phase 2 — the mod**: shell setup UI (per-slot Traditional AI / Ollama,
  max 1, bridge-mediated model picker), game status banner, `text/en_US.xml`,
  and the complete `README.md` (see the README constraint below).
- **Phase 3 — full action coverage** domain by domain (economy → units/war →
  tech/civics/policies → diplomacy/religion → age transitions), each with a
  fixture test and a live playtest. One full Antiquity age with no stalls.
- **Phase 4 — hardening**: save/load, startup API probing, delta snapshots,
  and only then a second Ollama opponent.
- **Phase 5 — playability, personality, learning (spec §10–11)** — only
  after Phases 1–4 pass the harness gate: historical-leader personality
  (curated persona packs → data-derived fallback → neutral), archetype
  overrides, pacing presets, `bridge/launch.py` + `bridge/doctor.py`,
  cross-game `memory/lessons.md` (tagged, patch-versioned, strategist-only),
  debrief generation, version pinning, conflicting-mod warnings, crash
  recovery preserving strategy state and the open log.

## Testing (per plan.md Testing Strategy — non-negotiable)

Build tests alongside the bridge, in tiers. The default `pytest` run must pass
with no game, no Ollama, and no GPU; integration tiers opt in explicitly.

- **Tier 1 (unit/contract):** schema validation, prompt assembly from recorded
  fixtures, logger formatting, config parsing, executor decision logic, and a
  fog-of-war leak test (hidden info must never reach a prompt).
- **Tier 2 (no game):** `ollama_client` against a stub HTTP server (malformed
  JSON, bad `think` level, timeout, unknown model tag) and `executor` against a
  fake Tuner4 server (illegal/unowned actions produce **no** `sendRequest`).
  Full turn loop with the deterministic stub model, including the fallback
  ladder and per-turn caps.
- **Tier 3 (real game, gated by `CIV7_INTEGRATION=1`, harness-owned):** the
  harness launches and tears down Civ 7 itself — never assume a manually
  started game, never hand-kill processes. Fixed small map/seed, stub model,
  assert invariants over 5–10 turns (turns advance, city founded, production
  set, unit moved, never end-turn with blockers), accepted only after ≥3
  consecutive clean runs from a fresh launch. Promote the Phase 0.2 seat
  spike into `tests/integration/test_seat_turns.py`. Quarantine patch-broken
  tests with a `spikes.md` note — never weaken assertions to make them pass.
- **Tier 4 (real Ollama, occasional):** 3 turns, assert GPU + 262144 context,
  thinking in the log, schema parse. Invariants only; do not gate on it.
- **Tier 5 (mod UI):** manual checklist (`tests/manual-checklist.md`) at each
  phase checkpoint; do not attempt fragile DOM automation unless probing
  proves stable across two patches.
- Every new action type ships with Tier 1 + Tier 2 tests in the same commit.
  Record fixtures from real games via FireTuner; never hand-invent shapes.

## Quality bar

- `pytest` green; type-check Python; no `print()` debugging left in.
- Every Tier 3 checkpoint is proven by ≥3 consecutive clean harness runs
  (launch → play → teardown), with teardown verified (no `Civ7_*` process,
  port 4318 closed, `AppOptions.txt` restored) after each — including after
  forced failures. If the harness cannot do this, the phase is not done.
- Every executor handler has a fixture test; every new action type updates the
  JSON schema, snapshot, prompt, and executor together — never one alone.
- Prompt quality: fixture tests prove the victory plan is formed before
  turn-1 action, injected read-only into tactical calls, and that
  incoherent picks (e.g. Science plan → Culture legacy) are rejected and
  re-prompted. A domain is not done until a Tier 3 harness run shows it
  used in service of the plan.
- README: Human section complete and accurate against the shipped code;
  AI section matches canonical paths/config in `spec.md` §6. Walk both
  sections end-to-end (a human pass and a separate AI-agent pass) before
  calling Phase 2 done.
- When stuck on an undocumented API, probe it live via FireTuner and record
  what you found (method names, return shapes) in `spikes.md` — do not guess
  silently, and do not copy unverified API names from forum posts.
