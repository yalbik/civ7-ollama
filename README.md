# Civ 7 Ollama Opponent

Play Civilization VII against an opponent that is played by a large language
model running **on your own computer** with Ollama — not by the game's built-in
AI. The model handles its cities, economy, research, units, warfare, diplomacy,
and age transitions, and it only ever sees what its own civilization would
legitimately know (fog of war respected).

> **Status note:** this project is currently at the design stage. The
> instructions below describe the released layout defined by `spec.md`,
> `plan.md`, and `prompt.md`. Do not follow them against this repository
> until the mod and bridge have been built.
>
> **Unofficial project.** This is a community mod, not affiliated with,
> endorsed by, or supported by Firaxis or 2K. It is for local,
> single-player use only — not online or competitive play. It uses the
> game's debug port; use it at your own risk and re-verify after patches.

**Two ways to use this page:**

- **Not technical?** Hand this file to an AI assistant (e.g. in a coding-agent
  session) and say: *"Install and configure the Civ 7 Ollama Opponent mod
  following the AI section of README.md. Verify each step and stop and tell me
  if anything fails."* The AI section is written so an AI can do the whole
  setup without you needing to understand it.
- **Want to do it yourself?** Follow the **Human section** below. It is the
  complete walkthrough; you only need basic computer skills and patience.

---

## For Humans — Install, Configure, and Play

### What you need first

- **Windows** with **Sid Meier's Civilization VII** installed through Steam.
- **Ollama** installed (free, from ollama.com). This is the program that runs
  the AI model on your PC.
- **Python 3.11 or newer** installed. (If you are not sure, the AI section of
  this file has an exact check; for humans: download it from
  python.org/downloads and tick **"Add Python to PATH"** during setup.)
- **A lot of patience.** The AI thinks for real. Expect **minutes per turn**
  for the AI opponent, not seconds. This is normal — the model is reasoning
  over a very large map. There is a hard cap so a turn never hangs forever.
- **Recommended, not required:** a second graphics card (GPU) for Ollama,
  so the game itself stays smooth. With only one GPU it still works, just
  more slowly.

You do **not** need an internet connection or an account once everything is
installed, and nothing is sent to any server. The model runs entirely on your
own machine.

### Step 1 — Get the mod files

Download the release and unzip it. You should end up with a folder containing:

```
ollama-opponent/
  mod/          <- the game mod
  bridge/       <- the helper program that talks to Ollama
  config.json   <- settings (leave alone unless you want to change the model)
  README.md
```

### Step 2 — Put the mod into Civ 7

1. Press the **Windows key + R**, type `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods`
   and press Enter. (If the `Mods` folder does not exist, create it.)
2. Copy the **`mod`** folder into that `Mods` folder.
3. Start Civ 7, go to **Additional Content**, and make sure
   **"Ollama Opponent"** is switched **on**.

### Step 3 — Turn on the debug connection (one-time)

The helper program talks to the game through a built-in debug port that is
off by default. This is local-only and harmless, but the game will not accept
the connection until you turn it on:

1. Open File Explorer and go to:
   `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\`
2. Find **`AppOptions.txt`** and open it with Notepad.
3. Find the line `EnableTuner 0` and change the `0` to `1`:
   ```
   EnableTuner 1
   ```
4. Save and close. (Make a copy of the file first if you like; the helper
   program will *warn* you if this setting is wrong — it will never edit
   this file for you.)

### Step 4 — Install the AI model

Open a terminal (PowerShell or Command Prompt) and run:

```
ollama pull muse-glimmer-1.5:latest
```

This downloads about 19 GB. Let it finish completely. This is a one-time
download; afterwards the model lives on your PC.

*Optional, recommended with two graphics cards:* so the game and the AI do
not fight over one GPU, Ollama should use the **second** card. The exact
command depends on your setup, so this is the one step worth asking an AI
assistant to help with — or leave it alone and accept a slower game.

### Step 5 — (Optional) Change the model or settings

By default the mod uses `muse-glimmer-1.5:latest` with a 256k-token context
and thinking turned on. You can change this two ways:

- **Easiest:** in the game's setup screen, after choosing an Ollama opponent,
  use the model picker there. It lists the models Ollama actually has
  installed, and lets you pick the personality (the historical leader by
  default) and pacing (Quick / Standard / Deep). If the helper program is
  not running, these pickers are read-only and tell you where the settings
  file is. Once a game has started, the model and personality are locked
  for that game — changes apply to your next game.
- **By hand:** open `config.json` in the mod folder with Notepad and change
  only the `"model"` line (for example, `"model": "qwen4:35b-a3b"`).
  If you type a model name Ollama does not have, the helper program will
  stop and tell you exactly which models *are* available — it will never
  quietly substitute a different model for you.

Do not change the other settings unless you know what they do; they are
explained for technically minded readers in the AI section.

### Step 6 — Start everything, in this order

Order matters. Start them in this exact sequence:

1. **Start Ollama.** It runs in the background once installed; if it is not
   running, launch the Ollama app once.
2. **Start the helper program.** Open PowerShell, go into the unzipped
   `ollama-opponent` folder, and run:
   ```
   python bridge/main.py --config config.json
   ```
   Leave this window open for the whole game. It will print messages as the
   AI thinks and acts. (If you see an error here, read it — it usually says
   exactly what is wrong, e.g. "model not found" or "FireTuner not enabled".)
3. **Start Civ 7** and create a new game.

### Step 7 — Set up your game

On the setup screen:

- You are **Player 1** (the human).
- For **Player 2**, choose **"Ollama opponent"** instead of the traditional
  AI. (Only one Ollama opponent is supported right now — that is deliberate,
  for speed.) Then pick its model, personality (the historical leader by
  default — or a generic style), and pacing (Quick / Standard / Deep).
- Everyone else can stay as traditional AI.

If the Ollama option complains that something is not ready (helper program
not running, Ollama not reachable, debug port off), go back and re-check
Steps 3, 4, and 6. The game will not start an Ollama opponent that cannot
connect — it will offer to use a traditional AI instead, rather than stall.

### Step 8 — Play

Your turn is exactly as usual. When the AI opponent's turn begins, a small
banner will tell you it is thinking. **Do not click "Next Turn" for it, and
do not touch its cities or units** — the helper program drives that seat.

Expect the AI to take a while, especially early on. It will found cities,
build things, research, move units, and sometimes fight. It is a real
language model, not a tuned game AI: it can make mistakes, and that is part
of the point. If it ever gets stuck, the helper program has fallbacks that
keep the turn moving, and after a maximum of 10 minutes it will end the turn
safely rather than hang the game.

### Reading the AI's reasoning (the log)

Every game gets its own log file in the mod's `logs` folder, named like:

```
ollama-1-20260101-203045.log
```

It is plain English, designed to be watched live. In PowerShell:

```
Get-Content -Wait -Tail 50 "%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods\ollama-opponent\logs\ollama-1-20260101-203045.log"
```

You will see the AI's own reasoning (its "thinking"), followed by what the
helper program actually did in the game — for example:

```
Turn 14 — Antiquity
  Thinking: The capital is flush with gold and the settler is idle...
  Did: built Granary in capital, moved Scout (12,18) -> (13,18)
```

It deliberately does **not** contain the raw JSON or prompts — just the
reasoning and the actions, so you can actually follow it.

### Make it yours (Phase 5 features)

Once the basics work, these make it a real opponent instead of a demo:

- **Personality — the leader is the personality (by default).** The AI
  opponent plays as the historical leader you pick: a conqueror expands
  boldly, a statesman works deals and Influence, a scholar races for
  science — in how it plays, not just in flavour. You can override it in
  the setup screen with a generic style (Balanced, Aggressive, Expansive,
  Diplomatic, Ruthless, Chaotic) if you prefer, but the default is always
  the leader's own temperament, and it still plays toward a coherent
  victory plan. The log header tells you whether the personality came
  from a curated leader profile or was derived from the game's own leader
  data.
- **Pacing:** *Quick* (snappier turns), *Standard*, or *Deep* (slowest,
  most thorough thinking). Deep is the default for the best play.
- **Post-game debrief:** after a game, a `debrief-*.md` file lands next to
  the log explaining the AI's plan, where it went wrong, and what beat it.
- **One-click start:** if your release includes the launcher, run
  `python bridge/launch.py` instead of Steps 6–7 by hand — it starts
  Ollama, the helper, and the game in the right order. `python bridge/doctor.py`
  checks your whole setup and tells you in plain language what is wrong.
- **It learns:** over several games the AI keeps general lessons about what
  works and feeds them into its planning. Delete `memory/lessons.md` any
  time to start it fresh.

### Troubleshooting (plain language)

| What you see | What to do |
|---|---|
| "Model not found" | Run `ollama pull muse-glimmer-1.5:latest` and wait for it to finish. Check the name matches exactly. |
| "FireTuner not enabled" / no connection to game | Check Step 3: `EnableTuner 1` in `AppOptions.txt`, then fully restart Civ 7. |
| The AI's turn never starts | Make sure the helper window (Step 6) is still open and not showing an error. |
| The game is very slow / stuttery | The AI model is using the same graphics card as the game. Using a second card for Ollama fixes this; see Step 4's optional note. |
| The helper program says Ollama is unreachable | Start the Ollama app, then restart the helper program. |
| The mod does not appear in Additional Content | Check Step 2: the `mod` folder must sit directly inside the `Mods` folder, and the game must have been restarted since copying. |
| A patch broke something | The game updates can change the debug interface. Check the project's latest release notes for a version that matches your current Civ 7 patch. |

### Uninstalling

Close Civ 7 and the helper program, delete the `mod` folder from the `Mods`
folder, and (optionally) remove the `ollama-opponent` download folder.
Changing `EnableTuner 1` back to `0` is optional — it only opens a local
debug port while the game runs.

### Good to know

- **Single-player only.** This does not work in multiplayer or online games.
- **Local only.** No data leaves your machine.
- **It does not cheat.** The AI only sees what its own civilization would
  see. If it seems to know things it shouldn't, that is a bug — please report it.
- **No telemetry, no phone-home.** The helper talks only to Ollama and the
game on your own machine (`127.0.0.1`). Nothing leaves your PC.
- **Saves:** starting a game with an Ollama opponent requires the mod to be
  enabled when the game is created. Loading such a save later needs the mod
  and the helper program running again. The helper remembers the AI's plan
  across saves, so a loaded game continues its strategy instead of starting
  over.

---

## For AIs — Installation and Operation Specification

Dense, machine-oriented. An AI agent executing this section should verify
each precondition, stop and report on failure (never guess, never edit
`AppOptions.txt` silently, never substitute a model), and use the Human
section only to explain results to the user.

### Preconditions

- OS: Windows 11 (only tested platform; bridge is Python, portable in
  principle). Steam build of Civ 7, current patch pinned in `README`/release
  notes. Python ≥ 3.11 on PATH. Ollama installed, daemon running.
- GPU: two GPUs recommended — game on one, Ollama pinned to the other
  (`CUDA_VISIBLE_DEVICES` or Ollama GPU config; verify with `ollama ps`).
  Single-GPU acceptable, degraded performance.
- No secrets, no network access required beyond `127.0.0.1`. No `.env` needed.

### Paths (canonical)

| Artifact | Location |
|---|---|
| Mod install | `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods\ollama-opponent\` |
| AppOptions.txt | `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\AppOptions.txt` |
| Mod folder (source) | `<release>\mod\` → copy to Mods dir as `ollama-opponent\` |
| Bridge | `<release>\bridge\main.py` |
| Config (authoritative) | `<release>\config.json` (mirrored into mod install; in-game picker writes through bridge only) |
| Logs | `<mod install>\logs\ollama-<playerId>-<YYYYMMDD-HHMMSS>.log` (per instance per game; new file on turn-0/new GameContext) |

### Procedure (verify after each step)

1. **Ollama:** `ollama list` — require exact tag `muse-glimmer-1.5:latest`
   (default; spec §3.2/§6). If absent: `ollama pull muse-glimmer-1.5:latest`
   (~19 GB, Q4_K_S, 27.9B). Verify with `ollama show muse-glimmer-1.5:latest`:
   capabilities include `thinking`; `thinking.values` includes `high`.
   `curl http://127.0.0.1:11434/api/tags` must respond. Do **not** silently
   substitute another model; report available tags if the default is missing.
2. **Python:** `python --version` ≥ 3.11. Install bridge deps if a
   `requirements.txt` exists: `pip install -r requirements.txt`. No other
   system installs.
3. **Enable FireTuner:** in `AppOptions.txt`, set `EnableTuner 1` (was `0`).
   Back up the file first. Report the edit to the user; do not edit silently.
   Bridge startup must warn (not fix) if it is still `0`.
4. **Install mod:** copy `<release>\mod\` → Mods dir. Restart Civ 7. Confirm
   "Ollama Opponent" appears and is enabled under Additional Content.
5. **Bridge:** from `<release>`: `python bridge/main.py --config config.json`.
   Startup checks (bridge must fail loudly, listing installed models, on
   failure): Ollama reachable, model tag present, `/api/show` think-level
   validation, FireTuner port 4318 reachable once game is running.
6. **Game:** new game only (mod is `AffectsSavedGames 1`). Human = player 0,
   player 1 = **Ollama opponent** (driven hotseat seat; max 1 in v1 — refuse
   `max_ollama_opponents > 1` unless a 2-opponent playtest has passed).
   Remaining majors = traditional AI. Single-player only; refuse multiplayer.
7. **Verify first turn:** FireTuner state `App UI`; on player-1 activation,
   bridge emits `ollama-1-<datetime>.log`, logs `message.thinking` verbatim
   plus bridge-authored action summaries only — **never** raw prompts, state
   JSON, or model responses. Confirm via `ollama ps`: model on GPU, CONTEXT
   262144. Assert `sendTurnComplete` only when `Game.Notifications.findEndTurnBlocking`
   is empty and seat is still player 1.

### Configuration contract (`config.json`)

```json
{
  "ollama": {"base_url": "http://127.0.0.1:11434", "model": "muse-glimmer-1.5:latest",
             "num_ctx": 262144, "think": "high", "stream": false,
             "keep_alive": "30m", "timeout_seconds": 600, "max_model_calls_per_turn": 3},
  "bridge": {"firetuner_host": "127.0.0.1", "firetuner_port": 4318,
             "state": "App UI", "poll_seconds": 0.5},
  "game": {"max_ollama_opponents": 1, "fallback": {"on_ollama_down": "wait",
             "on_invalid_batch": "reprompt_once_then_heuristic"}},
  "logging": {"dir": "logs", "log_thinking": true, "debug": {"log_raw_json": false}}
}
```

Do not change `num_ctx` below 262144 without user request; do not enable
`debug.log_raw_json` unless explicitly asked (it writes a sibling
`*-debug.jsonl` and must be announced in the log header). `think` must be
validated against `/api/show` per model; unsupported values → model default +
warning. In-game model picker writes config **through the bridge**; mod JS
never fetches Ollama.

### Prompting contract (how the AI is kept sharp)

The bridge — not the model — owns strategy. AIs verifying a build should
check these behaviours, not just that the model answers:

- **Victory plan first:** turn 1 and every age transition get a dedicated
  strategist call that commits to a primary + fallback victory *before* any
  tactical action, scored against the civ's real yield engines. A Science
  civ picking Cultural without a proven tourism engine must be rejected.
- **Plan injected, not re-derived:** tactical prompts carry the persistent
  per-instance strategy state read-only; the plan changes only in strategist
  reviews (every 10 turns, age transitions, or on trigger), with the change
  logged in plain language. Legacy paths must serve the primary victory
  unless explicitly justified.
- **Menus, not invention:** pending decisions arrive as bridge-verified
  legal-option menus with costs/durations; the model picks, never invents
  IDs or coordinates. Victory/legacy requirements are queried live from
  the game at prompt time — never hardcoded thresholds.
- **Phase blocks + thinking scaffold:** bridge-classified phase (Opening →
  Expansion → Development → Confrontation → Age transition → Victory push →
  Endgame defence) with ordered objectives and forbidden moves; thinking is
  required to follow state → plan check → options → decision → risk, and
  final output is JSON only. Temperatures: tactical 0.3, strategist 0.5.
- **Coherence validation:** legal (`canStart`) *and* coherent (plan, queue,
  settler cap, defence) — violations cause one re-prompt listing the
  problems. Prompt version/hash appears in each log header.

### Phase 5 surface (personality, learning, debrief)

- `personality.source`: `"leader"` (default) | `"archetype"`;
  `personality.archetype`: `balanced|aggressive|expansive|diplomatic|ruthless|chaotic`
  (override only); `personality.flavor_lines`: bool, default `false` (log only).
  Leader default = curated pack `prompts/personas/<leader-id>.json` →
  data-derived from agenda/ability/attributes (`provenance: data-derived`
  in log header) → neutral `balanced`. Never invent history; temperament
  only — no praise of atrocities, no slurs/propaganda.
- `pacing.preset`: `quick|standard|deep` — maps to think level, temperature,
  strategist cadence. No hidden yield bonuses, no rubber-banding; difficulty
  is planning depth only. Archetype/pacing are prompt parameters, never
  coherence overrides.
- `memory.enabled`, `memory.lessons_path`: `memory/lessons.md`, tagged
  `[unverified]/[strategy]/[verified]`, patch-versioned, strategist-only.
- `debrief.enabled`: writes `debrief-<YYYYMMDD-HHMMSS>.md` from log +
  strategy state on victory/defeat/quit.
- `bridge/launch.py` / `bridge/doctor.py`: ordered startup and plain-language
  preflight. Version-pin Civ 7 patch + Ollama; warn on conflicting mods;
  recover from FireTuner drops / crashes without losing strategy state or
  the open log; config validation with `config.json.bak`.

### Runtime invariants (monitor, do not violate)

- Model output = declared JSON action objects only; validate against live
  state + `canStart()` before any `sendRequest()`; never emit raw JS from the
  model; never act for a player ID other than the active Ollama seat.
- Fog of war: snapshot contains only information the Ollama player knows.
- Fallback ladder: model batch → one re-prompt with rejection reasons →
  heuristic unstick (no attacks, no diplomacy concessions) → wait (default)
  if Ollama down. Per-turn caps: ≤3 model calls, ≤60 actions, 10 min wall clock.
- Start order is strict: Ollama → bridge → game. Keep the bridge process
  alive for the whole session; on game/UI reload, bridge must re-inject and
  re-detect seat/turn.

### Game lifecycle (tests only — for AIs running the test suite)

The test harness (`tests/game_harness.py`) is the only component allowed to
start or kill Civ 7, and it does so at will: Steam-registry `SteamExe` →
`steam.exe -applaunch 1295660` → readiness gate (port 4318 + `LSQ:` + probe
eval in `App UI`, never a fixed sleep) → FireTuner-driven setup → unconditional
teardown in a pytest fixture finalizer (`taskkill /F /IM Civ7_*`, wait for
process exit **and** port close, restore `AppOptions.txt`, remove test saves).
Rules for AIs running tests:

- Run Tier 3 only as `CIV7_INTEGRATION=1 python -m pytest tests/integration -m integration`.
- Ensure **no Civ 7 process is running first** — the harness refuses otherwise
  (it only kills processes it launched). Never hand-kill `Civ7_*` to "help".
- Accept a Tier 3 test only after ≥3 consecutive clean runs from a fresh
  launch; verify teardown (no process, port 4318 closed, `AppOptions.txt`
  byte-identical) after each run, including after forced failures.
- Never edit `AppOptions.txt` outside the harness's backup-and-restore path;
  prefer the `-EnableTuner 1` Steam launch option if the current build
  confirms it works. Quality/functionality is paramount: a manual playtest
  is never acceptance evidence.

### Acceptance checks (report pass/fail per item)

- [ ] `ollama ps` shows `muse-glimmer-1.5:latest`, GPU, CONTEXT 262144
- [ ] Bridge startup clean; `EnableTuner 1` confirmed
- [ ] Setup screen offers Traditional AI / Ollama per slot; max 1 enforced
- [ ] Player 1 completes ≥3 turns with real Ollama; log readable via
      `Get-Content -Wait -Tail 50 <log>`; thinking present, no raw JSON
- [ ] No end-turn while blockers exist; no stall across 10 stub-model turns
      (`CIV7_INTEGRATION=1` Tier 3 suite, per `plan.md` Testing Strategy)

### Rollback / failure handling

Any failed precondition → stop, report exact error + remediation (Human
section troubleshooting table), do not proceed to game creation. Patch
breakage → quarantine failing Tier 3 tests with a `spikes.md` note; do not
weaken assertions. Uninstall: quit game + bridge, delete the mod folder from
Mods; `EnableTuner 0` optional.

### Developer references

`spec.md` (design, action vocabulary, decision pipeline), `plan.md` (phases,
Testing Strategy tiers), `prompt.md` (build prompt). Precedents:
`ghost-ng/FiretunerTerminal` (Tuner4 protocol), `petershk/civ7-autopilot`
(play loop, threat routing), `ghost-ng/Civ7-Developer-Docs` (modinfo/JS API).
