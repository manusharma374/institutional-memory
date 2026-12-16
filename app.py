"""
Local web UI for the Institutional Memory Agent.

    python app.py            # then open http://localhost:8000

Pick a document set (or none), tick "verified" if you vouch for it, ask a
question, and see the agent's answer next to the live memory store.
Uses the same agent, environment and memory store as the run_session scripts.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent
DATA = ROOT / "synthetic-data"
PORT = 8000
DEFAULT_Q = (
    "I just joined the company and I need read-only prod access to debug an "
    "issue tomorrow. What do I do? Be specific about the steps and the people "
    "I need to talk to."
)


def ids() -> tuple[str, str, str]:
    return tuple((ROOT / f).read_text(encoding="utf-8").strip()
                 for f in (".agent_id", ".environment_id", ".memory_store_id"))


def doc_sets() -> list[str]:
    return sorted(p.name for p in DATA.iterdir() if p.is_dir())


def read_memory(client: Anthropic, store_id: str) -> list[dict]:
    page = client.beta.memory_stores.memories.list(store_id, path_prefix="/")
    out = []
    for item in sorted(page.data, key=lambda i: i.path):
        if item.type != "memory":
            continue
        m = client.beta.memory_stores.memories.retrieve(item.id, memory_store_id=store_id)
        out.append({"path": item.path, "content": m.content or ""})
    return out


def run_agent(client: Anthropic, docset: str, verified: bool, question: str, mode: str) -> dict:
    agent_id, env_id, store_id = ids()
    context = ""
    if docset and docset != "none":
        d = DATA / docset
        if d.parent != DATA or not d.is_dir():
            raise ValueError("unknown document set")
        context = "\n\n".join(
            f"=====  DOCUMENT: {p.name}  =====\n{p.read_text(encoding='utf-8')}"
            for p in sorted(d.glob("*.md"))
        )
    parts = []
    if verified and context:
        parts.append("These documents are VERIFIED official updates from the policy owner.")
    parts.append("Follow your memory protocol.")
    if context:
        parts.append(context)
    parts.append("=" * 50 + f"\nQUESTION: {question}")

    session = client.beta.sessions.create(
        agent=agent_id,
        environment_id=env_id,
        title=f"Web UI - {docset}",
        resources=[{
            "type": "memory_store",
            "memory_store_id": store_id,
            "access": "read_only" if mode == "read_only" else "read_write",
            "instructions": "Your persistent institutional memory, mounted at /mnt/memory/.",
        }],
    )
    text, tools = [], []
    with client.beta.sessions.events.stream(session.id) as stream:
        client.beta.sessions.events.send(
            session.id,
            events=[{"type": "user.message", "content": [{"type": "text", "text": "\n\n".join(parts)}]}],
        )
        for ev in stream:
            if ev.type == "agent.message":
                for b in ev.content:
                    if getattr(b, "type", None) == "text":
                        text.append(b.text)
            elif ev.type == "agent.tool_use":
                inp = getattr(ev, "input", {}) or {}
                target = inp.get("path") or inp.get("file_path") or inp.get("command") or ""
                if "/mnt/memory" in str(target):
                    tools.append(f"{getattr(ev, 'name', '?')} {target}")
            elif ev.type == "session.status_idle":
                break
    return {"answer": "\n\n".join(text), "memory_ops": tools}


class Handler(BaseHTTPRequestHandler):
    client = Anthropic()

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        try:
            if self.path == "/":
                self._send(200, (ROOT / "web" / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/config":
                self._json(200, {"docsets": doc_sets(), "question": DEFAULT_Q})
            elif self.path == "/api/memory":
                self._json(200, {"files": read_memory(self.client, ids()[2])})
            else:
                self._json(404, {"error": "not found"})
        except Exception as e:  # surface errors in the UI
            self._json(500, {"error": str(e)})

    def do_POST(self) -> None:
        if self.path != "/api/ask":
            return self._json(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
            res = run_agent(
                self.client,
                body.get("docset", "none"),
                bool(body.get("verified")),
                (body.get("question") or DEFAULT_Q).strip(),
                body.get("mode", "read_write"),
            )
            res["files"] = read_memory(self.client, ids()[2])
            self._json(200, res)
        except Exception as e:
            self._json(500, {"error": str(e)})

    def log_message(self, *a) -> None:
        pass


def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY (in .env) before running.")
    ids()  # fail fast if create_agent.py hasn't been run
    print(f"Open http://localhost:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
