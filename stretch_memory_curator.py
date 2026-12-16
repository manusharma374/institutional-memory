"""
Stretch goal: the Memory Curator sub-agent.

After multiple sessions, the main agent's memory store can become messy —
duplicates, stale facts, contradictions that were never resolved.

This script creates a SECOND agent whose only job is to curate memory. It runs
in a session with the main agent's memory store attached read/write.

Usage:
    python stretch_memory_curator.py
"""

import os
import sys
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8")


CURATOR_SYSTEM_PROMPT = """\
You are the Memory Curator. Your only job is memory hygiene.

The store you curate is mounted at /mnt/memory/. On each run:

1. List and read every file.
2. Merge duplicates — keep the most recent version and keep any
   "previously X, changed to Y on <date>" lines.
3. Flag unresolved contradictions to the operator in your report. NEVER delete
   a side of an unresolved contradiction.
4. Remove only entries that are ephemeral (one-off questions, conversation
   snippets) or verbatim copies of source documents. Do not prune by age.
5. Ensure files follow the layout policies/, people/, faq/ and each starts
   with an "Effective: | Source: | Supersedes:" header; fix if missing.
6. Finish with a short report: what you merged, removed, flagged.

Do NOT add new knowledge. Do NOT answer domain questions. You only clean.
"""


def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY before running.")

    for required in (".agent_id", ".environment_id", ".memory_store_id"):
        if not Path(required).exists():
            raise SystemExit(f"Missing {required}. Run create_agent.py first.")

    main_agent_id = Path(".agent_id").read_text(encoding="utf-8").strip()
    environment_id = Path(".environment_id").read_text(encoding="utf-8").strip()
    memory_store_id = Path(".memory_store_id").read_text(encoding="utf-8").strip()

    client = Anthropic()

    curator_path = Path(".curator_agent_id")
    if curator_path.exists():
        curator_id = curator_path.read_text(encoding="utf-8").strip()
        print(f"Reusing curator agent {curator_id}")
    else:
        curator = client.beta.agents.create(
            name="Memory Curator",
            model="claude-haiku-4-5-20251001",
            system=CURATOR_SYSTEM_PROMPT,
            tools=[{"type": "agent_toolset_20260401"}],
            metadata={
                "role": "memory-curator",
                "for_agent": main_agent_id,
                "hackathon": "partner-basecamp-2026",
            },
        )
        curator_id = curator.id
        curator_path.write_text(curator_id, encoding="utf-8")
        print(f"Curator agent created: {curator_id}")

    session = client.beta.sessions.create(
        agent=curator_id,
        environment_id=environment_id,
        title="Memory curation run",
        resources=[
            {
                "type": "memory_store",
                "memory_store_id": memory_store_id,
                "access": "read_write",
                "instructions": "The store to curate. Mounted at /mnt/memory/.",
            }
        ],
    )

    print("Curator working...\n")
    text_parts: list[str] = []
    with client.beta.sessions.events.stream(session.id) as stream:
        client.beta.sessions.events.send(
            session.id,
            events=[
                {
                    "type": "user.message",
                    "content": [
                        {
                            "type": "text",
                            "text": "Curate the memory store at /mnt/memory/. "
                            "Follow your standard process and report back.",
                        }
                    ],
                }
            ],
        )
        for event in stream:
            if event.type == "agent.message":
                for block in event.content:
                    if getattr(block, "type", None) == "text":
                        text_parts.append(block.text)
                        print(block.text, end="", flush=True)
            elif event.type == "session.status_idle":
                break

    Path("outputs").mkdir(exist_ok=True)
    Path("outputs/curator.txt").write_text("".join(text_parts), encoding="utf-8")
    print("\n\nSaved to outputs/curator.txt")
    print("Inspect the cleaned store:  python inspect_memory.py")


if __name__ == "__main__":
    main()
