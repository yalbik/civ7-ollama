"""Play one turn for the Ollama seat: plan, choose, validate, execute, and always end the turn."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from bridge import prompts
from bridge.actions import validate_action
from bridge.coherence import check_choices, check_strategy, supported_victories
from bridge.config import Config
from bridge.logger import GameLog
from bridge.ollama_client import ModelClient, OllamaBadResponse, OllamaTimeout, OllamaUnavailable
from bridge.snapshot import derived, sanitize
from bridge.strategy import PATHS, Strategy, divergence_repeated, load_history, load_strategy, review_due, \
    review_trigger, save_history, save_strategy

DECISION_ORDER = ("age_civ", "dedication", "first_meet", "diplomacy_response", "call_to_arms", "deal", "capture",
                  "capital", "narrative", "war", "city_attack", "government", "policy", "celebration", "pantheon",
                  "religion", "belief", "syncretism", "tech", "civic", "attribute", "city_state", "resources",
                  "town_focus", "production", "population", "purchase", "promotion", "unit", "diplomacy")
UNIT_BLOCKERS = ("UNITS", "UNIT_NEEDS_ORDERS", "STACKED_UNITS", "UNIT_PROMOTION")
# Optional choices are offered once per turn, not again while clearing blockers.
ONCE_PER_TURN = ("war", "diplomacy", "purchase", "city_attack")
OLLAMA_RETRY_SECONDS = 10.0
MAX_ROUNDS = 8
END_TURN_CHECKS = 10
# A blocker that survives two unstick passes is not going to clear by being
# re-dismissed; re-entering it is what used to restart the turn in a loop.
UNSTICK_PASSES = 2


class Game(Protocol):
    def status(self) -> dict[str, Any]: ...
    def take_seat(self, seat: int, message: str) -> dict[str, Any]: ...
    def set_cover(self, message: str) -> None: ...
    def snapshot(self, seat: int) -> dict[str, Any]: ...
    def decisions(self, seat: int) -> list[dict[str, Any]]: ...
    def execute(self, seat: int, action: dict[str, Any]) -> dict[str, Any]: ...
    def verify(self, seat: int, action: dict[str, Any], before: str | None) -> bool | None: ...
    def unstick(self, seat: int) -> list[str]: ...
    def force_clear_units(self, seat: int) -> list[str]: ...
    def end_turn(self, seat: int) -> dict[str, Any]: ...


class SeatLost(Exception):
    """The seat stopped being the active local player (game left, loaded or reloaded)."""


class SeatController:
    def __init__(self, game: Game, model: ModelClient, config: Config, log: GameLog, state_file: Path, *,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
                 settle_seconds: float = 0.6) -> None:
        self.game = game
        self.model = model
        self.config = config
        self.log = log
        self.state_file = state_file
        self.seat = config.game.seat
        self.clock = clock
        self.sleep = sleep
        self.settle_seconds = settle_seconds
        self.strategy: Strategy | None = None
        self.history: list[str] = []
        self.divergences: list[str] = []
        self._research_seen: dict[str, str | None] = {}
        self._turn: int | None = None
        self._turn_started = 0.0
        self._calls = 0
        self._actions = 0
        self._deadline = 0.0
        # Token totals accumulated across this turn's model calls; Ollama
        # reports per call, so the end-of-turn line sums them. The peak
        # tracks the largest single call's prompt + generation, which is
        # what actually fills the context window.
        self._turn_prompt_tokens = 0
        self._turn_eval_tokens = 0
        self._turn_eval_duration_ns = 0
        self._turn_prefill_duration_ns = 0
        self._turn_peak_context = 0
        # Session totals across every turn played by this controller, for
        # the running tally in the end-of-turn stats.
        self._session_prompt_tokens = 0
        self._session_eval_tokens = 0
        self._identity: str | None = None

    def _cover(self, state: str) -> None:
        """Cover text naming the model and the leader/civilization it plays.

        Built from the first snapshot of the turn and reused for the rest of
        the turn, so a mid-turn snapshot cannot change the cover mid-sentence.
        """
        if self._identity is None:
            self._identity = f"{self.config.ollama.model} (Ollama)"
        self.game.set_cover(f"{self._identity} is {state}...")

    def _finish_turn_stats(self) -> None:
        if not self._turn_started:
            return
        self.log.turn_stats(elapsed=self.clock() - self._turn_started,
                            prompt_tokens=self._turn_prompt_tokens, eval_tokens=self._turn_eval_tokens,
                            eval_duration_ns=self._turn_eval_duration_ns,
                            prompt_eval_duration_ns=self._turn_prefill_duration_ns,
                            peak_context=self._turn_peak_context, num_ctx=self.config.ollama.num_ctx,
                            session_prompt_tokens=self._session_prompt_tokens,
                            session_eval_tokens=self._session_eval_tokens)
        self._turn_started = 0.0

    # ----------------------------------------------------------------- the turn
    def play_turn(self) -> bool:
        """Return True once the turn has been completed."""
        snapshot = sanitize(self.game.snapshot(self.seat))
        me = snapshot.get("me", {})
        if me.get("leader") or me.get("civ"):
            self._identity = (f"{self.config.ollama.model} ({me.get('leader', '?')} - {me.get('civ', '?')})"
                              if self.config.ollama.model else f"{me.get('leader', '?')} - {me.get('civ', '?')}")
        self.game.take_seat(self.seat, f"{self._identity or 'Ollama'} is thinking...")
        facts = derived(snapshot)
        if snapshot["turn"] != self._turn:
            self._turn = snapshot["turn"]
            self._calls = self._actions = 0
            self._turn_started = self.clock()
            self._turn_prompt_tokens = self._turn_eval_tokens = 0
            self._turn_eval_duration_ns = self._turn_prefill_duration_ns = 0
            self._turn_peak_context = 0
            self._deadline = self.clock() + self.config.game.max_turn_seconds
            self.log.turn(snapshot["turn"], snapshot.get("age", ""), prompts.classify_phase(snapshot, facts))
        self.log.debug("snapshot", snapshot)
        self._ensure_strategy(snapshot, facts)

        done: list[str] = []
        self._solved: set[str] = set()
        self._unstick_tried: dict[str, int] = {}
        for round_number in range(MAX_ROUNDS):
            decisions = self.game.decisions(self.seat)
            if round_number:
                # After the first pass only revisit units if they are what blocks the turn.
                blocking = self.game.status().get("blocking")
                decisions = [d for d in decisions if d["kind"] not in ONCE_PER_TURN]
                if blocking not in UNIT_BLOCKERS:
                    decisions = [d for d in decisions if d["kind"] != "unit"]
                # A decision that was solved in an earlier round is not re-asked:
                # re-prompting it is what turned one bad round into a loop.
                decisions = [d for d in decisions if d["key"] not in self._solved]
            decisions.sort(key=lambda d: DECISION_ORDER.index(d["kind"]) if d["kind"] in DECISION_ORDER else 99)
            if decisions:
                snapshot = sanitize(self.game.snapshot(self.seat)) if round_number else snapshot
                facts = derived(snapshot)
                self._cover("thinking")
                choices = self._choose(snapshot, facts, decisions)
                self._cover("acting")
                done += self._apply(snapshot, decisions, choices)
                self._solved.update(choices)
                if self.game.status().get("inGame") is False:
                    # Choosing the next civilization can start loading the new age at once.
                    self._record_turn(snapshot["turn"], done)
                    self._finish_turn_stats()
                    return True
            result = self.game.end_turn(self.seat)
            if result.get("ok"):
                if not self._turn_completed(snapshot["turn"]):
                    # The game can silently ignore the request, for example while a unit is still moving.
                    self.log.warning("the game did not register the end of the turn; trying again")
                    continue
                self._record_turn(snapshot["turn"], done)
                self.log.did("ended the turn")
                self._finish_turn_stats()
                self.game.set_cover(f"{self._identity or 'Ollama'} finished its turn.")
                return True
            # Unstick, but only a bounded number of passes per blocker for
            # the whole turn: a notification that survives a pass is not
            # cleared by dismissing it again, and re-entering it only
            # restarts the turn.
            blocking = self.game.status().get("blocking")
            if blocking not in (None, "NONE") and self._unstick_tried.get(blocking, 0) < UNSTICK_PASSES:
                self._unstick_tried[blocking] = self._unstick_tried.get(blocking, 0) + 1
                for note in self.game.unstick(self.seat):
                    self.log.did(note)
            if round_number >= MAX_ROUNDS - 1:
                # Last resort: hold every unit and end the turn. The loop must
                # not outlive this turn; a human can see the log and intervene.
                for note in self.game.force_clear_units(self.seat):
                    self.log.did(note)
                result = self.game.end_turn(self.seat)
                if result.get("ok") and self._turn_completed(snapshot["turn"]):
                    self._record_turn(snapshot["turn"], done)
                    self.log.did("ended the turn (force-cleared)")
                    self._finish_turn_stats()
                    return True
            self.sleep(self.settle_seconds)
        self.log.warning(f"the turn is still blocked by {self.game.status().get('blocking')}; "
                         "leaving the turn for the next poll instead of looping")
        self._finish_turn_stats()
        self._turn = None
        return False

    def _record_turn(self, turn: int, done: list[str]) -> None:
        self.history.append(f"T{turn}: {'; '.join(done) or 'no actions'}")
        # Keep the full 24-turn window (strategy.HISTORY_KEEP): the prompt
        # block is append-only, so dropping entries early would break the
        # prefix-cache reuse the ordering is built for.
        self.history = self.history[-24:]
        save_history(self.state_file.with_suffix(".history.json"), self.history)

    def _record_tasks(self, data: dict[str, Any]) -> None:
        """Apply the model's completed/blocked task reports to the persisted chain."""
        if self.strategy is None:
            return
        completed = {str(item) for item in data.get("completed_tasks", []) if isinstance(item, str)}
        blocked = {item.get("id"): item.get("reason", "")
                   for item in data.get("blocked_tasks", []) if isinstance(item, dict) and item.get("id")}
        if not completed and not blocked:
            return
        changed = False
        kept: list = []
        for task in self.strategy.next_tasks:
            if task.id in completed:
                self.log.did(f"task {task.id} done: {task.text}")
                changed = True
                continue
            if task.id in blocked:
                if task.blocked != bool(blocked[task.id]):
                    task.blocked = True
                    changed = True
                self.log.warning(f"task {task.id} blocked: {blocked[task.id] or 'no reason given'}")
            kept.append(task)
        self.strategy.next_tasks = kept
        if changed:
            save_strategy(self.state_file, self.strategy)

    def _turn_completed(self, turn: int) -> bool:
        for _ in range(END_TURN_CHECKS):
            status = self.game.status()
            if status.get("local") != self.seat or status.get("sent") or not status.get("active") \
                    or status.get("turn") != turn or status.get("inGame") is False:
                return True
            self.sleep(self.settle_seconds)
        return False

    # ----------------------------------------------------------------- model
    def _time_left(self) -> float:
        return self._deadline - self.clock()

    def _can_call(self) -> bool:
        if self._calls >= self.config.game.max_model_calls_per_turn:
            return False
        if self._time_left() <= 0:
            self.log.warning("the turn's time limit is used up; using safe defaults")
            return False
        return True

    def _ask(self, user: str, schema: dict[str, Any], temperature: float) -> dict[str, Any] | None:
        waiting = False
        streamed = False

        def on_chunk(thinking_piece: str, content_piece: str) -> None:
            nonlocal streamed
            if thinking_piece:
                streamed = True
            self.log.live_thinking(thinking_piece, content_piece)

        while True:
            try:
                # timeout_seconds 0 = unlimited: an in-flight call is never
                # cut off. max_turn_seconds still gates starting new calls,
                # and the call floor keeps a capped call from being instant.
                timeout = None if self.config.ollama.timeout_seconds <= 0 \
                    else max(30.0, self._time_left())
                # Stream the thinking into the log as it is generated, so a
                # long think is watchable instead of a blank wait. Clients
                # that cannot stream (the stub) ignore on_chunk.
                reply = self.model.chat(prompts.system_prompt(), user, schema, temperature=temperature,
                                        timeout=timeout, on_chunk=on_chunk)
                break
            except OllamaUnavailable as exc:
                # Default fallback is to wait: never fake a takeover while Ollama is down.
                if not waiting:
                    self.log.warning(f"{exc}; waiting for Ollama before ending the turn")
                    waiting = True
                self.log.finish_live_thinking()
                self.game.set_cover("Waiting for Ollama. Start the Ollama app to continue.")
                self.sleep(OLLAMA_RETRY_SECONDS)
                status = self.game.status()
                if status.get("local") != self.seat or not status.get("active"):
                    raise SeatLost("the seat changed while waiting for Ollama") from exc
                self._deadline = self.clock() + self.config.game.max_turn_seconds
            except (OllamaTimeout, OllamaBadResponse) as exc:
                self._calls += 1
                self.log.finish_live_thinking()
                self.log.warning(str(exc))
                return None
        self._calls += 1
        self.log.finish_live_thinking()
        self._turn_prompt_tokens += reply.prompt_tokens
        self._turn_eval_tokens += reply.eval_tokens
        self._turn_eval_duration_ns += reply.eval_duration_ns
        self._turn_prefill_duration_ns += reply.prompt_eval_duration_ns
        self._session_prompt_tokens += reply.prompt_tokens
        self._session_eval_tokens += reply.eval_tokens
        self._turn_peak_context = max(self._turn_peak_context,
                                      reply.prompt_tokens + reply.eval_tokens)
        if not streamed or not reply.thinking:
            # A non-streaming client (or one that sent no thinking chunks)
            # still gets the whole thought logged once, as before.
            self.log.thinking(reply.thinking)
        self.log.debug("reply", reply.content)
        try:
            data = json.loads(reply.content)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            self.log.warning("the model's answer was not the requested format")
            return None
        return data

    # ----------------------------------------------------------------- strategy
    def _ensure_strategy(self, snapshot: dict[str, Any], facts: dict[str, Any]) -> None:
        restored = False
        if self.strategy is None:
            self.history = load_history(self.state_file.with_suffix(".history.json"))
            self.strategy = load_strategy(self.state_file, snapshot)
            if self.strategy:
                restored = True
                self.log.line(f"Restored the saved plan: {self.strategy.summary()}")
            elif snapshot["turn"] > 1:
                self.log.warning("no usable saved plan; deriving a new one from the current position")
        previous = self.strategy
        if previous and not review_due(previous, snapshot, self.config.game.strategy_review_turns,
                                       self.divergences):
            self._note_research(previous, snapshot)
            if restored or len(snapshot["cities"]) > previous.city_count:
                previous.city_count = len(snapshot["cities"])
                save_strategy(self.state_file, previous)
            return
        trigger = review_trigger(previous, snapshot) if previous else None
        repeated = divergence_repeated(self.divergences)
        if repeated is not None:
            trigger = trigger or "the same divergence was flagged three turns in a row"
            self.log.warning(f"reviewing the plan because of repeated divergence: {repeated}")
        self.divergences = []
        self.strategy = self._strategist(snapshot, facts, previous, trigger)
        save_strategy(self.state_file, self.strategy)
        changed = previous is None or previous.primary != self.strategy.primary
        self.log.line(f"{'New plan' if changed else 'Plan reviewed'}: {self.strategy.summary()}")
        if previous and changed:
            self.log.line(f"Plan changed from {previous.primary} because {trigger or 'there was no usable plan'}")
        self.log.said(self.strategy.rationale)

    def _note_research(self, strategy: Strategy, snapshot: dict[str, Any]) -> None:
        """Record research that was in progress and is no longer, so queues stop re-queuing it.

        A node still being researched is not done: switching away from it must
        not make the prompt claim it was researched. Remember the node seen
        last time and only record it once it is gone from the snapshot.
        """
        if strategy.age != snapshot.get("age"):
            self._research_seen = {}
            return
        changed = False
        for kind in ("tech", "civic"):
            current = (snapshot.get("research", {}).get(kind) or "").replace(" (mastery)", "").strip() or None
            previous = self._research_seen.get(kind)
            # A different node now in progress (or the slot emptied) means the
            # previous one finished; a node still in progress is not done.
            if previous and previous != current and previous not in strategy.done_research:
                strategy.done_research.append(previous)
                changed = True
            self._research_seen[kind] = current
        if changed:
            strategy.done_research = strategy.done_research[-24:]
            save_strategy(self.state_file, strategy)

    def _strategist(self, snapshot: dict[str, Any], facts: dict[str, Any], previous: Strategy | None,
                    trigger: str | None) -> Strategy:
        stamp = {"age": snapshot.get("age", ""), "civ": snapshot.get("me", {}).get("civType", ""),
                 "reviewed_turn": snapshot["turn"], "city_count": len(snapshot["cities"])}
        if previous is not None:
            stamp["done_research"] = previous.done_research
        violations: list[str] = []
        for _attempt in range(2):
            if not self._can_call():
                break
            user, schema = prompts.strategist_prompt(snapshot, facts, previous, trigger, violations,
                                                     history=self.history)
            data = self._ask(user, schema, self.config.ollama.temperature_strategist)
            if data is None:
                continue
            try:
                proposal = Strategy.from_dict({**data, **stamp})
            except (TypeError, ValueError) as exc:
                violations = [str(exc)]
                continue
            if previous and trigger is None and proposal.primary != previous.primary:
                self.log.line(f"Kept the primary victory {previous.primary}: nothing justifies changing it")
                proposal.primary, proposal.triumph_focus = previous.primary, previous.triumph_focus
                if proposal.fallback == proposal.primary:
                    proposal.fallback = previous.fallback
            # A review may refine the campaign, but it must not silently drop
            # research the bridge has already seen finish.
            if previous is not None:
                proposal.done_research = sorted(set(proposal.done_research) | set(previous.done_research))
            violations = check_strategy(proposal, snapshot)
            if not violations:
                return proposal
            self.log.warning("plan rejected: " + " ".join(violations))
        if previous:
            previous.age, previous.civ = stamp["age"], stamp["civ"]
            previous.reviewed_turn, previous.city_count = stamp["reviewed_turn"], stamp["city_count"]
            self.log.warning("keeping the previous plan")
            return previous
        supported = supported_victories(snapshot) or list(PATHS)
        fallback = next(p for p in [*supported, *PATHS] if p != supported[0])
        self.log.warning("the model gave no usable plan; the bridge chose one from the civilization's traits")
        return Strategy(primary=supported[0], fallback=fallback, triumph_focus=supported[0], war_stance="defensive",
                        rationale="Chosen by the bridge from leader and civilization traits.", **stamp)

    # ----------------------------------------------------------------- tactics
    def _choose(self, snapshot: dict[str, Any], facts: dict[str, Any],
                decisions: list[dict[str, Any]]) -> dict[str, str]:
        assert self.strategy is not None
        defaults = {d["key"]: d["default"] for d in decisions}
        valid = {d["key"]: {o["key"] for o in d["options"]} for d in decisions}
        choices: dict[str, str] = {}
        problems: dict[str, str] = {}
        violations: list[str] = []
        accepted: dict[str, Any] | None = None
        for attempt in range(2):
            if not self._can_call():
                break
            user, schema = prompts.tactical_prompt(snapshot, facts, self.strategy, decisions, self.history,
                                                   violations, self.config.ollama.num_ctx, self.divergences)
            data = self._ask(user, schema, self.config.ollama.temperature)
            answered = data.get("choices") if data else None
            if not isinstance(answered, dict):
                violations = ["The answer was not in the requested format."]
                continue
            assert data is not None
            choices = {k: v for k, v in answered.items() if k in valid and v in valid[k]}
            missing = {k: "no valid option was chosen" for k in valid if k not in choices}
            incoherent = check_choices(decisions, choices, self.strategy, facts)
            problems = {**missing, **incoherent}
            self.log.said(str(data.get("summary", "")))
            if data.get("divergence"):
                self.log.line(f"Diverging from plan: {data['divergence']}")
                self.divergences.append(str(data["divergence"]).strip())
                self.divergences = self.divergences[-4:]
            if not incoherent and len(missing) * 2 <= len(decisions):
                accepted = data
                break
            if attempt == 0:
                violations = [f"{k}: {why}" for k, why in problems.items()]
                self.log.warning("asking again: " + " ".join(violations))
        if accepted is not None:
            # Task reports apply to the final accepted answer only, not to a
            # first attempt that was re-asked for incoherence.
            self._record_tasks(accepted)
        if not choices:
            self.log.warning("no usable answer from the model; using safe defaults")
            return defaults
        for key, why in problems.items():
            self.log.warning(f"used the safe default for {key}: {why}")
            choices[key] = defaults[key]
        return {**defaults, **choices}

    def _apply(self, snapshot: dict[str, Any], decisions: list[dict[str, Any]],
               choices: dict[str, str]) -> list[str]:
        done: list[str] = []
        size = snapshot.get("mapSize")
        map_size = (size[0], size[1]) if size else None
        for decision in decisions:
            if self._actions >= self.config.game.max_actions_per_turn:
                self.log.warning("action limit for this turn reached")
                break
            option = next((o for o in decision["options"] if o["key"] == choices.get(decision["key"])), None)
            if option is None or option["action"].get("type") == "no_action":
                continue
            action = option["action"]
            summary = describe(decision, option)
            error = validate_action(action, self.seat, map_size)
            if error:
                self.log.warning(f"rejected '{summary}': {error}")
                continue
            self._actions += 1
            result = self.game.execute(self.seat, action)
            if not result.get("ok"):
                self.log.warning(f"could not {summary}: {result.get('reason')}")
                continue
            self.sleep(self.settle_seconds)
            if self.game.verify(self.seat, action, result.get("before")) is False:
                self.log.warning(f"asked to {summary}, but the game shows no change")
                continue
            self.log.did(summary)
            done.append(summary)
        return done


def describe(decision: dict[str, Any], option: dict[str, Any]) -> str:
    """Plain-language description of an action, built by the bridge from the verified menu."""
    action = option["action"]
    kind = action["type"]
    who = decision["subject"].rsplit(",", 1)[0] if decision["kind"] == "unit" else decision["subject"]
    who = who.split(" (population")[0]
    name = option["label"].split(" (")[0].split(". ")[0].split(": ")[0].strip()
    if kind == "choose_age_civ":
        return f"lead {action['name']} in the next age"
    if kind == "add_dedication":
        return f"take the dedication {action['name']}"
    if kind == "finish_dedications":
        return "begin the new age"
    if kind == "set_production":
        return f"{name} in {who.split(' has nothing')[0]}"
    if kind == "purchase":
        return f"{name} in {who.removeprefix('Spend gold in ').rstrip('?')}"
    if kind == "move_unit":
        march = option["label"].split(" at (")[0] if option["label"].startswith("March toward") else ""
        return f"move {who} toward ({action['x']},{action['y']})" + (f" ({march.lower()})" if march else "")
    if kind == "attack":
        return f"attack ({action['x']},{action['y']}) with {who}"
    if kind == "city_attack":
        return f"{who.split(' can fire')[0]} fired on ({action['x']},{action['y']})"
    if kind == "found_city":
        return f"found a settlement with {who}"
    if kind == "unit_command":
        return f"{option['label'].split(' (')[0].lower()} ({who})"
    if kind in ("unit_operation", "trade_route"):
        return f"{name.lower()} ({who})"
    if kind in ("set_tech", "set_civic"):
        return f"research {name}"
    if kind == "expand_city":
        return f"grow {who.split(' grew')[0]} onto ({action['x']},{action['y']})"
    if kind == "set_town_focus":
        return f"set town focus to {name}"
    if kind == "first_meet":
        return f"greet them ({action['attitude'].lower()}): {decision['subject']}"
    if kind in ("declare_war", "propose_peace", "diplomatic_action", "answer_call_to_arms", "answer_deal"):
        return name if kind != "answer_deal" else f"{name}: {decision['subject']}"
    if kind == "respond_diplomacy":
        return f"{name} - {decision['subject'].split('.')[0]}"
    return f"{decision['kind'].replace('_', ' ')}: {name}"
