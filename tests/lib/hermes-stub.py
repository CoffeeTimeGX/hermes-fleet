#!/usr/bin/env python3
"""Test stand-in for Hermes Agent: just the commands the fleet's lab uses, with no model and
no network. HERMES_HOME is its home (the director profile is HERMES_HOME/profiles/director).

  hermes profile show director        where the profile is, when its folder exists
  hermes -p director config get K     model.default, model.provider, approvals.timeout (120),
                                      skills.external_dirs
  hermes -p director acp --check      "OK", unless HERMES_STUB_NO_ACP is set
  hermes -p director acp              the Agent Client Protocol on stdin and stdout
  hermes -p director chat -Q -q TEXT  one whole answer (basic mode), its session id on stderr;
                                      with --resume ID it says it resumed ID
  hermes -p director cron pause|resume|run ID
  hermes gateway service-status --json   whether the login service is installed (gateway-service/ exists)
  hermes gateway install                 installs it; HERMES_STUB_NO_INSTALL makes it fail
  hermes gateway ensure|start            "starts" the gateway: writes gateway_state.json as a running one
                                         does; HERMES_STUB_NO_START makes it fail

Words in a message to the ACP agent: ASK makes it ask before a command (and say what the
answer was), SLOW streams for 30 seconds (to try Stop), EDIT adds a file change and a step that fails. Each message is answered in chunks,
after a thought and a tool call. HERMES_STUB_LOG names a file that gets each message it reads.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

HOME = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
PROFILE = HOME / "profiles" / "director"


def config_get(key):
    values = {"model.default": "stub-model", "model.provider": "local", "approvals.timeout": 120,
              "skills.external_dirs": [os.environ.get("HERMES_STUB_SKILLS", "")] if os.environ.get("HERMES_STUB_SKILLS") else []}
    if key not in values:
        return 1
    print(json.dumps(values[key]))
    return 0


def cron(verb, rid):
    f = PROFILE / "cron" / "jobs.json"
    data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"jobs": []}
    for j in data.get("jobs", []):
        if j.get("id") == rid:
            if verb in ("pause", "resume"):
                j["enabled"] = verb == "resume"
            else:
                j["last_status"], j["last_run_at"] = "ok", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            f.write_text(json.dumps(data), encoding="utf-8")
            print(f"{verb}: {rid}")
            return 0
    print(f"no job {rid}", file=sys.stderr)
    return 1


class Agent:
    """The ACP side: JSON-RPC 2.0, one message a line."""

    def __init__(self):
        self.lock, self.rid, self.waits = threading.Lock(), 1000, {}
        self.cancelled, self.sessions = threading.Event(), {}
        self.log = os.environ.get("HERMES_STUB_LOG")

    def write(self, msg):
        with self.lock:
            sys.stdout.write(json.dumps(msg) + "\n")
            sys.stdout.flush()

    def update(self, sid, u):
        self.sessions.setdefault(sid, []).append(u)
        self.write({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": sid, "update": u}})

    def ask(self, sid, title):
        with self.lock:
            self.rid += 1
            rid = self.rid
        box = {"done": threading.Event()}
        self.waits[rid] = box
        self.write({"jsonrpc": "2.0", "id": rid, "method": "session/request_permission", "params": {
            "sessionId": sid, "toolCall": {"toolCallId": "tc-ask", "title": title, "kind": "execute",
                                           "content": [{"type": "content", "content": {"type": "text", "text": "rm -rf ./old-renders"}}]},
            "options": [{"optionId": "allow_once", "name": "Allow once", "kind": "allow_once"},
                        {"optionId": "allow_always", "name": "Always allow", "kind": "allow_always"},
                        {"optionId": "deny", "name": "Deny", "kind": "reject_once"}]}})
        box["done"].wait(70)
        out = (box.get("result") or {}).get("outcome") or {}
        return out.get("optionId") or out.get("outcome") or "no answer"

    def prompt(self, rid, params):
        sid = params.get("sessionId")
        words = " ".join(c.get("text", "") for c in params.get("prompt") or [] if isinstance(c, dict))
        self.cancelled.clear()
        self.update(sid, {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": words}})
        self.update(sid, {"sessionUpdate": "agent_thought_chunk", "content": {"type": "text", "text": "Looking at the lab first."}})
        self.update(sid, {"sessionUpdate": "tool_call", "toolCallId": "tc-1", "title": "fleet lab show", "kind": "execute", "status": "in_progress",
                          "content": [{"type": "content", "content": {"type": "text", "text": "$ fleet lab show"}}],
                          "locations": [{"path": "lab/lab.json", "line": 3}]})
        time.sleep(0.2)
        self.update(sid, {"sessionUpdate": "tool_call_update", "toolCallId": "tc-1", "status": "completed",
                          "content": [{"type": "content", "content": {"type": "text", "text": "The lab <holds> 2 skills"}}]})
        if "EDIT" in words:
            self.update(sid, {"sessionUpdate": "tool_call", "toolCallId": "tc-2", "title": "Edit notes.md", "kind": "edit", "status": "completed",
                              "content": [{"type": "diff", "path": "notes.md", "oldText": "old", "newText": "new"}], "rawInput": {"path": "notes.md"}})
            self.update(sid, {"sessionUpdate": "tool_call", "toolCallId": "tc-3", "title": "custom_tool", "kind": "other", "status": "pending",
                              "rawInput": {"q": "saturn"}})
            self.update(sid, {"sessionUpdate": "tool_call_update", "toolCallId": "tc-3", "status": "failed", "rawOutput": "no such tool"})
        said = ""
        if "ASK" in words:
            said = f"You answered {self.ask(sid, 'Remove the old renders')}. "
        reply = said + "The lab has what every job needs. **Nothing** to change today."
        steps = 300 if "SLOW" in words else 1
        for _ in range(steps):
            if self.cancelled.is_set():
                self.write({"jsonrpc": "2.0", "id": rid, "result": {"stopReason": "cancelled"}})
                return
            if steps > 1:
                time.sleep(0.1)
        for i in range(0, len(reply), 12):
            self.update(sid, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": reply[i:i + 12]}})
            time.sleep(0.02)
        self.write({"jsonrpc": "2.0", "id": rid, "result": {"stopReason": "end_turn"}})

    def run(self):
        for line in sys.stdin:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if self.log:
                with open(self.log, "a", encoding="utf-8") as f:
                    f.write(json.dumps(msg) + "\n")
            m, rid = msg.get("method"), msg.get("id")
            if m is None and rid in self.waits:
                box = self.waits.pop(rid)
                box["result"] = msg.get("result")
                box["done"].set()
            elif m == "initialize":
                self.write({"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": 1, "agentCapabilities": {"loadSession": True}}})
            elif m == "session/new":
                sid = f"stub-{len(self.sessions) + 1}"
                self.sessions[sid] = []
                self.write({"jsonrpc": "2.0", "id": rid, "result": {"sessionId": sid}})
            elif m == "session/load":
                sid = (msg.get("params") or {}).get("sessionId")
                if sid != "stub-gone":
                    self.update(sid, {"sessionUpdate": "user_message_chunk", "content": {"type": "text", "text": "An earlier question"}})
                    self.update(sid, {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "An earlier answer."}})
                    self.write({"jsonrpc": "2.0", "id": rid, "result": None})
                else:
                    self.write({"jsonrpc": "2.0", "id": rid, "error": {"code": -32002, "message": "no such session"}})
            elif m == "session/prompt":
                threading.Thread(target=self.prompt, args=(rid, msg.get("params") or {}), daemon=True).start()
            elif m == "session/cancel":
                self.cancelled.set()
            elif rid is not None:
                self.write({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"no method {m}"}})


def gateway(argv):
    service = HOME / "gateway-service"
    if argv[:1] == ["service-status"]:
        print(json.dumps({"available": True, "backend": "stub", "installed": service.is_dir(), "enabled": service.is_dir(),
                          "choice": None, "managed": False, "reason": None}))
        return 0
    if argv[:1] == ["install"]:
        if os.environ.get("HERMES_STUB_NO_INSTALL"):
            print("Scheduled Task install blocked", file=sys.stderr)
            return 1
        service.mkdir(parents=True, exist_ok=True)
        print("Gateway service installed")
        if "--start-now" not in argv:
            return 0
    if argv[:1] in (["install"], ["ensure"], ["start"]):
        if os.environ.get("HERMES_STUB_NO_START"):
            if argv[:1] == ["ensure"]:
                print(json.dumps({"state": "inaccessible", "reason_code": "conflict", "detail": "stub refuses", "endpoint": None}))
                return 7
            print("could not start", file=sys.stderr)
            return 1
        HOME.mkdir(parents=True, exist_ok=True)
        (HOME / "gateway_state.json").write_text(json.dumps({
            "pid": os.getpid(), "gateway_state": "running",
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}), encoding="utf-8")
        if argv[:1] == ["ensure"]:
            print(json.dumps({"state": "ready", "reason_code": None, "detail": None, "endpoint": None}))
        return 0
    print(f"hermes stub: no gateway {' '.join(argv)}", file=sys.stderr)
    return 2


def main(argv):
    if argv[:1] == ["gateway"]:
        return gateway(argv[1:])
    if argv[:2] == ["-p", "director"]:
        argv = argv[2:]
    if argv[:3] == ["profile", "show", "director"]:
        if not PROFILE.is_dir():
            print("no profile director", file=sys.stderr)
            return 1
        print(f"Name: director\nPath: {PROFILE}")
        return 0
    if argv[:2] == ["config", "get"] and len(argv) >= 3:
        return config_get(argv[2])
    if argv[:2] == ["acp", "--check"]:
        if os.environ.get("HERMES_STUB_NO_ACP"):
            print("ACP support is not installed: pip install 'hermes-agent[acp]'", file=sys.stderr)
            return 1
        print("ACP: OK")
        return 0
    if argv == ["acp"]:
        Agent().run()
        return 0
    if argv[:1] == ["chat"]:
        words = argv[argv.index("-q") + 1] if "-q" in argv else ""
        resumed = argv[argv.index("--resume") + 1] if "--resume" in argv else ""
        print(f"A whole answer to: {words.splitlines()[-1] if words else ''}" + (f" (resumed {resumed})" if resumed else ""))
        print(f"session_id: {resumed or 'stub-basic-1'}", file=sys.stderr)
        return 0
    if argv[:1] == ["cron"] and len(argv) == 3:
        return cron(argv[1], argv[2])
    print(f"hermes stub: no {' '.join(argv)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
