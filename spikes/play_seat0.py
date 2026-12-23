"""Dev tool: finish human seat 0's turn with the rule-based decisions, so the model seat can play.

    python -m spikes.play_seat0
"""

from __future__ import annotations

from bridge.agent import GameAgent


def main() -> None:
    agent = GameAgent()
    status = agent.status()
    if status.get("local") != 0:
        print("seat 0 is not playing:", status.get("local"))
        return
    agent.take_seat(0, "")
    for _ in range(4):
        for decision in agent.decisions(0):
            option = next(o for o in decision["options"] if o["key"] == decision["default"])
            agent.execute(0, option["action"])
        if agent.end_turn(0).get("ok"):
            break
        agent.unstick(0)
    agent.link.call("(document.getElementById('ollama-cover')?.remove(), true)")
    print(agent.status())


if __name__ == "__main__":
    main()
