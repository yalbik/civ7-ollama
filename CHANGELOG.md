# Changelog

## Unreleased (version 1)

- Log polish and loss detection: streamed thinking no longer splits words across flush boundaries
  (the partial line is held back), curly dashes and quotes are normalized to plain ASCII so the log
  never shows `â€` junk, and the model now writes a proper 1-4 sentence turn summary scaled by how
  much it decided. The agent tracks what happened while the seat was not playing (notification queue
  plus a unit/city roster diff) and the prompt gains a "Happened since last turn" section, so a
  destroyed settler or a captured settlement is reported explicitly instead of guessed from a
  missing unit. End-of-turn stats now include the session prompt/generated token totals. The
  Ollama seat is named by its model name in the console and the README.
- Log display: thinking is no longer wrapped at a fixed width; each paragraph stays on one line
  and the terminal wraps it. `Start-LogWatch.ps1` colourises the tail for display only (turn
  dividers bold gray, thinking dimmed, warnings red, actions green, stats cyan); the log file
  itself stays plain text, and `-NoColor` prints it verbatim. The Game Setup lobby panel again
  labels the seat "Player N" (the model is still picked in the Model row below it).
- Playtest fixes: the cover now names the model and the leader/civilization it plays; each turn ends
  with a stats line (elapsed time, tokens generated, generation speed and prefill time); model
  thinking streams into the log as it is generated; `unstick` resolves narrative-story-direction
  and new-population blockers instead of re-dismissing them, and neither the agent nor the engine
  retries the same blocker more than twice per turn. Combat: a dedicated combat guide rides in the
  prompt whenever wars or hostiles are in sight, attack options show defender terrain and hp, a
  favorable attack is now the default for military units, and coherence rejects freezing while a
  favorable attack is offered. `xhigh` reasoning warns at startup and in the README: some models
  (notably qwen4:35b-a3b) reason forever without answering at `xhigh`.
- No more model-call cutoffs: `ollama.timeout_seconds` is now `0` (unlimited) by default, so a slow
  model (e.g. qwen4:35b-a3b thinking for tens of thousands of tokens) finishes instead of being
  killed at 600 s; `game.max_turn_seconds` still gates whether a new call may start. Both prompts
  now instruct the model to think briefly and decide. Prompt caching: the strategy guide no longer
  repeats inside the strategist user prompt (it already rides in the system prompt), and the
  tactical prompt keeps the stable plan/phase/expansion block first, with the append-only 24-turn
  history next and the volatile state and decision menus last, so the prefix cache survives
  between turns.
- 1.5.1 only: the Legacy Path system was removed from the bridge. The plan field is now
  `triumph_focus` (old saved plans migrate on load), the snapshot reports dominance windows and
  victory standings instead of legacy scores, dedication actions are `add_dedication` /
  `finish_dedications`, and prompts/coherence check Triumph focus against the primary victory.
- AI strategy guide: `docs/civ7-ai-strategy-guide.md`, researched for Civ VII 1.5.1 (Triumphs and
  dominance victories replace the old Legacy Paths), covering every leader/persona, all six attribute
  trees, Apex/Time-Tested civs and Syncretism, towns/cities, war, diplomacy, religion, and age
  playbooks. It is loaded once and injected into the system prompt (and the strategist prompt) on
  every call, with a short fallback if the file is missing; prompt version 1.4.
- Hardening: a timed-out re-ask no longer crashes the bridge or discards the first attempt's choices;
  `unstick` always returns a list of notes, so the Python loop cannot iterate a boolean or dict; one bad
  poll no longer kills the bridge. Research only counts as done once it leaves progress, so switching
  away from a node no longer makes the prompt claim it was researched. `uninstall.ps1 -RemoveData` now
  also removes the persisted turn-history files, and dev-only packages moved to `requirements-dev.txt`.
- Turn-loop safety: decisions solved in an earlier round are not re-asked; on the last round the bridge
  force-clears every unordered unit and ends the turn, and `endTurn` itself force-clears unit blockers
  before sending the turn. A turn that still cannot complete backs off for a minute instead of being
  re-entered every poll. Founders are never dropped from decisions by the unit cap or readiness filter.
- Aggressive expansion: idle towns now get production decisions, a founder must move or found, and open
  settlement room with no founder forces a settler. Expansion stays the priority while the cap is open.
- Campaign planning: the strategist writes a campaign plan and named settlement targets, and the bridge
  tracks finished research, so the medium- and long-term plan is present in every tactical prompt.
- Rolling task chain: the strategist hands down `next_tasks` for the next few turns; the tactical model
  reports completed and blocked tasks, which the bridge applies and persists with the plan. Divergences
  are shown back on the next turn, and the same divergence three turns in a row forces an early plan review.
- Turn history is persisted alongside the plan, so a bridge restart keeps the Recent turns view.
- Expansion and growth: founding labels now state the site's terrain, river and game factors; growth
  options name the river; coherence checks prefer recommended sites and marches over founding elsewhere,
  and rivers, resources and flat tiles over poor terrain. An expansion guide is injected on Opening,
  Expansion and Development phases.
- Bridge that plays one Civ VII hotseat seat with a local Ollama model over the game's UI debugger.
- Mod: hotseat lobby panel for Traditional AI / Ollama, model and thinking level.
- Persistent victory plan, legal-option menus, coherence checks, fallback ladder, readable per-game logs.
- Harness-driven real-game tests that restore the user's saves and settings.
- `install.ps1` and `uninstall.ps1`.
- Full games: war and peace, diplomatic actions and responses, trade routes, religion and missionaries,
  city purchases and upgrades, capture decisions, commanders, age transitions (next civilization and
  dedications), syncretism, defeat and victory reporting, and save/load.
