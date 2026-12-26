# Civ 7 Ollama Opponent

Play Sid Meier's Civilization VII against an opponent run by a language model **on your own computer**
with [Ollama](https://ollama.com). The model founds cities, chooses production and research, moves its
units and writes down why, and it only sees what its own civilization can see.

**Status: playable.** Tested on Civ VII **1.5.1** (the latest version; the bridge targets 1.5.1 only) with Ollama **0.40.25**. Full games have been played from
Antiquity through the Modern age to a victory, including age transitions, war, diplomacy, trade, religion and
save/load. Most of those long games used a scripted player in place of the model, so expect rough edges in
real play. See [What works](#what-works-and-what-does-not).

> Unofficial community project, not affiliated with or endorsed by Firaxis or 2K. For local, single-machine
> play only. It drives the game through a debug interface, which a patch can change at any time.

- **Want to set it up yourself?** Read [For Humans](#for-humans).
- **Want an AI assistant to do it?** Give it this file and say: *"Install and configure the Civ 7 Ollama
  Opponent following the For AIs section of README.md. Verify each step, and stop and tell me if anything
  fails."*

---

## For Humans

### Please read this first: a safety step

Civ VII has a built-in debug connection (port **9444**) that is **switched on by default**, even without
this mod. Anyone who can reach that port on your computer can run code inside your game, and no password is
asked. On a home or public Wi-Fi that may include other devices.

To block other devices while still letting this program work, open **PowerShell as administrator** (right
click the Start button, choose *Terminal (Admin)*) and run:

```powershell
New-NetFirewallRule -DisplayName "Block Civ7 debug ports" -Direction Inbound -Action Block -Protocol TCP -LocalPort 4318,9444
```

### What you need

- Windows, and Civilization VII installed through Steam.
- Ollama installed.
- Python 3.11 or newer. Get it from python.org and tick **Add Python to PATH** while installing.
  A note on this: I hate Python, and I apologize for using it. But for this task it really seemed
  like the best fit — it has the HTTP, JSON, and subprocess tooling this helper needs out of the
  box, so the project could be one small program instead of a toolchain. Sorry.
- About 19 GB of free disk space for the model, and a capable graphics card. A second graphics card for
  Ollama keeps the game smooth.
- Patience. The model takes about one to three minutes per turn on the test machine, more in late games.
  See [If your computer is slow](#if-your-computer-is-slow-or-the-model-does-not-fit).

### 1. Install

Put this project folder somewhere you can keep it, open PowerShell in it, and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

This sets up the helper program, downloads the model if you do not have it, and copies the mod into the
game. It is safe to run again, for example after an update. If you run it from an administrator PowerShell
and add `-BlockDebugPorts`, it also makes the firewall rule from the safety step.

The model is the one named in `config.json`; see [Choosing the model](#choosing-the-model) to use another.
Afterwards, start Civ VII and check that **Ollama Opponent** is enabled under **Additional Content → Add-Ons**.

### 2. Start the helper program

Keep Ollama running. In PowerShell, in the project folder:

```powershell
.\Start-Bridge.ps1
```

It checks that Ollama is reachable and the configured model is installed, then starts the helper.
It should say `Bridge ready`. **Leave this window open while you play.** (The raw equivalent, if you
prefer: `.venv\Scripts\python -m bridge.main --config config.json`.)

### 3. Create the game

The model plays as the second player of a **hotseat** game. (Civ VII only lets a second player be driven
from outside in hotseat.)

1. In Civ VII choose **Multiplayer → Hotseat**, pick your settings, then **Host Lobby**.
2. In the lobby, find the **Ollama opponent** box in the bottom right corner.
3. Set the row named for your model (for example **qwen4:35b-a3b**) to **Ollama**.
   Choose a model and thinking level if you like.
4. Press **Ready**.

You are Player 1. Do not add other human players.

If the box says the helper program is not running, you cannot choose Ollama: go back to step 2. These choices
are fixed for the game once it starts.

### 4. Play

- On your turn, press **Start Turn** and play as usual.
- On the model's turn a dark screen says **\<model\> (\<leader\> - \<civilization\>) is thinking** (or
  **is acting** while it applies the choices). This hides its map from you. Wait; your **Start Turn**
  screen appears when it is done. The pause menu is not available on that screen (use **Alt+F4** if you
  must quit).
- Do not close the helper window. If Ollama stops, the screen tells you and waits for you to start it again.
  It never ends the model's turn without the model.

### Reading the model's reasoning

Each game gets its own file in the `logs` folder inside the project folder, named like
`ollama-1-20261222-231716.log`. To watch the newest one live, in its own window:

```powershell
.\Start-LogWatch.ps1
```

It picks the most recently modified log for seat 1 (pass `-Seat -1` for any seat) and tails it,
colourising the display for readability — turn dividers and the header stand out, thinking is
dimmed, warnings are red, and actions and stats have their own colours. The log file itself
stays plain text; pass `-NoColor` to print it verbatim. The raw equivalent:

```powershell
Get-Content -Wait -Tail 50 (Get-ChildItem logs\ollama-*.log | Sort-Object LastWriteTime | Select-Object -Last 1)
```

The model's thinking streams into the log as it is generated, so `Get-Content -Wait` shows the
reasoning live instead of only after the call returns. Each turn also ends with stats — elapsed
time, tokens generated, generation speed, prefill time, the context state, and the running
session token total — so slow turns can be diagnosed from the log alone:

```
  Turn stats:
    elapsed: 96.4s
    generated: 8420 tokens (87.3 tok/s)
    prefill 14512 tokens in 12.3s (1179.8 tok/s)
    context: 22932/131072 tokens used
    session total: 14512 prompt tokens in, 8420 tokens generated
```

You see the model's thinking, then in plain words what was actually done:

```
Turn 2 - Antiquity - Opening  (23:18:28)
  Thinking:
    ...
  Says: Research Animal Husbandry for the Slinger, train a Warrior, and move the Scout northwest...
  Diverging from plan: Agriculture was not offered, so I took the next queued technology.
  Did: research Animal Husbandry
  Did: Train Warrior in Pārsa
  Did: move SCOUT at (43,26) toward (41,25)
  Did: ended the turn
```

The log never contains the raw data sent to or from the game. Where the model drafted its answer while
thinking, the log says `(drafted its answer here)`.

### Choosing the model

Use the box in the lobby, or edit `config.json` with Notepad and change the `"model"` line. The name must
match `ollama list` exactly. If it is not installed, the helper stops and lists what is; it never switches to
another model by itself.

> **Warning: `xhigh` reasoning can hang some models.** Some models (notably `qwen4:35b-a3b`) fall
> into a reasoning death loop at `xhigh`: they think for tens of thousands of tokens and never
> answer. With `"timeout_seconds": 0` there is no cutoff, so the turn hangs until you intervene.
> Prefer `"high"` or lower for such models; only use `xhigh` on a model you have confirmed
> finishes turns. The bridge warns at startup when `xhigh` is set, and the `THINK_BRIEFLY`
> instruction in the prompt is a guard, not a fix, for models that loop.

### If your computer is slow or the model does not fit

Edit `config.json` with Notepad, save, then start a new game:

- `"num_ctx": 32768` uses much less video memory. Turns in tested late games needed well under this.
- `"think": "low"` (or `false`) makes turns faster, at some cost in play quality.
- `"model"` can be any model you have in `ollama list`, including a smaller one. Run
  `ollama pull <name>` first.

### What works and what does not

| The model can | Limits |
|---|---|
| Found, build, buy, upgrade towns, grow cities and assign resources | It chooses from the game's legal options; it cannot plan long unit paths itself |
| Research, civics, government, policies, attributes, celebrations, narrative events | Great works and some one-off unit abilities are not offered |
| Move, explore, fight, capture or raze, use commanders | Unit tactics are simple |
| Declare war, offer and accept peace, spend influence, answer other leaders, trade routes | It cannot build its own custom deals |
| Pantheon, religion, beliefs, missionaries | |
| Choose its next civilization and dedications between ages, and finish the game | |
| Keep a long-term plan across turns, ages and reloads, with a rolling list of next tasks handed from turn to turn | One Ollama opponent per game, no personalities yet |
| Play from a detailed strategy guide written for Civ VII 1.5.1 — leader personalities, Triumphs, dominance victories, age playbooks and sub-strategy combinations ([docs/civ7-ai-strategy-guide.md](docs/civ7-ai-strategy-guide.md)) | The guide is advice only; live game data always wins over it |

The helper window and the log say who won, and if the model's civilization is defeated. After loading a saved
game, start the helper and keep playing.

### Troubleshooting

| What you see | What to do |
|---|---|
| `model '...' is not installed in Ollama` | Run `install.ps1` again, or pick a listed model. |
| `Waiting for Civilization VII` | Start the game. If it is running, check `AppOptions.txt` does not contain `UIDebugger 0`. |
| No **Ollama opponent** box in the lobby | Run `install.ps1` again, restart Civ VII, and make sure it is a hotseat lobby. |
| "not a hotseat game with the model as a human seat" | Create the game as in step 3. |
| The game stutters while the model thinks | Ollama is using the same graphics card as the game. |
| It stopped working after a game update | The debug interface may have changed. Check for a newer version of this project. |

### Uninstalling

Close the game and the helper, then in the project folder run:

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

It removes the mod and the helper's Python environment. It keeps your logs, saved plans, settings and the
model; add `-RemoveData` to delete the logs and plans too. The firewall rule also stays, because it protects
the game even without this mod (`-RemoveFirewallRule` in an administrator PowerShell removes it). Delete the
project folder to finish. Saved games do not depend on the mod.

---

## For AIs

Machine-oriented. Verify each step; on failure stop and report. Do not substitute models, do not edit game
settings files, and do not change the firewall without the user's explicit agreement (but do tell them about
the open port).

### Preconditions

| Item | Check | Expected |
|---|---|---|
| OS | `[Environment]::OSVersion.Version` | Windows 10/11 |
| Python | `python --version` | 3.11 or newer |
| Ollama | `ollama --version`; `Invoke-RestMethod http://127.0.0.1:11434/api/tags` | responds |
| Civ VII | `Get-ItemProperty HKCU:\Software\Valve\Steam\Apps\1295660` | `Installed = 1` |
| Debugger enabled | `Select-String -Path "$env:LOCALAPPDATA\Firaxis Games\Sid Meier's Civilization VII\AppOptions.txt" -Pattern '^\s*UIDebugger\s+0'` | no match |

### Canonical paths

| What | Path |
|---|---|
| Project root | folder containing `config.json`, `bridge\`, `mod\` |
| Mod source / install | `mod\ollama-opponent` → `%LOCALAPPDATA%\Firaxis Games\Sid Meier's Civilization VII\Mods\ollama-opponent` |
| Config (authoritative) | `<root>\config.json`; previous version `config.json.bak` after an in-game change |
| Game logs | `<root>\logs\ollama-<playerId>-<YYYYMMDD-HHMMSS>.log` |
| Saved strategy | `<root>\state\<game-id>-seat<playerId>.json` |

### Procedure

1. `powershell -ExecutionPolicy Bypass -File .\install.ps1` — expect exit 0. It is non-interactive and
   idempotent, and fails with a one-line reason (missing Python, Ollama not running, a foreign folder at the
   mod path). Switches: `-WhatIf` (preview), `-Python <python.exe>`, `-SkipModel`, `-BlockDebugPorts`
   (elevated shell and user consent only). Do not use MSYS2/MinGW Python; the script rejects it.
2. Verify `...\Mods\ollama-opponent\ollama-opponent.modinfo` exists and `ollama list` shows the model in
   `config.json`. `ollama show <model>` should list capability `thinking`.
3. Tell the user about port 9444 (see For Humans) and offer the firewall rule.
4. `.venv\Scripts\python -m bridge.main --config config.json` — expect `Bridge ready (<model>).`
   Exit code 2 means a config or Ollama error; the message names the key or lists installed models.
5. User creates the hotseat lobby. The panel must read "Helper program connected", then the user sets
   the Player 2 row to Ollama, picks the model and thinking level, and presses Ready.
6. After the first model turn verify: the log has `New plan:`, `Thinking:` and `Did: ended the turn`;
   `ollama ps` shows the model on GPU with CONTEXT `131072`.

### Configuration contract

Unknown or missing keys are errors that name the key.

| Key | Default | Rule |
|---|---|---|
| `ollama.base_url` | `http://127.0.0.1:11434` | must be local |
| `ollama.model` | `muse-glimmer-1.5:latest` | exact installed tag; in-game picker writes it |
| `ollama.num_ctx` | `131072` | do not lower unless the user asks |
| `ollama.think` | `"xhigh"` | `true`, `false`, `low`, `medium`, `high`, `xhigh`; unsupported → model default + warning. `xhigh` can make some models (notably `qwen4:35b-a3b`) reason forever without answering — prefer `high` unless confirmed; see [Choosing the model](#choosing-the-model) |
| `ollama.keep_alive`, `timeout_seconds` | `30m`, `0` | `0` = unlimited: a model call is never cut off mid-generation; `game.max_turn_seconds` still gates starting a new call |
| `ollama.temperature`, `temperature_strategist` | `0.3`, `0.5` | |
| `bridge.debugger_host`, `debugger_port`, `poll_seconds` | `127.0.0.1`, `9444`, `0.5` | host must be local |
| `game.seat` | `1` (shown in the lobby as "Player 2") | player ID the bridge drives |
| `game.max_model_calls_per_turn`, `max_actions_per_turn`, `max_turn_seconds` | `3`, `60`, `600` | per-turn caps |
| `game.strategy_review_turns` | `10` | |
| `logging.dir`, `state_dir` | `logs`, `state` | relative to the config file |
| `logging.log_thinking` | `true` | |
| `logging.debug.log_raw_json` | `false` | leave off unless asked; writes `*-debug.jsonl` and says so in the log header |

Model settings are read when a game starts and stay fixed for that game.

### Runtime invariants

- The bridge drives only the configured seat, only in a hotseat game where that seat is human and active.
- The model picks option keys from menus verified with `canStart()`; it never writes code, ids or coordinates.
  Every action is re-checked in Python and in the game before `sendRequest()`.
- Snapshots contain only what that player has revealed or can see.
- No end-turn while blockers exist. Invalid or incoherent answers are re-asked once, then safe defaults are
  used (never attacks or war). If Ollama is down the bridge waits.
- Network use: `127.0.0.1:9444` and `127.0.0.1:11434` only. No telemetry, no keys.

### Acceptance checks

- [ ] `Bridge ready` with the intended model
- [ ] Lobby panel lists installed models and selecting Ollama makes the model's seat human
- [ ] First model turn ends; log readable; no raw JSON answers in it
- [ ] `ollama ps`: CONTEXT 131072, GPU
- [ ] The human never sees the model's map during the model's turn

### Tests (developers)

Install the development tools first: `.venv\Scripts\python -m pip install -r requirements-dev.txt`.
Then `.venv\Scripts\python -m pytest` needs no game, Ollama or GPU (the in-game script test uses Node.js and
is skipped without it). Type-check with `.venv\Scripts\python -m mypy bridge`. Real-game tests start and
stop Civ VII themselves; Civ VII must not be running:

```powershell
$env:CIV7_INTEGRATION = '1'
.venv\Scripts\python -m pytest tests/integration -m integration       # mod lobby + 10 seat turns, stub model
$env:CIV7_REAL_OLLAMA = '1'
.venv\Scripts\python -m pytest tests/integration/test_real_ollama.py  # 3 turns with the real model
```

The harness snapshots the game's option files, `Saves` tree and mod folder and restores them byte for byte.
If a run was killed, run `.venv\Scripts\python -m tests.game_harness recover` before anything else. Never
kill Civ VII processes by hand to "help" a test. A checkpoint needs three consecutive clean runs.

### Rollback

Quit game and bridge; run `powershell -ExecutionPolicy Bypass -File .\uninstall.ps1` (`-WhatIf` previews;
`-RemoveData` also deletes logs and plans, only when the user asks). To undo an in-game settings change,
restore `config.json` from `config.json.bak`.

---

## Credits and references

Design: [`spec.md`](spec.md), [`DECISIONS.md`](DECISIONS.md), evidence in [`spikes.md`](spikes.md).

- [petershk/civ7-autopilot](https://github.com/petershk/civ7-autopilot) (MIT, © 2026 Hermann Peterscheck):
  the game operation argument shapes and play-loop patterns that `bridge/agent.js` follows.
- [ghost-ng/FiretunerTerminal](https://github.com/ghost-ng/FiretunerTerminal): documented the debug ports
  and their behaviour in hotseat.
- [ghost-ng/Civ7-Developer-Docs](https://github.com/ghost-ng/Civ7-Developer-Docs): modinfo reference.
