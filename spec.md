# Civ 7 Ollama Opponent — Specification

Status: revised after Phase 0 (2026-12-22); implementation in progress. The bridge reaches the game through
the **Cohtml UI debugger (TCP 9444)**, not FireTuner, because hotseat games close FireTuner. Evidence is in
`spikes.md`, settled decisions in `DECISIONS.md`. See `plan.md` for sequencing.

`README.md` is the canonical user-facing deliverable for install, configuration, and operation. It has two sections: a plain-language **For Humans** walkthrough (complete setup for a non-technical user) and a dense **For AIs** specification (preconditions, exact paths/commands, verification, invariants) so a non-technical user can hand the README to an AI assistant to install the mod for them. The README must be kept in sync with §3, §6, and §7 whenever those change; it is a Definition-of-Done item (see `plan.md`).

## 1. Goal

A Civilization VII opponent whose decisions — economy, city/town management, production,
unit movement and warfare, research/civics, policies, diplomacy, religion, age transitions —
are made by a local Ollama model, well enough to be a *worthy opponent*, not a scripted
autopilot. The human plays normally; the Ollama opponent plays its own turns on its own.

Initial scope: **one** Ollama opponent, rest traditional AI. Architecture must allow more
Ollama opponents later (N instances, one model session per opponent, one log file each).

## 2. Feasibility verdict

**Feasible, with one hard architectural constraint and one Phase-0 spike.**

### 2.1 What is proven

- Civ 7 is scripted in **JavaScript** (TypeScript-compiled, Coherent Labs/Cohtml UI),
  replacing Civ VI's Lua. Mods declare loadable JS via `.modinfo`
  (`<UIScripts>`, `<MapGenScripts>`, `<ScenarioScripts>`, `<UpdateDatabase>`, …) with
  `scope="game"` / `scope="shell"` ActionGroups. Local mods live in
  `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods\<mod>\`.
- The UI JS exposes a rich gameplay API: `Game.*Operations.sendRequest/canStart`
  (Unit/City/Player/DiplomacyDeals), `GameContext.sendTurnComplete`,
  `Players`, `player.Cities/Units/Treasury/Diplomacy`, `GameplayMap`, `engine.on("TurnBegin"…)`.
- **Debug interfaces** — the game ships two that run JavaScript in the UI context: **FireTuner** (TCP 4318,
  off by default) and the **Cohtml UI debugger** (Chrome DevTools Protocol, TCP 9444, on by default).
  `ghost-ng/FiretunerTerminal` documented both, and that the game closes FireTuner in multiplayer and
  hotseat. `petershk/civ7-autopilot` proves end-to-end LLM play through `Game.*Operations`.
- Ollama `POST /api/chat` supports `think` (levels discovered via `/api/show`),
  `format` JSON-schema structured outputs, and `options.num_ctx`. The target model is
  installed locally: `muse-glimmer-1.5:latest` (27.9B, Q4_K_S, native context 1,048,576,
  capabilities: completion, vision, tools, thinking; thinking values
  `low|medium|high|xhigh`, default `xhigh`). Requesting `num_ctx: 262144` is therefore
  legal; VRAM is assumed plentiful (dedicated second GPU) but must still be verified
  with `ollama ps` (see §7).
- **Game lifecycle is automatable** (proven, `spikes.md` 0.5): `steam.exe -applaunch 1295660`, poll port
  9444 for readiness, create the hotseat game and press Begin Game through the same calls the menus make,
  quit with `engine.call('exitToDesktop')`. There is no headless mode — the real GUI game is launched.

### 2.2 The constraint: no in-game networking

Probed in Phase 0.4: `fetch` is undefined, and `XMLHttpRequest` and `WebSocket` exist but nothing they send
leaves the game. A "pure mod that calls Ollama" is **not** buildable.

### 2.3 The architecture that follows

A **hybrid**:

1. A real mod (`.modinfo` + UIScripts) providing status display.
2. An **external Python bridge** (runs alongside the game) that talks to the game
   only over the UI debugger (`127.0.0.1:9444`) and to Ollama only over HTTP (`127.0.0.1:11434`).
   All Ollama calls, all prompt construction, all logging live in the bridge — never
   in the mod.

The bridge injects `bridge/agent.js` into the game UI. It enforces seat ownership, `canStart()` and fog of
war inside the game, and is re-injected after any UI reload.

**Security:** the debugger runs code without authentication and listens on all network interfaces
(`0.0.0.0:9444`) even with stock settings. The README must tell users how to block it with a firewall rule
(localhost keeps working) or `UIDebugger 0`.

### 2.4 The seat (settled in Phase 0.2)

- A true AI seat cannot be actuated (`canStart` is false and requests are ignored).
- A second human seat exists only in **hotseat**.

The Ollama opponent is therefore a **driven hotseat seat** (human = player 1 in the UI, ID 0; Ollama =
player 2, ID 1; remaining majors = traditional AI). The bridge detects its turn by
`GameContext.localPlayerID`. While it plays, an opaque cover ("Ollama is thinking") hides its map from the
person at the keyboard; the game's own hotseat curtain is dismissed underneath. The cover lifts only when
the next human curtain is up. Everything is keyed by player ID.

Single-player/local only in v1. Network multiplayer and save-sharing with a non-Ollama build are out of
scope.

## 3. User-visible behaviour

### 3.1 Game setup

The user creates a **hotseat** game. The mod adds an **Ollama opponent** box to the hotseat lobby:
Player 2 is **Traditional AI** or **Ollama** (which makes that slot human), plus the model and thinking level.
Without the bridge running, choosing Ollama is refused and the slot stays with the game's AI. At most one
Ollama opponent in v1; the bridge drives `game.seat` from `config.json`.

### 3.2 Model, personality, and pacing selection

**In-game menus are the primary way to set up a game; the config file is
the fallback, not the only way.** The setup screen (shell UIScript) offers,
per Ollama opponent: controller choice (Traditional AI / Ollama), model
(listed from Ollama `GET /api/tags`, via the bridge), `num_ctx` (default
**262144**), thinking level (default **high**), personality (default:
historical leader; archetype override, §10), and pacing preset
(`quick` / `standard` / `deep`).

- **Why menus need the bridge:** mod JS has no Ollama access (§2.2), so the
  panel talks to the bridge through the UI debugger. With the bridge down the panel
  is read-only — it shows the current `config.json` values and the config
  file's path, and the Ollama slot refuses to start a game. With the bridge
  up, panel changes write `config.json` through the bridge (atomically,
  previous good copy kept as `config.json.bak`).
- **Locked at game creation:** model, personality, and pacing are read by
  the bridge when a game starts and snapshotted into that instance; they
  cannot be changed mid-game (a mid-game model/personality swap would
  invalidate the strategy state). They apply to the *next* game. Advanced
  settings (logging verbosity, fallback behaviour, debug flags) stay
  config-file only, by design.
- **Config file (always available, on-disk source of truth):**
  `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods\ollama-opponent\config.json`
  (mirrored in the repo for editing). The in-game panel writes through the bridge;
  the mod JS itself never fetches Ollama. If the bridge is down the panel is read-only
  and points at the config file.
- Default model: **`muse-glimmer-1.5:latest`**. Exact name matching: if the tag is
  absent, the bridge fails loudly at startup with the list of installed models; it
  must never silently substitute another model.

### 3.3 Thinking and logging

- Thinking is **on** by default (`think: "high"`; configurable `true|false|low|medium|high|xhigh`).
  The level is validated against `GET /api/show` for the selected model; unsupported
  values fall back to the model's default and are logged as a warning.
- **One log file per Ollama-opponent instance per game session**, named
  `ollama-<playerId>-<YYYYMMDD-HHMMSS>.log` in the mod's `logs/` directory
  (datetime from game start, local time). `tail -f` must be pleasant: short
  human-readable lines, blank line between turns, no JSON dumps.
- Contents: turn number, age, phase, the model's **thinking trace** (verbatim, from
  `message.thinking`), and a plain-language summary of *what the bridge actually
  executed* (bridge-authored, e.g. `Turn 14 — built Granary in capital, moved Scout
  (12,18)->(13,18)`). **Never** log raw prompts, raw state JSON, or raw model
  responses (the JSON actually sent to the game). A separate opt-in debug flag
  (`debug.log_raw_json`, default `false`) may write a sibling `*-debug.jsonl`; it is
  off by default and must be mentioned in the log header when on.
- Log rotation is by instance, not size: a new game start (new `GameContext` /
  turn-0 detection) opens a new file. `keep_alive: "30m"` keeps the model loaded
  between turns so a 256k-context prompt isn't reloaded every turn.

## 4. Decision model

The bridge never lets the model issue raw engine calls. It is a strict pipeline:

```
snapshot (fog-of-war filtered, for Ollama player only)
  -> prompt (system rules + compressed history + snapshot + pending decisions)
  -> POST /api/chat  (stream:false, format: JSON schema, think:<level>, num_ctx:262144)
  -> parse + schema-validate + range/legality pre-check
  -> execute in the game UI: canStart() then sendRequest(); re-verify state
  -> loop within the turn while end-turn blockers exist (bounded, see §5.3)
  -> sendTurnComplete() only when legal and the seat is still ours
```

Model output is a list of **declared action objects** (see §5), never free-form JS.
The bridge is the only component that translates actions into engine calls.

### 4.1 Prompt architecture

Prompting quality is a first-class requirement, on par with executor correctness:
the game is only as good an opponent as the prompts make it. The bridge owns
prompt construction (`bridge/prompts.py`); prompts are versioned (prompt version
+ hash in the log header), and every change is a reviewed, tested change —
never an unrecorded edit.

- **System prompt (constant):** role and win condition, difficulty framing
  ("play to win, do not play for the human; do not gift free wins"), fog-of-war
  honesty ("you only know what is in this snapshot; say 'unknown' rather than
  inventing values"), the action vocabulary, the anti-pattern catalogue
  (§4.4), and the rule: decide in thinking, answer only in the JSON schema.
- **Legal-option menus, not free invention:** for every pending decision the
  bridge enumerates the *legal* options it has already verified (IDs, names,
  costs, completion times). The model picks from the menu; it never invents
  IDs, unit types, or tile coordinates. A pick outside the menu is rejected
  before execution. This single rule eliminates most hallucinated-action
  failures.
- **Derived metrics, not raw dumps:** the snapshot carries bridge-computed
  facts the model cannot derive reliably from raw state — victory progress
  per condition, yield standings *as known*, turns to completion, threat
  radius, era-score deficit, boosted vs unboosted tech/civics. Victory and
  legacy-path requirements are queried live from the game's own data
  (`GameInfo` / rules text) at prompt time and injected as verified text —
  never hardcoded thresholds, which patches and expansions invalidate.
- **Two call types:** a per-turn *tactical* batch (plan injected read-only)
  and a *strategist* review (plan is editable, §4.2). One tactical call per
  turn by default; follow-up calls only while end-turn blockers remain.
- **History:** last K turns' bridge-authored summaries + the current strategy
  state (§4.2); full snapshots are never retained. The history file
  (`state/<game-id>-seat<N>.history.json`) is persisted with the strategy
  state, so a bridge restart keeps the Recent turns view. Context budget guard:
  estimate tokens; if a snapshot would exceed `num_ctx - reserve`, drop
  oldest history first, then visible-map detail — never the strategy state,
  pending decisions, or economy/unit/city essentials.
- **Temperature:** tactical calls `0.3` (consistent execution), strategist
  calls `0.5` (deliberation), both configurable. The model receives only
  information the Ollama player legitimately knows. No omniscient state.

### 4.2 Victory plan and strategy state

A 256k context window is not memory, and a per-turn model with no plan is a
random action generator. The bridge therefore maintains a **persistent,
per-instance strategy state** (structured JSON, one per Ollama opponent):
primary victory, fallback victory, opening plan, tech/civic priority queues,
a rolling task chain (`next_tasks`), war stance, era-score targets,
age-transition plan, and commitments (e.g. "finish Granary before any district").

- **Formed early, before acting:** on turn 1 (and at each age transition),
  a dedicated strategist call sees leader/civ uniques, attributes and
  mementos, starting terrain/resources, map shape (coastal/continent),
  difficulty, and visible neighbours — and must commit to a primary +
  fallback victory with a scoring rationale. Tactical action on turn 1 is
  gated on the plan existing.
- **Victory selection is evidence-based:** the model must score each
  condition (Scientific, Cultural, Economic, Military, Score) against the
  civ's actual yield engines and starting position. A civilization whose
  engines do not produce the required yield (e.g. a Science-oriented civ
  with no tourism/culture engine choosing Cultural) is rejected by the
  coherence validator (§4.4) unless the strategist explicitly proves the
  engine exists. Score victory is a legitimate *fallback* in the final
  age, never a lazy turn-1 pick.
- **Legacy-path coherence:** each age's legacy path is chosen to serve the
  primary victory (Science legacy → Science victory, etc.). Deviating is
  allowed only with an explicit justification in thinking (era-progression
  or attribute unlock outweighs alignment) and a log entry. Chasing era
  points for their own sake is an anti-pattern: era progression advances
  the age, it is not victory.
- **Lock-in discipline:** the primary victory does not change on a tactical
  call. Changes happen only in a strategist review, only with a trigger
  (milestone missed twice, victory lead lost to a visible rival, civ/leader
  changed at age transition, engine destroyed by war), and only with an
  impact analysis logged in plain language.
- **Cadence:** strategist review every 10 turns, at every age transition,
  and on trigger. Between reviews the tactical model executes the plan; if
  reality diverges, it must flag the divergence in its action `reason`
  rather than silently improvising a new strategy. The last few divergences
  are shown back to the model on the next turn; the same divergence flagged
  three turns in a row forces an early review instead of waiting for the
  cadence.
- **Task chain:** the strategist hands down `next_tasks` — a short, ordered,
  checkable list of steps for the next few turns. Each tactical answer reports
  `completed_tasks` and `blocked_tasks`; the bridge applies them to the chain
  and persists it with the strategy state, so tasks survive restarts and are
  replaced wholesale at each review. A settlement task must name a tile, a
  river, or the terrain and yields behind it.
- **Campaign plan:** the strategist also writes `campaign_plan` (the rest of
  this age and into the next), `settlement_targets` (named sites, each with a
  tile and a reason, that a founder must march to and found on), and the
  bridge tracks `done_research` (tech and civics already seen in progress) so
  queues stop re-queuing finished items under mastery labels. All three are
  rendered into every tactical prompt, so the medium- and long-term plan is
  present on every turn, not only on review turns. A review may refine the
  campaign plan but must not drop research the bridge has already recorded.
- **Settlement urgency:** expansion is not a phase that expires. While the
  settlement cap is open, the phase stays Expansion (or the expansion guide
  is injected) until there is a founder on the field; a founder is never
  dropped from decisions by the unit cap or the readiness filter, and the
  coherence layer forces a settler when there is room and no founder, and
  forbids holding a founder idle. Towns with an empty queue get production
  decisions like cities.

### 4.3 Phase prompts

The bridge determines the phase from age, turn, and era progression (the
model never self-classifies), and injects a phase block with ordered
objectives, priorities, and forbidden moves:

| Phase | Objectives (in priority order) | Forbidden / discouraged |
|---|---|---|
| Opening (turns 1–~10) | First city placement, worker/scout/settler order, first tech/civic, first district site | Wonder spam, early war, district placement before the city role is set |
| Expansion | Settlement targets, economy enablers, first military core, infrastructure | Settler spam, founding in unreachable/duplicate-luxury spots, ignoring defence |
| Development | Yield engines for the chosen victory, civic/attribute tree, religion, trade routes | Production switching mid-build, skipping boosted tech/civics without reason, policy churn |
| Confrontation | Threat batches, war only if plan/stance says so, diplomacy as leverage | Suicide attacks, undeclared-surprise wars, gifting resources below value |
| Age transition | Next civ/leader preserving the victory engine, legacy-path completion, advanced-start cards | Picking a civ that destroys the victory engine, legacy-path switch with no justification |
| Victory push (final age / lead) | Convert to victory points, defend the lead, score fallback only if victory is provably unreachable | Abandoning a winnable victory for score without proof |
| Endgame defence | Hold cities, protect victory infrastructure | Trading away victory-critical assets, ending turns with idle legal moves |

Phase blocks are short and assertive ("DO NOT…"), not essay-length: the
model's thinking budget goes to *this turn's* decisions, not re-reading a
novel. A small set of reviewed **golden examples** (one good turn per phase,
plus one worked anti-example) is included in the system prompt; examples
are added only from real playtests, never invented.

### 4.4 Coherence guardrails and edge cases

Validation has two layers: *legality* (§5.1, `canStart`) and *coherence*
(bridge check against the strategy state and phase block). Coherence
violations (legacy path vs primary victory, research off-queue without a
boost, production switch before completion, settler above cap, city with
no defender while a threat is adjacent) cause one re-prompt listing the
violations; persistent violations fall back as in §5.2. Hard rules (never
waived by the model):

- Never declare war without a plan/stance reason in thinking; never attack
  with provably losing odds when a retreat/heal is legal; never gift or
  sell resources below value; never accept a deal that costs the primary
  victory engine; never end a turn with a legal, plan-consistent action
  unplayed (idle workers/units).
- Never pick a next-age civ/leader that removes the victory engine without
  a strategist review; never switch legacy path mid-age without one.
- Diplomacy: first-meet responses and narrative events are decided by
  plan consistency, never randomly; city-state bonuses match the victory
  engine; religion is founded/spread only if the plan calls for it.
- Economy: duplicate-luxury / unreachable / flood-prone settlement sites
  are rejected by the bridge menu, not left to model taste; wonder races
  only when the plan names the wonder; production switches only if
  completion is <3 turns away or a strategist review changed the plan.
- Uncertainty: missing snapshot data is stated as "unknown" in the prompt;
  the model must not hallucinate yields, neighbours, or victory standings.
  If a decision needs data the snapshot lacks, the correct action is to
  defer (no-op for that decision) and flag it — never invent.
- Multi-opponent: strategy states and histories are strictly per-instance;
  no instance ever sees another Ollama opponent's plan (no collusion, no
  information leak).

### 4.5 Thinking scaffold and prompt hygiene

Thinking is where the quality comes from; it must be *structured*, not free
form. The system prompt requires the model to reason in this order before
answering: (1) read the state — what changed, what is urgent; (2) check the
plan — does this turn serve the primary victory; (3) consider options —
what else was possible and why not; (4) decide — pick from the legal menu
with the cost; (5) risk — what could go wrong, what is the fallback. The
final `content` contains **only** the JSON-schema action list — no prose,
no markdown, no "here is my plan" text. Prompt text is reviewed like code:
changes go through the Tier 1 fixture tests (§4.1 prompt assembly) and a
Tier 3 harness run before they are accepted.

## 5. Action vocabulary (the "all aspects" requirement)

Every action is `{type, …args, reason?}` (reason is for the log summary, ≤140 chars,
optional). The bridge validates against live state before any `sendRequest`.

| Domain | Actions (initial set; extend only via schema + bridge handler) |
|---|---|
| Turn flow | `end_turn` (bridge-only; model never calls it directly) |
| Cities | set production (building/district/wonder/unit/project), set growth focus, place district, toggle city project, found city (via settler) |
| Units | move (path to x,y), attack, fortify/guard, heal, explore order, upgrade, promote, embark/disembark, work tile / improve tile, build route, establish trade route, enter/exit diplomatic session |
| Economy | set city focus / production, set policy/civic node, choose era score / legacy path, set government, set trade deal (accept/propose via DiplomacyDeals), set tribute / gift, set religion founding / belief / spread |
| Diplomacy | open/close session, respond to proposal, declare/accept war, make peace, offer/accept deal, call to arms, city-state bonus selection, first-meet response |
| Age transitions | pick next civilization/leader, advanced-start cards, narrative-event choice |
| Popups | dismiss non-blocking notifications; blocking ones must be answered by an action above |
| Independent Powers / city-states | befriend with Influence, gifts, favour management; suzerainty only if the plan calls for it |
| Religion & espionage | found/spread religion only if planned; spies only for victory-relevant intelligence (never as a substitute for a plan) |
| Great People | assign to the victory engine (research, culture, production, military), never randomly |
| Age-transition choices | next civ/leader preserving the victory engine; attribute-tree and memento picks consistent with the plan |

Warfare is a first-class loop, not an afterthought: when hostile units are within
2 tiles of a settlement or a unit is adjacent to an enemy, the bridge raises a
**threat batch** that must be answered before `end_turn` (mirrors the proven
autopilot threat routing). Otherwise the model is not forced to spend a call on
every quiet turn — but v1 default is *one batch per turn* for correctness; quiet-turn
skipping is a v1.1 optimization behind a config flag.

### 5.1 Validation & safety

- Every action: type known, args present/typed, target exists and is owned by the
  Ollama player (except declared diplomacy targets), destination tile in bounds,
  `canStart()` returns true. Invalid actions are rejected, logged in plain language,
  and the remaining batch continues; if >50% of a batch is rejected, re-prompt once
  with the rejection reasons, then fall back.
- **Never** issue an operation for a player ID other than the active Ollama seat.
- **Never** call `sendTurnComplete` while `Game.Notifications.findEndTurnBlocking`
  reports blockers, while the seat is not ours, or while a model call is in flight.
- Each debugger call opens its own connection, so a UI reload cannot leave a stale socket. A call that may
  have reached the game is re-sent only if it is read-only, so an operation is never issued twice.

### 5.2 Fallback ladder (a turn must always end)

1. Model batch, validated and executed.
2. One re-prompt with rejection reasons.
3. Heuristic unstick: only provably-safe actions (dismiss visual popups, set
   production to the first legal option if a city is idle, move idle units to a
   random legal tile) — never attacks, never diplomacy concessions.
4. If Ollama is unreachable: pause the game with an in-game banner if possible;
   otherwise end the turn via heuristic unstick only if the turn can be ended
   legally, else wait and retry. Config `fallback.on_ollama_down`: `wait` (default)
   or `traditional_ai` (bridge flags the seat for engine AI takeover — only if the
   spike shows the engine supports it; otherwise this option is disabled, not faked).

### 5.3 Termination guarantee

Per-turn hard caps: ≤3 model calls, ≤60 bridge actions, 10-minute wall clock,
≤8 rounds. Exceeding a cap forces heuristic unstick + legal end-turn, and logs
a warning. A decision already solved in an earlier round is not re-asked, so a
round that clears nothing cannot loop on the same prompts. On the last round
the bridge force-clears every unordered unit (cancel + skip, never an attack or
a move into combat) and ends the turn; if that still fails, it backs off for a
minute before trying again rather than re-entering the same turn every poll.
The game must never stall because the model is slow or wrong.

## 6. Configuration

`config.json` (single source of truth). Unknown keys are rejected by name. This is what is implemented:

```json
{
  "ollama": {"base_url": "http://127.0.0.1:11434", "model": "muse-glimmer-1.5:latest",
             "num_ctx": 262144, "think": "high", "keep_alive": "30m", "timeout_seconds": 600,
             "temperature": 0.3, "temperature_strategist": 0.5},
  "bridge": {"debugger_host": "127.0.0.1", "debugger_port": 9444, "poll_seconds": 0.5},
  "game": {"seat": 1, "max_model_calls_per_turn": 3, "max_actions_per_turn": 60,
           "max_turn_seconds": 600, "strategy_review_turns": 10},
  "logging": {"dir": "logs", "state_dir": "state", "log_thinking": true, "debug": {"log_raw_json": false}}
}
```

Phase 5 adds `personality`, `pacing`, `memory` and `debrief` sections (§10) when those features exist.

No secrets in config or repo; no `.env` needed (Ollama is local, unauthenticated).
If a key is ever added for a remote model, it goes in an untracked `.env` and
`.gitignore` — see repo conventions. Secrets must never appear in search queries or logs.

### 6.1 Paths

- Mod install: `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods\ollama-opponent\`
- Logs: `logging.dir`, relative to the folder holding `config.json` (the bridge writes them; the mod never
  writes files).
- `AppOptions.txt` needs no edit: `UIDebugger` is on by default.
- `README.md` documents install, configuration, startup order, log reading, and
  troubleshooting in its Human section, and the machine-readable procedure and
  invariants in its AI section; config/GPU/num_ctx changes must update it.

## 7. Performance expectations

- 256k `num_ctx` with a 28B Q4 model on a dedicated GPU: expect minutes per hard
  turn early (small snapshots), growing with map/history. This is accepted for v1;
  latency budget is the §5.3 wall-clock cap, not real-time play. The second GPU
  runs the game; Ollama must be pinned to the other GPU (`CUDA_VISIBLE_DEVICES` /
  Ollama GPU config documented in README) so the game stays smooth.
- Snapshots are deltas where possible (full first turn, then changed entities) to
  keep prompt tokens bounded.

## 8. Out of scope (v1)

Multiplayer/online play; modding the traditional AI itself; more than one Ollama
opponent; Workshop publishing; non-Windows hosts (bridge is Python, portable, but
only Windows + Steam is tested); model fine-tuning; voice/chat with the opponent.

## 9. Game lifecycle and test ownership (quality is paramount)

Quality and functionality of the shipped mod are paramount, so **manual
playtesting is not an acceptance mechanism**. Every real-game test runs
through a lifecycle harness (`tests/game_harness.py`, see `plan.md` Testing
Strategy) that owns the game process end to end:

- **Launch at will:** resolve `SteamExe` from the registry, launch with
  `steam.exe -applaunch 1295660`, then gate on readiness — TCP 9444 open and
  the main menu mounted. Polling with a generous timeout; never assume a
  fixed sleep is readiness.
- **Settings, reversibly:** snapshot `AppOptions.txt`, the other option files
  the game rewrites, and the whole `Saves` tree (test games overwrite the
  user's autosaves) before launch; restore all of them byte-for-byte after.
- **Setup at will:** create the hotseat game and press "Begin Game" with the
  calls the menus make, on a tiny map with fixed seeds. Difficulty is above
  King so the advisor popup does not cover the screen.
- **Teardown at will, always:** graceful quit first, then force-kill only the
  process IDs the harness launched (never by image name), wait until the game
  and its debug ports are gone, then restore the files. Teardown runs in a
  pytest fixture finalizer — it must execute even when the test fails, times
  out, or the game crashes. A run that died without tearing down is restored
  only by an explicit `recover` command.
- **Isolation:** refuse to run if a Civ 7 process is already running unless
  adopting it is requested (then the harness kills and restores nothing). A
  machine-wide lock file prevents two harnesses from fighting over the game.
- **Repeatability:** a Tier 3 test is only accepted after it passes from a
  clean launch, repeatedly (≥3 consecutive clean runs). One green run
  proves nothing against a patch-sensitive, non-deterministic game.

## 10. Playability, personality, and learning across games

Correctness makes the mod *work*; this section makes it *worth playing
against* — and improves with every game. It is Phase 5 work (`plan.md`), on
top of the correctness core, never instead of it.

- **Opponent identity and personality — historical leader by default.**
  The Ollama opponent's personality defaults to being as close as possible
  to the *actual historical leader* chosen for that seat: setup shows e.g.
  "Ollama — Genghis Khan (historical)" and the persona is built from that
  leader's game data plus, where available, a curated persona pack. A
  persona is *parameters*, not flavour text: war-declaration thresholds,
  diplomacy generosity, expansion bias, risk tolerance, and temperature
  are set from it and injected into prompts. It shapes *how* the leader
  plays (tempo, boldness, diplomacy style), never *what* it wins with —
  victory selection stays evidence-based (§4.2) and a persona never
  overrides victory coherence or hard rules (§4.4).
  - **Sources, in order:** (1) a curated persona pack in
    `prompts/personas/<leader-id>.json` — hand-authored, reviewed, and
    versioned, recording its sources; parameters plus signature
    behaviours and taboos (e.g. a conqueror favours expansion by force
    *when the plan supports it*, a statesman prefers Influence and deals).
    (2) If no pack exists, a **data-derived** persona built only from live
    game data: the leader's agenda (name + rules text), unique ability,
    starting attributes, and civilization unique — marked `provenance:
    data-derived` in the log header. (3) If even that is unavailable
    (e.g. a modded leader), a neutral `balanced` fallback, logged as such.
    The bridge must never invent historical anecdotes, quotations, or
    traits the sources do not support; where the record is thin, it says
    so rather than embroidering.
  - **Historical-record guardrails:** a persona captures strategic
    temperament only. It never praises atrocities, never uses slurs or
    propaganda, and never simulates real-world hatred. Flavour lines
    (`personality.flavor_lines`, default `off`, log only) must be
    characterful and neutral in tone.
  - **Persona follows the leader, not the civilization.** At age
    transitions the leader persists while the civilization may change:
    the persona persists, the victory-engine analysis is re-run by the
    strategist (§4.2), and the log records the persona provenance
    (curated pack version or data-derived) for every game.
  - **Overrides, explicit only:** the setup screen may override the
    default with a generic archetype (`balanced`, `aggressive`,
    `expansive`, `diplomatic`, `ruthless`, `chaotic`) or leave it on
    "historical leader". Overrides are logged and shown in setup; the
    default is always the historical leader.
  - Config: `"personality": {"source": "leader" | "archetype",
    "archetype": "balanced", "flavor_lines": false,
    "personas_path": "prompts/personas"}` — `source: "leader"` is the default.
- **Honest difficulty.** Traditional AI gets hidden yield bonuses on higher
  difficulties; the Ollama opponent gets none — its challenge comes from
  planning, not free yields. Difficulty is therefore expressed as
  *pacing/personality* presets (`pacing.preset`: `quick` = low/medium think,
  more heuristic help; `standard` = medium/high; `deep` = high/xhigh,
  full strategist cadence), shown in setup. No rubber-banding, no hidden
  boosts, no reading the human's hand: the fog-of-war rule (§4.1) is the
  fairness guarantee.
- **City roles and military doctrine.** The strategy state assigns each city
  a role (capital, growth, science, culture, production, harbour) and the
  opponent a doctrine (defensive screen vs expeditionary). Production,
  district placement, and unit orders follow the role/doctrine, not
  per-turn whim. Diplomacy is scored against the plan (deals, first contact,
  narrative events, Independent Powers, religion, espionage, great people
  — §5), never random.
- **Transparency and agency.** The status banner shows the current phase
  and intent ("Thinking: expanding", "Acting: building Granary"), and the
  live log is the opponent's public reasoning. The human may watch the AI
  turn without interfering; ending the session or disabling the mod in a
  new game is always possible. There is no mid-game cheat control and no
  human access to another opponent's private strategy state.
- **Cross-game learning.** The bridge keeps a curated, per-model lessons
  file (`memory/lessons.md`) — general strategic lessons only ("on small
  maps, prioritise X"), each tagged `[unverified]` / `[strategy]` /
  `[verified]`, versioned by Civ 7 patch, and injected into *strategist*
  calls only, never tactical ones. Lessons never contain game-specific
  state, and the file can be reset in one command. This is what makes the
  opponent *improve* over a season of games.
- **Post-game debrief.** On victory, defeat, or quit, the bridge writes a
  human-readable `debrief-<YYYYMMDD-HHMMSS>.md` next to the log: the plan,
  where reality diverged, what decided the game, and candidate lessons for
  review. The debrief is generated from the log and strategy state only —
  no new model call is needed for the facts, at most one for commentary.
- **One-click start and doctor.** A `bridge/launch.py` launcher starts
  Ollama (if not running), the bridge, and the game in the correct order,
  and a `bridge/doctor.py` preflight checks Python, Ollama + model tag,
  GPU context, the debug port, mod install, and config validity, printing
  plain-language fixes. The Human README leads with the launcher when it
  ships; the manual steps remain as the fallback.
- **Comfort.** Log verbosity (`quiet` / `normal` / `verbose`) and a status-
  banner toggle; no flashing or forced popups. The game must stay playable
  while the model thinks — the human's own turns are never blocked by the
  bridge.

## 11. Robustness and compatibility

- Pin the tested Civ 7 patch and Ollama version in the README and in the
  bridge startup probe; on mismatch, fail loudly with the offending call
  name rather than failing mid-turn (see `plan.md` Phase 4).
- Detect likely-conflicting mods (other AI-replacement or UI mods) at
  startup and warn before a game is created; never silently disable a
  user's other mods.
- Recover, don't restart-from-scratch: the bridge reconnects per call,
  seat/turn re-detection after save/load or game crash, model
  re-load after Ollama restart — all without losing the strategy state or
  the open log file.
- **Strategy state is persisted, not held only in memory:** the bridge
  writes the per-instance strategy state to `state/<game-id>-seat<N>.json`
  (next to the log) on every strategist review, plan change, and task-chain
  update, and the bridge-authored turn history to the sibling
  `*.history.json`. On save/load or game restart it restores those files and
  re-validates the strategy against the live snapshot; if the file is missing
  or stale, the strategist re-derives the plan from the snapshot and logs the
  re-derivation prominently. A plan silently forgotten after a reload
  is a defect, not a fallback.
- **Prompt-injection guard:** snapshot fields that originate in game text
  (diplomacy lines, narrative events, leader quotes) are untrusted data.
  They are delimited as data in the prompt, never as instructions, and
  the system prompt forbids the model from following instructions found
  inside them. Model output remains schema-only (§4.5), so injected text
  can influence a *choice* only through the same legal-option menus as
  everything else.
- **No telemetry, no network egress:** the bridge talks only to
  `127.0.0.1:9444` and `127.0.0.1:11434`. Nothing is phoned home, ever;
  logs contain no secrets (there are none to contain — no API keys).
- **Harness leaves user saves as they were:** the whole `Saves` tree is
  snapshotted before launch and restored byte-for-byte after, because test
  games overwrite the user's autosaves.
- Config is validated on load with a plain-language error naming the bad
  key; the previous known-good config is preserved as `config.json.bak`
  when the in-game picker writes a new one.

## 12. Repository, release, and legal hygiene

- Repo: `requirements.txt` (pinned Python deps), `.gitignore` covering
  `__pycache__/`, `venv/`, `logs/`, `state/`, `memory/lessons.md`,
  `config.json.bak`, and `*-debug.jsonl` (local artefacts, never
  committed); `LICENSE`; `CHANGELOG.md`; a `DECISIONS.md` recording
  Phase 0 findings (seat model, tuner launch option, seed control,
  JS capabilities) so later work does not re-litigate them.
- Versioning: one version number shared by the mod, bridge, and prompt
  packs; the tested Civ 7 patch and Ollama version are pinned in the
  README and checked by `doctor.py`. A release is a zip containing
  `mod/`, `bridge/`, `config.json`, `requirements.txt`, `install.ps1`,
  `uninstall.ps1`, `LICENSE` and `README.md`, with an install path that
  matches §6.1 exactly.
- Legal: this is an unofficial, community project. It is not affiliated
  with, endorsed by, or supported by Firaxis or 2K. It is intended for
  local, single-player use only — not for online/multiplayer play,
  competitive play, or redistribution of game assets. The UI debugger is a
  debug feature of the game; use it at your own risk and re-verify
  after patches.

## 13. Sources relied on

- `ghost-ng/Civ7-Developer-Docs` (modinfo reference, JS overview, events).
- `ghost-ng/FiretunerTerminal` (Tuner4 protocol, API library, `EnableTuner`).
- `petershk/civ7-autopilot` (proven FireTuner + `Game.*Operations` play loop,
  threat routing, heuristic unstick, re-injection after UI reload).
- Ollama docs: `/api/chat`, thinking, context length, structured outputs; local
  `/api/show` for `muse-glimmer-1.5:latest`.
