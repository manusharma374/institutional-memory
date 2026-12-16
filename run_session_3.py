"""
Session 3 — "What have you learned?" (stretch goal S4).

No new documents. The memory store is attached READ-ONLY and the agent is
asked to summarise what it has learned across previous sessions. The answer
is the most direct view of what is actually in memory.

Usage:
    python run_session_3.py
"""

import os
import sys
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8")

QUESTION = (
    "Summarise everything you've learned about this company across our "
    "previous sessions. Read /mnt/memory/ first and base your answer only on "
    "what is stored there. Call out anything that changed over time."
)

OUTPUT_DIR = Path("outputs")


def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY before running.")

    for required in (".agent_id", ".environment_id", ".memory_store_id"):
        if not Path(required).exists():
            raise SystemExit(f"Missing {required}. Run create_agent.py first.")

    agent_id = Path(".agent_id").read_text(encoding="utf-8").strip()
    environment_id = Path(".environment_id").read_text(encoding="utf-8").strip()
    memory_store_id = Path(".memory_store_id").read_text(encoding="utf-8").strip()

    client = Anthropic()

    session = client.beta.sessions.create(
        agent=agent_id,
        environment_id=environment_id,
        title="Session 3 — what have you learned?",
        resources=[
            {
                "type": "memory_store",
                "memory_store_id": memory_store_id,
                "access": "read_only",
                "instructions": "Your persistent memory from earlier sessions. Read only.",
            }
        ],
    )

    parts: list[str] = []
    print("Agent working...\n")
    with client.beta.sessions.events.stream(session.id) as stream:
        client.beta.sessions.events.send(
            session.id,
            events=[{"type": "user.message", "content": [{"type": "text", "text": QUESTION}]}],
        )
        for event in stream:
            if event.type == "agent.message":
                for block in event.content:
                    if getattr(block, "type", None) == "text":
                        parts.append(block.text)
                        print(block.text, end="", flush=True)
            elif event.type == "agent.tool_use":
                inp = getattr(event, "input", {}) or {}
                target = inp.get("path") or inp.get("file_path") or inp.get("command") or ""
                print(f"\n  [{getattr(event, 'name', '?')}  {target}]", flush=True)
            elif event.type == "session.status_idle":
                print("\n\n[agent finished]")
                break

    OUTPUT_DIR.mkdir(exist_ok=True)
    out = OUTPUT_DIR / "session3.txt"
    out.write_text(
        f"=== SESSION 3 ===\nQuestion: {QUESTION}\n\n--- ANSWER ---\n{''.join(parts)}\n",
        encoding="utf-8",
    )
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
