"""Coherence layer (spec §4.4): choices can be legal and still wrong for the plan."""

from __future__ import annotations

from typing import Any

from bridge.strategy import Strategy

# Words in a civilization's or leader's trait list that show an engine for a victory.
ENGINE_WORDS = {
    "science": ("scientific", "science"),
    "culture": ("cultural", "culture"),
    "economic": ("economic", "gold"),
    "military": ("militaristic", "military", "combat"),
}
RETREAT_HP = 40


def supported_victories(snapshot: dict[str, Any]) -> list[str]:
    """Victories the civ's own traits give evidence for, strongest first."""
    me = snapshot.get("me", {})
    text = " ".join([*me.get("leaderTraits", []), *me.get("civTraits", [])]).lower()
    counts = {path: sum(text.count(word) for word in words) for path, words in ENGINE_WORDS.items()}
    return [p for p, n in sorted(counts.items(), key=lambda item: -item[1]) if n > 0]


def check_strategy(proposal: Strategy, snapshot: dict[str, Any]) -> list[str]:
    violations = []
    if proposal.primary == "score":
        violations.append("Score is only a fallback, never the primary victory.")
    if proposal.primary == proposal.fallback:
        violations.append("The fallback victory must differ from the primary.")
    supported = supported_victories(snapshot)
    if proposal.primary in ENGINE_WORDS and supported and proposal.primary not in supported \
            and len(proposal.engine_evidence.strip()) < 30:
        violations.append(
            f"Nothing in your leader or civilization supports a {proposal.primary} victory "
            f"(supported: {', '.join(supported)}). Choose one of those or prove the engine in engine_evidence."
        )
    if proposal.primary != "score" and proposal.triumph_focus != proposal.primary \
            and len(proposal.focus_justification.strip()) < 30:
        violations.append(
            f"Triumph focus {proposal.triumph_focus} does not serve a {proposal.primary} victory; "
            "choose the matching focus or justify it in focus_justification."
        )
    return violations


def _named(label: str, wanted: list[str]) -> bool:
    lowered = label.lower()
    return any(len(w) > 2 and w.lower() in lowered for w in wanted)


# Terrain/feature words in a growth option's label, best first. The agent puts
# the terrain and feature in the label (e.g. "HILL", "RAINFOREST").
TERRAIN_RANK = ("NAVIGABLE_RIVER", "COAST", "FLAT", "HILL", "RAINFOREST", "FOREST", "JUNGLE", "DESERT", "TUNDRA", "SNOW")


def _is_founder(decision: dict[str, Any]) -> bool:
    subject = decision.get("subject", "").upper()
    return "SETTLER" in subject or "FOUNDER" in subject


def _is_specialist(label: str) -> bool:
    lowered = label.lower()
    return "add a specialist" in lowered or "specialist" in lowered


def _terrain_rank(label: str) -> int:
    for index, word in enumerate(TERRAIN_RANK):
        if word in label:
            return index
    return len(TERRAIN_RANK)


def _favorable_attack(option: dict[str, Any]) -> bool:
    """A healthy unit striking a weaker target (the attack the default picks)."""
    hp = option.get("hp")
    target_hp = option.get("targetHp")
    return isinstance(hp, int) and hp >= 60 and isinstance(target_hp, int) and target_hp < hp


def check_choices(
    decisions: list[dict[str, Any]],
    chosen: dict[str, str],
    strategy: Strategy,
    facts: dict[str, Any],
) -> dict[str, str]:
    """Map decision key to why the chosen option contradicts the plan or a hard rule."""
    problems: dict[str, str] = {}
    room = facts.get("settlement_room")
    threatened = facts.get("threatened_cities") or []
    at_war = bool(facts.get("wars"))
    for decision in decisions:
        key = decision["key"]
        options = {o["key"]: o for o in decision["options"]}
        option = options.get(chosen.get(key, ""))
        if option is None:
            continue
        tags = set(option.get("tags", []))
        label = option["label"]
        kind = decision["kind"]
        if kind == "production":
            wants_wonder = "culture" in (strategy.primary, strategy.triumph_focus) \
                or _named(label, strategy.opening_plan)
            if "wonder" in tags and not wants_wonder:
                problems[key] = "Do not build a wonder the plan does not call for."
            elif "settler" in tags and room is not None and room <= 0:
                problems[key] = "You are at the settlement cap; do not train another settler."
            elif room is not None and room > 0 and not facts.get("founders") and "settler" not in tags \
                    and any("settler" in o.get("tags", []) for o in options.values()):
                problems[key] = "There is settlement room open and no settler in the field; train a settler now."
            elif any(name in decision["subject"] for name in threatened) and not facts.get("military_units") \
                    and "military" not in tags and any("military" in o.get("tags", []) for o in options.values()):
                problems[key] = "Enemies are near this city and you have no defender; train one."
        elif kind == "unit":
            if "attack" in tags and (option.get("hp") or 100) < RETREAT_HP \
                    and (option.get("targetHp") or 0) >= (option.get("hp") or 0):
                problems[key] = "That attack is a suicide; heal or retreat instead."
            elif at_war and any(_favorable_attack(o) for o in options.values()) and "attack" not in tags \
                    and "heal" not in tags:
                # A favorable attack is offered and the unit is healthy; a
                # defensive stance governs starting wars, not finishing them.
                problems[key] = "A favorable attack is offered; take it instead of freezing."
            elif at_war and "skip" in tags and not any("heal" in o.get("tags", []) for o in options.values()):
                problems[key] = "Do not idle a military unit in wartime; advance, fortify or attack."
            elif any("found" in o.get("tags", []) and "recommended" in o.get("tags", []) for o in options.values()) \
                    and "found" not in tags:
                problems[key] = "Your settler is on a recommended site; found the settlement now."
            elif "found" in tags and room is not None and room <= 0:
                problems[key] = "You are at the settlement cap; do not found another settlement."
            elif "found" in tags and "recommended" not in tags \
                    and any("recommended" in o.get("tags", []) for o in options.values()):
                problems[key] = "A recommended site is offered this turn; found there instead of the other site."
            elif "found" in tags and room is not None and room > 0 \
                    and any("march" in o.get("tags", []) for o in options.values()):
                problems[key] = "A settler march is offered; march toward the recommended site instead of founding here."
            elif _is_founder(decision) and "move" not in tags and "march" not in tags and "found" not in tags \
                    and any("move" in o.get("tags", []) or "march" in o.get("tags", []) for o in options.values()):
                problems[key] = "A settler must move toward a site or found; do not hold it idle."
        elif kind == "war" and "war" in tags:
            if strategy.war_stance == "defensive":
                problems[key] = "Your plan's war stance is defensive; do not declare war."
            elif "surprise" in tags and strategy.war_stance != "aggressive":
                problems[key] = "Do not declare a surprise war unless your plan is aggressive."
        elif kind == "purchase" and "settler" in tags and room is not None and room <= 0:
            problems[key] = "You are at the settlement cap; do not buy another settler."
        elif kind == "population":
            if _is_specialist(label) and any(not _is_specialist(o["label"]) for o in options.values()):
                problems[key] = ("A growth tile is offered; grow onto it rather than adding a specialist "
                                 "while the city can still expand.")
            elif not _is_specialist(label) and len(options) > 1:
                candidates = [o for o in options.values() if not _is_specialist(o["label"]) and o["key"] != option["key"]]
                resource_options = [o for o in candidates if "resource" in o.get("tags", [])]
                other = resource_options[0] if resource_options else None
                if other is None:
                    other = next((o for o in candidates if _terrain_rank(o["label"]) < _terrain_rank(label)), None)
                if other is not None:
                    problems[key] = (f"Grow onto {other['label'].split(' building')[0]} instead: better terrain "
                                     "than " + label.split(" building")[0] + ".")
        elif kind == "town_focus":
            if "growth" not in tags:
                problems[key] = "Keep growing while the town can grow; a project needs a reason in the plan."
        elif kind in ("tech", "civic"):
            queue = strategy.tech_priorities if kind == "tech" else strategy.civic_priorities
            preferred = next((o for wanted in queue for o in options.values() if _named(o["label"], [wanted])), None)
            if preferred and not _named(label, queue):
                problems[key] = f"The plan's queue says research '{preferred['label'].split(' (')[0]}' next."
    return problems
