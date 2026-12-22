"""Unit tests for home/bin/fleet. Standard library only, so they run anywhere the
CLI runs (Linux, macOS and Windows, Python 3.9+):

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import argparse
import ast
import base64
import contextlib
import fnmatch
import http.client
import http.server
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "home" / "bin" / "fleet"
POSIX = os.name != "nt"


def load_cli():
    loader = importlib.machinery.SourceFileLoader("fleet_cli", str(CLI))
    spec = importlib.util.spec_from_loader("fleet_cli", loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules["fleet_cli"] = module  # dataclasses look the module up while it loads
    loader.exec_module(module)
    return module


fleet = load_cli()


def make_cfg(tmp: Path, *names, **node_kw) -> fleet.Config:
    nodes = {n: fleet.Node(name=n, host=n, **node_kw) for n in (names or ("vps1", "vps2", "vps3"))}
    return fleet.Config(path=tmp / "fleet.ini", remote_root=str(tmp / "nodes" / "{node}"),
                        results_dir=tmp / "results", secrets_dir=tmp / "secrets", ssh_key=tmp / "key",
                        connect_timeout=10, transport="local", nodes=nodes)


def healthy(**over) -> dict:
    st = {"reachable": True, "service": "active", "heartbeat_age_s": 3, "paused": False, "low_disk": False,
          "disk_free_gb": 80, "disk_free_pct": 70, "max_parallel": 1, "reboot_required": False,
          "queue": {"inbox": 0, "running": 0, "done": 0, "failed": 0, "unpulled": 0},
          "providers": [{"provider": "claude", "installed": True, "ok": True, "auth": "api-key",
                         "credential_age_days": 10}]}
    st.update(over)
    return st


def quietly(fn, *args, **kw):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = fn(*args, **kw)
    return rc, out.getvalue(), err.getvalue()


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()


class SessionsAndQueueTest(TempDirTest):
    INI = "[defaults]\ntransport = local\n[vps1]\nhost = vps1\nsessions = 1 ; start small\n[vps2]\nsessions = 9\n"

    def setUp(self):
        super().setUp()
        self.ini = self.tmp / "fleet.ini"
        self.ini.write_text(self.INI, encoding="utf-8")
        self.cfg = fleet.load_config(self.ini)
        self.asked = []
        self._remote = fleet.remote
        fleet.remote = self.remote
        self.answer = lambda node, cmd: (0, "{}", "")

    def tearDown(self):
        fleet.remote = self._remote
        super().tearDown()

    def remote(self, cfg, n, cmd, **kw):
        self.asked.append((n.name, cmd.split("fleet-worker", 1)[-1].strip("' ")))
        rc, out, err = self.answer(n.name, cmd)
        return subprocess.CompletedProcess([], rc, out.encode(), err.encode())

    def run_cmd(self, fn, **kw):
        return quietly(fn, self.cfg, argparse.Namespace(**dict({"json": False}, **kw)))

    def test_a_vps_makes_three_at_most(self):
        self.assertEqual(self.cfg.nodes["vps2"].sessions, 3)
        for bad in ("4", "0"):
            with self.assertRaises(fleet.FleetError):
                self.run_cmd(fleet.cmd_sessions, args=["vps1", bad])
        self.assertEqual(self.asked, [])

    def test_sessions_tells_the_vps_and_keeps_it_in_fleet_ini(self):
        self.answer = lambda node, cmd: (0, '{"node": "vps1", "sessions": 3, "running": 1}', "")
        rc, out, _ = self.run_cmd(fleet.cmd_sessions, args=["vps1", "3"])
        self.assertEqual((rc, self.asked), (0, [("vps1", "sessions 3")]))
        self.assertIn("vps1: makes up to 3 videos at the same time now", out)
        self.assertIn("sessions = 3\n[vps2]", self.ini.read_text(encoding="utf-8"))
        self.assertEqual(fleet.load_config(self.ini).nodes["vps1"].sessions, 3)

    def test_fleet_ini_says_only_what_the_vps_took(self):
        self.answer = lambda node, cmd: (1, "", "fleet-worker: unknown command 'sessions' (try: fleet-worker help)")
        rc, _, err = self.run_cmd(fleet.cmd_sessions, args=["vps1", "2"])
        self.assertEqual(rc, 1)
        self.assertIn("run fleet sync first", err)
        self.assertEqual(self.ini.read_text(encoding="utf-8"), self.INI)

    def test_sessions_shows_every_vps(self):
        rc, out, _ = self.run_cmd(fleet.cmd_sessions, args=[])
        self.assertEqual((rc, self.asked), (0, []))
        self.assertRegex(out, r"vps1 +1\n")
        self.assertRegex(out, r"vps2 +3\n")

    def test_queue_gives_the_order_and_says_what_is_not_waiting(self):
        self.answer = lambda node, cmd: (0, json.dumps({"node": "vps1", "missing": ["gone-1"], "order": [
            {"position": 1, "id": "b-2", "channel": "History", "title": "Rome"},
            {"position": 2, "id": "a-1", "channel": None, "title": None}]}), "")
        rc, out, err = self.run_cmd(fleet.cmd_queue, node="vps1", job_ids=["b-2,gone-1"])
        self.assertEqual((rc, self.asked), (1, [("vps1", "queue order b-2 gone-1")]))
        self.assertIn("  1. b-2  History | Rome\n  2. a-1", out)
        self.assertIn("gone-1 is not waiting there", err)
        with self.assertRaises(fleet.FleetError):
            self.run_cmd(fleet.cmd_queue, node="vps1", job_ids=["x; rm -rf /"])

    def test_queue_shows_the_waiting_jobs(self):
        self.answer = lambda node, cmd: (0, "[]", "")
        rc, out, _ = self.run_cmd(fleet.cmd_queue, node="vps1", job_ids=[])
        self.assertEqual((rc, self.asked, out), (0, [("vps1", "queue --json")], "vps1: no job is waiting\n"))

    def test_queue_says_which_waiting_job_is_a_question(self):
        self.answer = lambda node, cmd: (0, json.dumps([
            {"position": 1, "id": "q-1", "kind": "question", "channel": "History", "title": "Which fonts?"},
            {"position": 2, "id": "a-1", "kind": "video", "channel": "History", "title": "Rome"}]), "")
        rc, out, _ = self.run_cmd(fleet.cmd_queue, node="vps1", job_ids=[])
        self.assertEqual(rc, 0)  # a question takes a session and goes first, but it is no video
        self.assertIn("  1. q-1  [question] History | Which fonts?\n  2. a-1  History | Rome\n", out)


# --------------------------------------------------------------------------- jobs

class ValidateJobTest(unittest.TestCase):
    def ok(self, **job):
        return fleet.validate_job(dict({"prompt": "make a video"}, **job))

    def bad(self, pattern, **job):
        with self.assertRaisesRegex(fleet.FleetError, pattern):
            fleet.validate_job(dict({"prompt": "make a video"}, **job))

    def test_defaults(self):
        job = self.ok()
        self.assertEqual(job["provider"], "claude")
        self.assertEqual(job["channel"], "general")

    def test_prompt_required(self):
        for job in ({}, {"prompt": "   "}, {"prompt": 5}):
            with self.assertRaisesRegex(fleet.FleetError, "prompt"):
                fleet.validate_job(job)
        with self.assertRaisesRegex(fleet.FleetError, "JSON object"):
            fleet.validate_job(["not", "a", "dict"])

    def test_ids(self):
        self.ok(id="20261118-090000-space-a1b2c")
        for bad_id in ("../x", "a/b", " x", "-x", "x" * 129, "a b"):
            self.bad("invalid id", id=bad_id)

    def test_whole_number_ranges(self):
        self.ok(max_turns=1, timeout_minutes=1440, max_retries=0)
        self.ok(max_turns=10000, max_retries=5)
        for key, value in (("max_turns", 0), ("max_turns", 10001), ("max_turns", True), ("max_turns", "5"),
                           ("max_turns", 2.5), ("timeout_minutes", 0), ("timeout_minutes", 1441),
                           ("max_retries", -1), ("max_retries", 6)):
            self.bad(key, **{key: value})

    def test_budget(self):
        self.ok(max_budget_usd=2.5)
        self.ok(max_budget_usd=3)
        for v in (0, -1, "2"):
            self.bad("max_budget_usd", max_budget_usd=v)

    def test_model_effort_and_permission_mode(self):
        self.ok(model="claude-opus-5-5[1m]", effort="ultracode", permission_mode="acceptEdits")
        self.ok(model="sonnet", effort="low", permission_mode="dontAsk")
        self.bad("invalid model", model="x; rm -rf /")
        self.bad('"effort" must be one of high, low, max, medium, ultracode, xhigh', effort="turbo")
        self.bad("permission_mode", permission_mode="yolo")

    def test_text_fields(self):
        self.ok(title="t" * 200)
        self.bad("title", title="t" * 201)
        self.bad("title", title=7)
        self.bad("channel", channel="")
        self.bad("channel", channel="c" * 201)
        self.bad("invalid provider", provider="Claude Code")

    def test_template_and_tools(self):
        self.ok(template="space-facts", allowed_tools=["Bash", "Read"])
        self.ok(allowed_tools="Bash Read")
        self.bad("invalid template", template="../x")
        self.bad("allowed_tools", allowed_tools=["Bash", 3])

    def test_files(self):
        self.ok(files=[{"path": "brief/notes.md", "content": "hi"},
                       {"path": "img/a.png", "content": "aGk=", "encoding": "base64"}])
        for path in ("../evil", "a/../../b", "/etc/passwd", "\\\\server\\share", "C:/x", "c:x", ""):
            self.bad("unsafe or missing file path", files=[{"path": path, "content": "x"}])
        self.bad("unsafe or missing file path", files=["just a string"])
        self.bad("needs string", files=[{"path": "a.txt"}])
        self.bad("encoding", files=[{"path": "a.txt", "content": "x", "encoding": "hex"}])
        self.bad('"files" must be a list', files={"path": "a"})


class JobIdTest(unittest.TestCase):
    def test_readable_and_valid(self):
        jid = fleet.make_job_id("Space Facts!")
        self.assertRegex(jid, r"^\d{8}-\d{6}-space-facts-[a-z0-9]{5}$")
        self.assertTrue(fleet.ID_RE.match(jid))

    def test_odd_channels(self):
        self.assertRegex(fleet.make_job_id(""), r"-job-[a-z0-9]{5}$")
        self.assertRegex(fleet.make_job_id("!!!"), r"-job-[a-z0-9]{5}$")
        long_id = fleet.make_job_id("x" * 300)
        self.assertTrue(fleet.ID_RE.match(long_id))
        self.assertLessEqual(len(long_id), 64)

    def test_unique(self):
        self.assertEqual(len({fleet.make_job_id("c") for _ in range(200)}), 200)


class LoadJobsTest(TempDirTest):
    def args(self, *files, prompt=None, channel=None, provider=None):
        return argparse.Namespace(job_files=[str(f) for f in files], prompt=prompt, channel=channel, provider=provider)

    def test_prompt_file_and_bom(self):
        (self.tmp / "brief.md").write_text("Write episode 4", encoding="utf-8")
        job = self.tmp / "job.json"
        job.write_bytes(b"\xef\xbb\xbf" + json.dumps({"prompt_file": "brief.md", "channel": "Space"}).encode())
        (loaded,) = fleet.load_jobs(self.args(job))
        self.assertEqual(loaded["prompt"], "Write episode 4")
        self.assertNotIn("prompt_file", loaded)

    def test_wildcards_are_expanded(self):
        for name in ("b.json", "a.json"):
            (self.tmp / name).write_text(json.dumps({"prompt": name}), encoding="utf-8")
        loaded = fleet.load_jobs(self.args(self.tmp / "*.json"))
        self.assertEqual([j["prompt"] for j in loaded], ["a.json", "b.json"])
        with self.assertRaisesRegex(fleet.FleetError, "no file matches"):
            fleet.load_jobs(self.args(self.tmp / "none-*.json"))
        with mock.patch.dict(os.environ, {"HOME": str(self.tmp), "USERPROFILE": str(self.tmp)}):
            self.assertEqual(len(fleet.load_jobs(self.args("~/*.json"))), 2)

    def test_overrides_and_errors(self):
        (loaded,) = fleet.load_jobs(self.args(prompt="hi", channel="History"))
        self.assertEqual(loaded["channel"], "History")
        broken = self.tmp / "broken.json"
        broken.write_text("{nope", encoding="utf-8")
        with self.assertRaisesRegex(fleet.FleetError, "broken.json"):
            fleet.load_jobs(self.args(broken))
        with self.assertRaisesRegex(fleet.FleetError, "job files"):
            fleet.load_jobs(self.args())


# --------------------------------------------------------------------------- config

class ConfigTest(TempDirTest):
    def write(self, body: str) -> Path:
        p = self.tmp / "fleet.ini"
        p.write_text(body, encoding="utf-8")
        return p

    def test_load(self):
        cfg = fleet.load_config(self.write(
            "[defaults]\nresults_dir = ~/fleet-results ; comment\nconnect_timeout = 7\n"
            "[vps1]\nhost = vps1\npublic_ip = 203.0.113.10\nhostinger_account = account 1\n"
            "[vps2]\nproviders = claude, other\nsessions = 0\nenabled = no\n"))
        self.assertEqual(list(cfg.nodes), ["vps1", "vps2"])
        v1, v2 = cfg.nodes["vps1"], cfg.nodes["vps2"]
        self.assertEqual((v1.public_ip, v1.user, v1.port, v1.providers), ("203.0.113.10", "fleet", 22, ["claude"]))
        self.assertEqual((v2.host, v2.providers, v2.sessions, v2.enabled), ("vps2", ["claude", "other"], 1, False))
        self.assertEqual(cfg.results_dir, Path.home() / "fleet-results")
        self.assertEqual(cfg.connect_timeout, 7)
        self.assertEqual(cfg.remote_root, "/home/fleet/fleet")

    def test_example_inventory_loads(self):
        cfg = fleet.load_config(REPO / "home" / "fleet.ini.example")
        self.assertEqual(list(cfg.nodes), ["vps1", "vps2", "vps3", "vps4", "vps5"])
        self.assertTrue(all(n.providers == ["claude"] and n.enabled for n in cfg.nodes.values()))

    def test_errors(self):
        with self.assertRaisesRegex(fleet.FleetError, "fleet init"):
            fleet.load_config(self.tmp / "missing.ini")
        with self.assertRaisesRegex(fleet.FleetError, "lowercase hostname"):
            fleet.load_config(self.write("[VPS_1]\n"))
        with self.assertRaisesRegex(fleet.FleetError, r"bad value in \[vps1\]"):
            fleet.load_config(self.write("[vps1]\nport = twenty-two\n"))

    def test_transport_override(self):
        with mock.patch.dict(os.environ, {"FLEET_TRANSPORT": "local"}):
            self.assertEqual(fleet.load_config(self.write("[vps1]\n")).transport, "local")

    def test_resolve_targets(self):
        cfg = fleet.load_config(self.write("[vps1]\npublic_ip = 203.0.113.10\n[vps2]\nenabled = false\n"
                                           "[vps3]\npublic_ip = 203.0.113.12\n"))
        self.assertEqual([n.name for n in fleet.resolve_targets(cfg, None)], ["vps1", "vps3"])
        self.assertEqual([n.name for n in fleet.resolve_targets(cfg, "all", include_disabled=True)],
                         ["vps1", "vps2", "vps3"])
        for spec in ("vps3, vps2", ["vps3,vps2"], ["vps3", "vps2"], ["vps3,", "vps2", "vps3"]):  # PowerShell splits a,b
            self.assertEqual([n.name for n in fleet.resolve_targets(cfg, spec)], ["vps3", "vps2"], spec)
        with self.assertRaisesRegex(fleet.FleetError, "unknown node 'vps9'"):
            fleet.resolve_targets(cfg, "vps9")
        empty = fleet.load_config(self.write("[vps1]\nenabled = false\n"))
        with self.assertRaisesRegex(fleet.FleetError, "no enabled nodes"):
            fleet.resolve_targets(empty, "all")


# --------------------------------------------------------------------------- transport

class TransportTest(TempDirTest):
    def test_wrap_remote_uses_safe_characters(self):
        wrapped = fleet.wrap_remote("echo \"it's\" $HOME `id` \\ %PATH% ^& 'x'\nprintf 'é'\n")
        payload = re.search(r"printf %s (\S+) \|", wrapped).group(1)
        self.assertRegex(payload, r"^[A-Za-z0-9+/=]+$")
        self.assertNotRegex(wrapped.replace("printf %s", ""), r"['\"`\\%^]")

    @unittest.skipUnless(POSIX and shutil.which("bash") and shutil.which("base64"), "needs bash and base64")
    def test_wrap_remote_round_trip(self):
        script = "set -e\nx='a \"quoted\" $value'\necho \"$x\"\necho 'unicode: é ✓'\nexit 3\n"
        r = subprocess.run(["bash", "-c", fleet.wrap_remote(script)], capture_output=True)
        self.assertEqual(r.returncode, 3)
        self.assertEqual(r.stdout.decode("utf-8"), 'a "quoted" $value\nunicode: é ✓\n')

    def test_ssh_options(self):
        cfg = make_cfg(self.tmp, "vps1", port=2222)
        n = cfg.nodes["vps1"]
        with mock.patch.object(fleet, "HOME", self.tmp), mock.patch.object(fleet, "IS_WINDOWS", False):
            opts = fleet.ssh_options(cfg, n)
            self.assertIn("BatchMode=yes", opts)
            self.assertIn("StrictHostKeyChecking=accept-new", opts)
            self.assertEqual(opts[opts.index("-p") + 1], "2222")
            self.assertIn("ControlMaster=auto", opts)
            self.assertNotIn("-i", opts)
            cfg.ssh_key.write_text("key", encoding="utf-8")
            self.assertEqual(fleet.ssh_options(cfg, n)[-4:], ["-i", str(cfg.ssh_key), "-o", "IdentitiesOnly=yes"])
        with mock.patch.object(fleet, "HOME", self.tmp), mock.patch.object(fleet, "IS_WINDOWS", True):
            self.assertFalse(any("ControlMaster" in o for o in fleet.ssh_options(cfg, n)))

    def test_ssh_config_text(self):
        cfg = make_cfg(self.tmp, "vps1", "vps2")
        txt = fleet.ssh_config_text(cfg)
        self.assertIn("Host vps1\n  HostName vps1\n  User fleet\n  Port 22\n", txt)
        self.assertIn(f"IdentityFile {cfg.ssh_key.as_posix()}", txt)
        self.assertNotIn("\\", txt)

    def test_root_and_worker_paths(self):
        cfg = make_cfg(self.tmp, "vps1")
        self.assertEqual(fleet.root_of(cfg, cfg.nodes["vps1"]), str(self.tmp / "nodes" / "{node}").replace("{node}", "vps1"))
        cfg.remote_root = "/home/fleet/my fleet"
        self.assertEqual(fleet.worker(cfg, cfg.nodes["vps1"]), "'/home/fleet/my fleet/app/worker/fleet-worker'")


class TarDirTest(TempDirTest):
    def members(self) -> dict:
        with tarfile.open(fileobj=io.BytesIO(fleet.tar_dir(self.tmp)), mode="r:gz") as tf:
            return {m.name: (m, tf.extractfile(m).read() if m.isfile() else None) for m in tf.getmembers()}

    def test_packing_rules(self):
        (self.tmp / "worker").mkdir()
        (self.tmp / "worker" / "fleet-worker").write_bytes(b"#!/usr/bin/env bash\r\necho hi\r\n")
        (self.tmp / "install.sh").write_bytes(b"echo one\r\necho two\r\n")
        (self.tmp / "README.md").write_bytes(b"line\r\n")
        (self.tmp / "logo.bin").write_bytes(b"\x00\x01\r\n\x02")
        (self.tmp / "claude.env").write_text("ANTHROPIC_API_KEY=secret", encoding="utf-8")
        (self.tmp / "claude.env.example").write_text("ANTHROPIC_API_KEY=", encoding="utf-8")
        (self.tmp / "__pycache__").mkdir()
        (self.tmp / "__pycache__" / "x.pyc").write_bytes(b"\x00")
        (self.tmp / ".DS_Store").write_bytes(b"\x00")
        m = self.members()
        self.assertEqual(set(m), {"worker", "worker/fleet-worker", "install.sh", "README.md", "logo.bin",
                                  "claude.env.example"})
        self.assertTrue(m["worker"][0].isdir())
        self.assertEqual(m["worker/fleet-worker"][1], b"#!/usr/bin/env bash\necho hi\n")
        self.assertEqual(m["worker/fleet-worker"][0].mode, 0o755)
        self.assertEqual(m["install.sh"][0].mode, 0o755)
        self.assertEqual(m["README.md"][0].mode, 0o644)
        self.assertEqual(m["README.md"][1], b"line\n")
        self.assertEqual(m["logo.bin"][1], b"\x00\x01\r\n\x02")
        self.assertEqual(m["worker/fleet-worker"][0].uid, 0)

    def test_repo_vps_bundle(self):
        with tarfile.open(fileobj=io.BytesIO(fleet.tar_dir(REPO / "vps")), mode="r:gz") as tf:
            names = {m.name: m for m in tf.getmembers()}
        for must in ("bootstrap.sh", "lockdown.sh", "worker/fleet-worker", "providers/claude/run.sh",
                     "providers/claude/check.sh", "providers/claude/install.sh", "systemd/fleet-worker.service",
                     "skills/install.sh", "skills/skills.json"):
            self.assertIn(must, names)
        self.assertEqual(names["worker/fleet-worker"].mode, 0o755)
        self.assertEqual(names["skills/install.sh"].mode, 0o755)
        self.assertFalse([n for n in names if n.endswith(".env")])


# --------------------------------------------------------------------------- status & health

class LastJsonTest(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(fleet.last_json(b"Welcome to Ubuntu\n{\"a\": 1}\n\n"), {"a": 1})
        self.assertEqual(fleet.last_json(b"[1, 2]"), [1, 2])
        self.assertEqual(fleet.last_json(b"", []), [])
        self.assertEqual(fleet.last_json(b"{\"a\": 1}\ntrailing words", "dflt"), "dflt")
        with self.assertRaises(ValueError):
            fleet.last_json(b"no json here")

    def test_number(self):
        self.assertEqual(fleet.number("7", 0), 7.0)
        self.assertEqual(fleet.number(None, 5), 5)
        self.assertEqual(fleet.number("?", 2), 2)
        self.assertEqual(fleet.number(True, 1), 1)


class HealthTest(TempDirTest):
    args = argparse.Namespace(min_disk_pct=15, max_backlog=25)

    def problems(self, statuses: dict, **node_kw) -> dict:
        cfg = make_cfg(self.tmp, *statuses, **node_kw)

        def fake(_cfg, n):
            st = statuses[n.name]
            if isinstance(st, Exception):
                raise st
            return dict(st, node=n.name)
        with mock.patch.object(fleet, "fetch_status", side_effect=fake):
            return fleet.health_problems(cfg, self.args)

    def test_healthy_fleet(self):
        self.assertEqual(self.problems({"vps1": healthy(), "vps2": healthy(service="unknown")}), {})

    def test_each_problem(self):
        claude = healthy()["providers"][0]
        p = self.problems({
            "vps1": {"reachable": False, "error": "ssh: connect to host vps1 port 22: Connection timed out"},
            "vps2": healthy(service="failed"),
            "vps3": healthy(heartbeat_age_s=900, paused=True),
            "vps4": healthy(heartbeat_age_s=-1, low_disk=True, disk_free_gb=2, disk_free_pct=2),
            "vps5": healthy(disk_free_pct=9, reboot_required=True,
                            queue=dict(healthy()["queue"], inbox=30)),
            "vps6": healthy(providers=[]),
            "vps7": healthy(providers=[dict(claude, ok=False, error="no credentials")]),
            "vps8": healthy(providers=[dict(claude, auth="oauth-token", credential_age_days=340)]),
            "vps9": healthy(providers=[dict(claude, auth="api-key", credential_age_days=400)]),
            "vps10": RuntimeError("boom"),
        })
        self.assertIn("unreachable (ssh: connect", p["vps1:unreachable"])
        self.assertEqual(p["vps2:service"], "vps2: fleet-worker service is failed (fleet restart vps2)")
        self.assertIn("no heartbeat for 900s", p["vps3:heartbeat"])
        self.assertIn("fleet resume vps3", p["vps3:paused"])
        self.assertIn("no heartbeat yet", p["vps4:heartbeat"])
        self.assertIn("new jobs are on hold", p["vps4:disk"])
        self.assertIn("disk-full runbook", p["vps5:disk"])
        self.assertNotIn("on hold", p["vps5:disk"])
        self.assertIn("30 jobs waiting", p["vps5:backlog"])
        self.assertIn("fleet reboot vps5", p["vps5:reboot"])
        self.assertIn("fleet provider install claude vps6", p["vps6:provider:claude"])
        self.assertEqual(p["vps7:provider:claude"], "vps7: claude not ok: no credentials")
        self.assertIn("340 days ago", p["vps8:token-age:claude"])
        self.assertIn("rotate-credentials runbook", p["vps8:token-age:claude"])
        self.assertIn("health check crashed: boom", p["vps10:check"])
        self.assertFalse([k for k in p if k.startswith("vps9:")])
        self.assertFalse([k for k in p if k.startswith("vps1:") and k != "vps1:unreachable"])

    def test_odd_numbers_do_not_crash(self):
        p = self.problems({"vps1": healthy(disk_free_pct=None, heartbeat_age_s="soon",
                                           queue=dict(healthy()["queue"], inbox="?"))})
        self.assertEqual(p, {})

    def test_changes_only(self):
        cfg = make_cfg(self.tmp, "vps1")
        a = argparse.Namespace(changes_only=True, quiet=False, remind_hours=6.0, min_disk_pct=15, max_backlog=25)
        state = {"st": healthy(paused=True)}
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(state["st"], node=n.name)), \
                mock.patch.object(fleet, "STATE_DIR", self.tmp / "state"):
            rc, out, _ = quietly(fleet.cmd_health, cfg, a)
            self.assertEqual(rc, 0)
            self.assertIn("NEW  vps1: paused", out)
            self.assertEqual(quietly(fleet.cmd_health, cfg, a)[1], "")
            state["st"] = healthy()
            self.assertIn("OK   vps1: paused", quietly(fleet.cmd_health, cfg, a)[1])
            self.assertEqual(quietly(fleet.cmd_health, cfg, a)[1], "")
            a.changes_only = False
            self.assertEqual(quietly(fleet.cmd_health, cfg, a)[:2], (0, "Fleet health: all 1 nodes OK\n"))
            state["st"] = healthy(service="failed")
            rc, out, _ = quietly(fleet.cmd_health, cfg, a)
            self.assertEqual(rc, 2)
            self.assertIn("1 problem(s)", out)


class ReadinessAndDispatchTest(TempDirTest):
    def test_node_readiness(self):
        claude = healthy()["providers"][0]
        cases = [
            ({"reachable": False}, "unreachable"),
            (healthy(service="inactive"), "its worker service is inactive"),
            (healthy(paused=True), "paused"),
            (healthy(low_disk=True), "low on disk"),
            (healthy(providers=[]), "claude is not installed"),
            (healthy(providers=[dict(claude, ok=False, error="no credentials")]), "claude is not ok (no credentials)"),
            (healthy(), None),
            (healthy(service="unknown"), None),
        ]
        for st, want in cases:
            self.assertEqual(fleet.node_readiness(st, "claude"), want)
        self.assertEqual(fleet.node_readiness(None, "claude"), "unreachable")

    def dispatch(self, statuses: dict, jobs: list, spec: str = "auto", dry_run: bool = False):
        cfg = make_cfg(self.tmp, *statuses)
        uploaded = []
        fake_status = mock.patch.object(fleet, "fetch_status",
                                        side_effect=lambda c, n: dict(statuses[n.name], node=n.name))
        fake_upload = mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: uploaded.append((n.name, j)))
        with fake_status as fs, fake_upload:
            rc, out, err = quietly(fleet.dispatch_jobs, cfg, [fleet.validate_job(j) for j in jobs], spec, dry_run, False)
            if dry_run:
                fs.assert_not_called()
        return rc, uploaded, out, err

    def test_auto_picks_least_busy_ready_node(self):
        busy = dict(healthy()["queue"], inbox=3)
        rc, up, out, _ = self.dispatch({"vps1": healthy(queue=busy), "vps2": healthy(paused=True),
                                        "vps3": healthy(max_parallel=2, queue=dict(busy, inbox=1))},
                                       [{"prompt": "a"}, {"prompt": "b"}, {"prompt": "c"}])
        self.assertEqual(rc, 0)
        self.assertEqual([n for n, _ in up], ["vps3", "vps3", "vps3"])
        self.assertIn("queued ", out)
        self.assertTrue(all(j["node"] == "vps3" and j["submitted_at"] for _, j in up))

    def test_auto_refuses_when_nothing_is_ready(self):
        rc, up, _, err = self.dispatch({"vps1": healthy(low_disk=True), "vps2": {"reachable": False}},
                                       [{"prompt": "a", "channel": "Space"}])
        self.assertEqual((rc, up), (1, []))
        self.assertIn("no VPS can take a claude job right now (vps1 low on disk; vps2 unreachable)", err)

    def test_explicit_node_queues_with_a_warning(self):
        rc, up, _, err = self.dispatch({"vps1": healthy(paused=True), "vps2": healthy()},
                                       [{"prompt": "a", "id": "fixed-id"}], spec="vps1")
        self.assertEqual(rc, 0)
        self.assertEqual([(n, j["id"]) for n, j in up], [("vps1", "fixed-id")])
        self.assertIn("warning: vps1: paused; fixed-id waits in its queue", err)

    def test_all_makes_one_copy_per_reachable_node(self):
        rc, up, _, err = self.dispatch({"vps1": healthy(), "vps2": healthy(), "vps3": {"reachable": False}},
                                       [{"prompt": "a", "id": "batch"}], spec="all")
        self.assertEqual(rc, 1)
        self.assertEqual(sorted(j["id"] for _, j in up), ["batch-vps1", "batch-vps2"])
        self.assertIn("vps3 is unreachable", err)

    def test_unknown_provider_and_dry_run(self):
        rc, up, _, err = self.dispatch({"vps1": healthy()}, [{"prompt": "a", "provider": "other"}])
        self.assertEqual((rc, up), (1, []))
        self.assertIn("offers provider 'other'", err)
        rc, up, out, _ = self.dispatch({"vps1": healthy(), "vps2": healthy()}, [{"prompt": "a"}], dry_run=True)
        self.assertEqual((rc, up), (0, []))
        self.assertEqual(json.loads(out)["node"], "vps1")


class UsageLimitTest(TempDirTest):
    """A VPS whose account hit its usage limit reports a `limit` hold in its status."""

    @staticmethod
    def limited(hours_left: float, hours_total: float = None, **over) -> dict:
        now = __import__("time").time()
        total = hours_left if hours_total is None else hours_total
        lim = {"provider": "claude", "kind": "five_hour", "message": "You've hit your session limit",
               "since": int(now - (total - hours_left) * 3600), "until": int(now + hours_left * 3600)}
        return healthy(limit=lim, on_hold="usage limit (claude) until later", **over)

    def test_active_limit_and_time(self):
        self.assertTrue(fleet.active_limit(self.limited(1)))
        self.assertEqual(fleet.active_limit(self.limited(-1)), {})
        self.assertEqual(fleet.active_limit(healthy()), {})
        self.assertEqual(fleet.active_limit(healthy(limit=None)), {})
        self.assertEqual(fleet.active_limit(None), {})
        now = __import__("time").time()
        self.assertRegex(fleet.short_time(now + 60), r"^\d\d:\d\d$")
        self.assertRegex(fleet.short_time(now + 3 * 86400), r"^[A-Z][a-z]{2} \d\d [A-Z][a-z]{2} \d\d:\d\d$")

    def test_readiness(self):
        self.assertRegex(fleet.node_readiness(self.limited(2), "claude"), r"^at its usage limit until ")
        self.assertIsNone(fleet.node_readiness(self.limited(-0.1), "claude"))
        # a paused node reports the pause first
        self.assertEqual(fleet.node_readiness(self.limited(2, paused=True), "claude"), "paused")

    def test_only_long_holds_are_health_problems(self):
        cfg = make_cfg(self.tmp, "vps1", "vps2")
        statuses = {"vps1": self.limited(4), "vps2": self.limited(3, hours_total=7 * 24)}
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(statuses[n.name], node=n.name)):
            p = fleet.health_problems(cfg, argparse.Namespace(min_disk_pct=15, max_backlog=25))
        self.assertEqual(list(p), ["vps2:limit"])
        self.assertIn("vps2: claude usage limit reached (You've hit your session limit)", p["vps2:limit"])
        self.assertIn("continues by itself", p["vps2:limit"])

    def dispatch(self, statuses):
        cfg = make_cfg(self.tmp, *statuses)
        uploaded = []
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(statuses[n.name], node=n.name)), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: uploaded.append(n.name)):
            rc, _, err = quietly(fleet.dispatch_jobs, cfg, [fleet.validate_job({"prompt": "x"})], "auto", False, False)
        return rc, uploaded, err

    def test_dispatch_prefers_ready_nodes(self):
        rc, up, _ = self.dispatch({"vps1": self.limited(2), "vps2": healthy(queue=dict(healthy()["queue"], inbox=9))})
        self.assertEqual((rc, up), (0, ["vps2"]))

    def test_dispatch_when_every_account_is_limited(self):
        rc, up, err = self.dispatch({"vps1": self.limited(3), "vps2": self.limited(1), "vps3": healthy(paused=True)})
        self.assertEqual((rc, up), (0, ["vps2"]))
        self.assertIn("warning: vps2: at its usage limit until", err)


# --------------------------------------------------------------------------- channels and handover

class ChannelTest(TempDirTest):
    """Each VPS makes videos for its own channels (`channels` in fleet.ini)."""

    def cfg(self, **channels):
        cfg = make_cfg(self.tmp, *channels)
        for name, ch in channels.items():
            cfg.nodes[name].channels = ch
        return cfg

    def dispatch(self, cfg, statuses, jobs, spec="auto"):
        uploaded = []
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(statuses[n.name], node=n.name)), \
                mock.patch.object(fleet, "upload_job",
                                  side_effect=lambda c, n, j, first=False: uploaded.append((n.name, j["channel"]))):
            rc, _, err = quietly(fleet.dispatch_jobs, cfg, [fleet.validate_job(j) for j in jobs], spec, False, False)
        return rc, uploaded, err

    def test_names_match_loosely(self):
        key = fleet.channel_key
        self.assertEqual({key("Space Facts"), key("space-facts"), key(" SPACE_FACTS "), key("space  facts!")},
                         {"space-facts"})
        self.assertEqual(key("قناة الفضاء"), "قناة-الفضاء")
        self.assertNotEqual(key("Space Facts"), key("Space Fact"))
        self.assertEqual(key("!!!"), "!!!")

    def test_channel_home(self):
        cfg = self.cfg(vps1="Space Facts", vps2="History, all", vps3="")
        pool = list(cfg.nodes.values())

        def home(nodes, ch):
            found, dedicated = fleet.channel_home(nodes, ch)
            return [n.name for n in found], dedicated
        self.assertEqual(home(pool, "space-facts"), (["vps1"], True))
        self.assertEqual(home(pool, "HISTORY"), (["vps2"], True))
        self.assertEqual(home(pool, "Cooking"), (["vps2"], False))
        self.assertEqual(home(pool[:1], "Cooking"), ([], False))
        self.assertTrue(fleet.serves(cfg.nodes["vps2"], "Cooking"))
        self.assertFalse(fleet.serves(cfg.nodes["vps3"], "Cooking"))
        self.assertEqual(fleet.dedicated_channels(cfg.nodes["vps2"]), ["History"])

    def test_inventory(self):
        p = self.tmp / "fleet.ini"
        p.write_text("[vps1]\nchannels = Space Facts, History ; two\n[vps2]\nchannels =\n[vps3]\n", encoding="utf-8")
        cfg = fleet.load_config(p)
        self.assertEqual(fleet.channel_names(cfg.nodes["vps1"]), ["Space Facts", "History"])
        self.assertEqual(fleet.channel_names(cfg.nodes["vps2"]), [])
        self.assertEqual(fleet.channel_names(cfg.nodes["vps3"]), ["all"])  # inventories from before channels
        example = fleet.load_config(REPO / "home" / "fleet.ini.example")
        self.assertTrue(all(n.channels == "" for n in example.nodes.values()))

    def test_jobs_stay_on_their_channels_vps(self):
        cfg = self.cfg(vps1="Space Facts", vps2="History", vps3="all")
        statuses = {"vps1": UsageLimitTest.limited(30), "vps2": healthy(paused=True), "vps3": healthy()}
        rc, up, err = self.dispatch(cfg, statuses, [{"prompt": "a", "channel": "Space Facts"},
                                                    {"prompt": "b", "channel": "history"},
                                                    {"prompt": "c", "channel": "Cooking"}])
        self.assertEqual(rc, 0)
        self.assertEqual(up, [("vps1", "Space Facts"), ("vps2", "history"), ("vps3", "Cooking")])
        self.assertIn("warning: vps1: at its usage limit until", err)
        self.assertIn("waits in its queue until the limit resets", err)
        self.assertIn("warning: vps2: paused", err)

    def test_several_vps_for_one_channel(self):
        cfg = self.cfg(vps1="Space Facts", vps2="space facts", vps3="all")
        busy = dict(healthy()["queue"], inbox=2)
        jobs = [{"prompt": p, "channel": "Space Facts"} for p in "abc"]
        rc, up, _ = self.dispatch(cfg, {"vps1": healthy(queue=busy), "vps2": healthy(), "vps3": healthy()}, jobs)
        self.assertEqual((rc, [n for n, _ in up]), (0, ["vps2", "vps2", "vps1"]))
        limited = {"vps1": UsageLimitTest.limited(1), "vps2": UsageLimitTest.limited(2), "vps3": healthy()}
        rc, up, _ = self.dispatch(cfg, limited, jobs[:1])
        self.assertEqual((rc, up), (0, [("vps1", "Space Facts")]))  # never the idle vps3

    def test_no_vps_for_the_channel(self):
        cfg = self.cfg(vps1="Space Facts", vps2="")
        rc, up, err = self.dispatch(cfg, {"vps1": healthy(), "vps2": healthy()}, [{"prompt": "a", "channel": "Cooking"}])
        self.assertEqual((rc, up), (1, []))
        self.assertIn("no VPS makes videos for channel 'Cooking'", err)
        self.assertIn("--to", err)

    def test_unreachable_channel_vps_is_an_error(self):
        cfg = self.cfg(vps1="Space Facts", vps2="all")
        rc, up, err = self.dispatch(cfg, {"vps1": {"reachable": False}, "vps2": healthy()},
                                    [{"prompt": "a", "channel": "Space Facts"}])
        self.assertEqual((rc, up), (1, []))
        self.assertIn("channel 'Space Facts' is made on vps1, and no VPS can take", err)

    def test_broken_provider_on_the_channels_vps(self):
        # Such a job would fail rather than wait, so auto dispatch refuses it.
        cfg = self.cfg(vps1="Space Facts", vps2="all")
        broken = healthy(providers=[{"provider": "claude", "installed": True, "ok": False,
                                     "error": "no credentials"}])
        statuses = {"vps1": broken, "vps2": healthy()}
        job = [{"prompt": "a", "channel": "Space Facts"}]
        rc, up, err = self.dispatch(cfg, statuses, job)
        self.assertEqual((rc, up), (1, []))
        self.assertIn("channel 'Space Facts' is made on vps1, and no VPS can take a claude job right now "
                      "(vps1 claude is not ok (no credentials))", err)
        rc, up, err = self.dispatch(cfg, statuses, job, spec="vps1")  # named: it goes, with a warning
        self.assertEqual((rc, up), (0, [("vps1", "Space Facts")]))
        self.assertIn("fails if that is not fixed before it starts", err)

    def test_named_vps_gets_a_note(self):
        cfg = self.cfg(vps1="Space Facts", vps2="History")
        statuses = {"vps1": healthy(), "vps2": healthy()}
        rc, up, err = self.dispatch(cfg, statuses, [{"prompt": "a", "channel": "Space Facts"}], spec="vps2")
        self.assertEqual((rc, up), (0, [("vps2", "Space Facts")]))
        self.assertIn("note: vps2 does not make videos for channel 'Space Facts'", err)
        rc, up, err = self.dispatch(cfg, statuses, [{"prompt": "a", "channel": "Space Facts"}], spec="vps1")
        self.assertNotIn("note:", err)

    def test_provider_on_the_channels_vps(self):
        cfg = self.cfg(vps1="Space Facts", vps2="all")
        cfg.nodes["vps2"].providers = ["claude", "other"]
        rc, up, err = self.dispatch(cfg, {"vps1": healthy(), "vps2": healthy()},
                                    [{"prompt": "a", "channel": "Space Facts", "provider": "other"}])
        self.assertEqual((rc, up), (1, []))
        self.assertIn("channel 'Space Facts' is made on vps1, which does not offer provider 'other'", err)

    def test_health_points_to_handover_for_a_channels_vps(self):
        cfg = self.cfg(vps1="Space Facts", vps2="all")
        week = 7 * 24
        statuses = {"vps1": UsageLimitTest.limited(3, hours_total=week),
                    "vps2": UsageLimitTest.limited(3, hours_total=week, stuck_handovers=2)}
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(statuses[n.name], node=n.name)):
            p = fleet.health_problems(cfg, argparse.Namespace(min_disk_pct=15, max_backlog=25))
        self.assertIn("(new Space Facts jobs wait there too, unless you move them with fleet handover or move its "
                      "work from the next video on with fleet relay vps1 to another VPS)", p["vps1:limit"])
        self.assertFalse([m for m in p.values() if re.search(r"[<>`]", m)])  # plain text for every chat app
        self.assertIn("fleet dispatch sends new jobs to other VPSs meanwhile", p["vps2:limit"])
        self.assertIn("2 job(s) stopped halfway through a handover", p["vps2:handover"])
        self.assertNotIn("vps1:handover", p)


# --------------------------------------------------------------------------- subjects

class SubjectTest(TempDirTest):
    """Any subject for any VPS, in the owner's own words, changed whenever they like (`fleet subject`)."""

    INI = ("; my fleet\n[defaults]\nhost_user = fleet\n\n[vps1]  # the first one\npublic_ip = 203.0.113.10\n"
           "channels =   ; one channel per VPS\nsessions = 1\n\n# the second\n[vps2]\npublic_ip = 203.0.113.11\n"
           "channels = Space Facts\n\n[vps3]\nenabled = false\n")

    def setUp(self):
        super().setUp()
        self.ini = self.tmp / "fleet.ini"
        fleet.write_file(self.ini, self.INI)
        self.cfg = self.load()
        for name in ("ssh", "remote"):  # a subject is a matter of this computer: no VPS is asked
            if hasattr(fleet, name):
                p = mock.patch.object(fleet, name, side_effect=AssertionError("a VPS was asked"))
                p.start()
                self.addCleanup(p.stop)

    def load(self):
        cfg = fleet.load_config(self.ini)
        cfg.results_dir, cfg.secrets_dir, cfg.transport = self.tmp / "results", self.tmp / "secrets", "local"
        return cfg

    def subject(self, *argv) -> str:
        rc, out, _ = quietly(fleet.cmd_subject, self.cfg, fleet.parse_cli(["subject", *argv]))
        self.assertEqual(rc, 0)
        return out

    def dispatch(self, jobs, spec="auto") -> tuple:
        up = []
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: healthy(node=n.name)), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: up.append((n.name, j))):
            rc, _, err = quietly(fleet.dispatch_jobs, self.cfg, jobs, spec, False, False)
        return rc, up, err

    def test_a_subject_is_text_that_fleet_ini_can_hold(self):
        for typed, kept in (("Deep sea creatures", "Deep sea creatures"), ("  Deep\n sea ", "Deep sea"),
                            ('"Deep sea"', "Deep sea"), ("\u201cDeep sea\u201d", "Deep sea"),
                            ('the "strange" ones', 'the "strange" ones'), ("Top 10 #shorts ; bests", "Top 10 shorts, bests"),
                            ("C# tutorials; for all", "C# tutorials; for all"), ("100% true = false [x]", "100% true = false [x]"),
                            ("", ""), ("###", "")):
            self.assertEqual(fleet.subject_text(typed), kept, typed)
            if kept:
                fleet.ini_set(self.ini, "vps1", {"subject": kept})
                self.assertEqual(self.load().nodes["vps1"].subject, kept, typed)
        for bad, why in (("x" * 201, "201 characters; 200 at most"), ("?!", "is not a subject")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                fleet.subject_text(bad)

    def test_only_its_line_changes_in_fleet_ini(self):
        self.subject("vps1", "Deep", "sea", "creatures")
        want = self.INI.replace("sessions = 1\n", "sessions = 1\nsubject = Deep sea creatures\n")
        self.assertEqual(self.ini.read_text(encoding="utf-8"), want)
        self.assertEqual((self.tmp / "fleet.ini.bak").read_text(encoding="utf-8"), self.INI)
        self.subject("vps1", "Old cars")
        self.assertEqual(self.ini.read_text(encoding="utf-8"), want.replace("Deep sea creatures", "Old cars"))
        self.subject("vps1", "--clear")
        self.assertEqual(self.ini.read_text(encoding="utf-8"), want.replace("subject = Deep sea creatures", "subject ="))
        # Notepad's line endings and mark stay, a value over several lines goes as a whole
        self.ini.write_bytes(b"\xef\xbb\xbf" + b"[vps1]\r\nSubject = one\r\n  two\r\npublic_ip = 203.0.113.10\r\n")
        self.cfg = self.load()
        self.assertEqual(self.cfg.nodes["vps1"].subject, "one two")
        self.subject("vps1", "caf\u00e9")
        self.assertEqual(self.ini.read_bytes(), "\ufeff[vps1]\r\nsubject = caf\u00e9\r\npublic_ip = 203.0.113.10\r\n".encode("utf-8"))

    def test_any_language_and_any_editor(self):
        for text_, enc in (("L'oc\u00e9an et les \u00e9paves", "cp1252"), ("\u0642\u0635\u0635 \u062a\u0627\u0631\u064a\u062e\u064a\u0629", "utf-16"),
                           ("\u6df1\u6d77", "utf-8-sig"), ("Histoires vraies", "utf-8")):
            self.ini.write_bytes(f"[vps1]\nsubject = {text_}\n".encode(enc))
            with mock.patch.object(fleet.locale, "getpreferredencoding", return_value="cp1252"):
                self.cfg = self.load()
                self.assertEqual(self.cfg.nodes["vps1"].subject, text_)
                self.subject("vps1", text_ + " 2")  # and it is saved again without harm
                self.assertEqual(self.load().nodes["vps1"].subject, text_ + " 2")
        for bad, why in (("[vps1]\nsubject = a\n[vps1]\n", "cannot be read: .*vps1.*already exists"),
                         ("subject = a\n", "cannot be read: .*no section headers")):
            self.ini.write_text(bad, encoding="utf-8")
            with self.assertRaisesRegex(fleet.FleetError, why):
                fleet.load_config(self.ini)

    def test_the_command(self):
        self.assertRegex(self.subject(), r"vps1 +not set: what each job says +- +none yet\nvps2 +not set: what each job says +"
                                         r"- +Space Facts\nvps3 \(off\)")
        self.assertIn("no subject of its own", self.subject("vps1"))
        out = self.subject("vps1", "Deep sea creatures")
        self.assertIn("vps1 makes videos about: Deep sea creatures\nIts channel goes by the VPS's name, vps1", out)
        self.assertNotIn("It counts from the next video", out)  # nothing was planned before
        self.assertIn("It counts from the next video sent there", self.subject("vps1", "Old cars"))
        self.assertIn("(as before)", self.subject("vps1", "Old cars"))
        self.assertEqual(self.subject("vps1"), "vps1: Old cars\n")
        self.assertIn("vps3 is switched off in fleet.ini", self.subject("vps3", "Cats"))
        self.assertIn("Its channel: Space Facts", self.subject("vps2", "Black holes"))
        rows = json.loads(self.subject("--json"))
        self.assertEqual([(r["node"], r["subject"], r["channels"]) for r in rows],
                         [("vps1", "Old cars", ["vps1"]), ("vps2", "Black holes", ["Space Facts"]),
                          ("vps3", "Cats", ["vps3", "all"])])
        self.assertIn("vps2 has no subject of its own now", self.subject("vps2", "none"))
        out = self.subject("vps1", "--channel", "My channel")
        self.assertIn("Its channel: My channel", out)
        self.assertEqual((self.cfg.nodes["vps1"].channels, self.cfg.nodes["vps1"].subject), ("My channel", "Old cars"))
        for argv, why in ((["vps9", "Cats"], "unknown node 'vps9'"), (["vps1", "Cats", "--clear"], "give no other one"),
                          (["--clear"], "name the VPS"), (["vps1,vps2", "Cats"], "exactly one")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                fleet.cmd_subject(self.cfg, fleet.parse_cli(["subject", *argv]))

    def test_a_job_goes_to_the_vps_with_its_subject(self):
        self.subject("vps1", "Deep sea creatures")
        rc, up, _ = self.dispatch([fleet.validate_job({"prompt": "Make a video", "channel": "vps1"})])
        self.assertEqual((rc, up[0][0], up[0][1]["channel"], up[0][1]["subject"]), (0, "vps1", "vps1", "Deep sea creatures"))
        # a job that names no channel, sent to VPSs by name: each one's own channel and subject
        a = fleet.parse_cli(["dispatch", "--prompt", "Make a video", "--to", "all"])
        rc, up, _ = self.dispatch(fleet.load_jobs(a), "all")
        self.assertEqual({n: (j["channel"], j.get("subject")) for n, j in up},
                         {"vps1": ("vps1", "Deep sea creatures"), "vps2": ("Space Facts", None)})
        self.assertEqual(rc, 0)
        self.assertFalse(any("channel_open" in j for _, j in up))
        rc, up, err = self.dispatch(fleet.load_jobs(fleet.parse_cli(["dispatch", "--prompt", "Make a video"])))
        self.assertEqual((rc, up), (1, []))
        self.assertIn("the job names no channel, so say which VPS makes it: --to vps1", err)
        # the job's own subject wins, and the channel's file wins over fleet.ini
        rc, up, _ = self.dispatch([fleet.validate_job({"prompt": "x", "channel": "vps1", "subject": "Whales"})])
        self.assertEqual(up[0][1]["subject"], "Whales")
        fleet.channels_dir(self.cfg).mkdir(parents=True)
        (fleet.channels_dir(self.cfg) / "space-facts.json").write_text('{"subject": "Planets"}', encoding="utf-8")
        self.assertEqual(fleet.channel_subject(self.cfg, "Space Facts"), "Planets")

    def test_a_bad_job_stops_the_others_before_any_is_sent(self):
        lab = fleet.load_lab(self.cfg)
        lab["harness"]["all"] = {"model": "opus"}
        jobs = [fleet.validate_job({"prompt": "a", "channel": "Space Facts"}), {"prompt": "", "channel": "Space Facts", "provider": "claude"}]
        up = []
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: healthy(node=n.name)), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: up.append(n.name)), \
                self.assertRaises(fleet.FleetError):
            fleet.dispatch_jobs(self.cfg, jobs, "auto", False, False)
        self.assertEqual(up, [])

    def test_the_plan_follows_and_nothing_is_deleted(self):
        self.subject("vps1", "Deep sea creatures")
        day = (fleet.datetime.now() + fleet.timedelta(days=2)).strftime("%Y-%m-%d")
        rc, out, _ = quietly(fleet.cmd_plan, self.cfg, fleet.parse_cli(
            ["plan", "add", "--channel", "vps1", "--day", day, "--title", "The giant squid", "--brief", "Its eyes."]))
        self.assertEqual(rc, 0)
        item = fleet.load_plan(self.cfg)["items"][0]
        self.assertEqual(item["subject"], "Deep sea creatures")
        job = fleet.plan_job(self.cfg, item)
        self.assertEqual(job["subject"], "Deep sea creatures")
        self.assertIn("The channel is about: Deep sea creatures", job["files"][0]["content"])
        slots = json.loads(quietly(fleet.cmd_plan, self.cfg, fleet.parse_cli(["plan", "slots", "--week", "next", "--json"]))[1])
        self.assertEqual({(x["channel"], x["subject"]) for x in slots}, {("vps1", "Deep sea creatures"), ("Space Facts", "")})
        out = self.subject("vps1", "Old cars")
        self.assertIn("The week plan still has 1 topic(s) from before: 1. To drop them: fleet plan reject 1", out)
        self.assertEqual(len(fleet.load_plan(self.cfg)["items"]), 1)  # the owner drops it, not the fleet
        shown = quietly(fleet.cmd_plan, self.cfg, fleet.parse_cli(["plan", "show", "--week", "all"]))[1]
        self.assertIn("(planned for the subject before: Deep sea creatures)", shown)
        self.assertEqual(fleet.plan_job(self.cfg, fleet.load_plan(self.cfg)["items"][0])["subject"], "Deep sea creatures")

    def test_a_channel_file_can_use_it(self):
        self.subject("vps1", "Deep sea creatures")
        fleet.channels_dir(self.cfg).mkdir(parents=True)
        (fleet.channels_dir(self.cfg) / "vps1.json").write_text(json.dumps(
            {"prompt": "A video about {title}, on {subject}.", "plan": {"ideas": "wrecks"}}), encoding="utf-8")
        job = fleet.topic_job(self.cfg, "vps1", "Squid", "", "2026-12-24")
        self.assertIn("on Deep sea creatures.", job["prompt"])
        self.assertIn("still has topic ideas from before for vps1", self.subject("vps1", "Old cars"))

    def test_trend_words_follow_the_subject(self):
        words = lambda: fleet.trend_watch(self.cfg, fleet.load_trends(self.cfg), "vps1")["words"]  # noqa: E731
        self.subject("vps1", "Deep sea creatures, wrecks and the strange ones nobody has ever seen")
        self.assertEqual(words(), ["Deep sea creatures", "wrecks"])
        watch = lambda *w: quietly(fleet.cmd_trends, self.cfg, fleet.parse_cli(["trends", "watch", "vps1", *w]))[1]  # noqa: E731
        self.assertIn("looking for squid | whale fall", watch("--words", "squid, whale fall"))
        d = fleet.load_trends(self.cfg)
        d["finds"]["vps1"] = [{"id": "yt:1", "title": "t", "vph": 5, "views": 5, "hours": 1, "by": "b", "url": "u",
                               "for": "Deep sea creatures, wrecks and the strange ones nobody has ever seen"}]
        fleet.save_trends(self.cfg, d)
        finds = lambda: fleet.studio_trends(self.cfg)["trends"]["channels"][1]["finds"]  # noqa: E731
        self.assertEqual(len(finds()), 1)
        self.assertIn("looks for Old cars for vps1", self.subject("vps1", "Old cars"))
        self.assertEqual((words(), finds()), (["Old cars"], []))  # the words and finds were for the subject before
        self.subject("vps1", "Deep sea creatures, wrecks and the strange ones nobody has ever seen")
        self.assertEqual((words(), len(finds())), (["squid", "whale fall"], 1))
        for about, found in (("Animals doing sports", ["Animals doing sports"]), ("Cats & dogs", ["Cats", "dogs"]),
                             ("Les myst\u00e8res de l'oc\u00e9an et les \u00e9paves", ["Les myst\u00e8res de l'oc\u00e9an", "les \u00e9paves"]),
                             ("How things that everybody uses every single day are really made", ["How things that everybody uses every"]),
                             ("\u0642\u0635\u0635\u060c \u062d\u0636\u0627\u0631\u0627\u062a", ["\u0642\u0635\u0635", "\u062d\u0636\u0627\u0631\u0627\u062a"])):
            self.assertEqual(fleet.subject_words(about), found, about)

    def test_the_language_of_its_videos(self):
        self.assertEqual(self.subject("vps1", "--language", "French"),
                         "vps1's videos are in French: what is said, the words on screen, the title and the description\n"
                         "It counts from the next video sent there. A video already in its queue stays as it is: "
                         "fleet jobs vps1 --state inbox shows them\n")
        self.assertIn("sessions = 1\nlanguage = French\n", self.ini.read_text(encoding="utf-8"))
        self.assertIn("(as before)", self.subject("vps1", "--language", "French"))
        out = self.subject("vps2", "Old cars", "--language", "Moroccan Arabic")
        self.assertIn("vps2 makes videos about: Old cars\nvps2's videos are in Moroccan Arabic: what is said", out)
        self.assertEqual(self.subject("vps2"), "vps2: Old cars, in Moroccan Arabic\n")
        self.assertRegex(self.subject(), r"vps1 +not set: what each job says +French +none yet\nvps2 +Old cars +Moroccan Arabic +Space Facts")
        self.assertEqual([r["language"] for r in json.loads(self.subject("--json"))], ["French", "Moroccan Arabic", ""])
        # each job gets it, unless it says another; a change to a video keeps what that one was made with
        job = lambda **kw: fleet.validate_job(dict({"prompt": "Make a video", "channel": "Space Facts"}, **kw))  # noqa: E731
        rc, up, _ = self.dispatch([job(), job(language="English"), job(fix={"of": "a"}), job(fix={"of": "b"}, language="German")])
        self.assertEqual((rc, [(j.get("language"), j.get("subject")) for _, j in up]),
                         (0, [("Moroccan Arabic", "Old cars"), ("English", "Old cars"), (None, None), ("German", None)]))
        # the week plan's slots and the trend looker follow it; the looker's own choice comes first
        slots = json.loads(quietly(fleet.cmd_plan, self.cfg, fleet.parse_cli(["plan", "slots", "--json"]))[1])
        self.assertEqual({(s["channel"], s["language"]) for s in slots}, {("Space Facts", "Moroccan Arabic")})
        look = lambda: fleet.trend_watch(self.cfg, fleet.load_trends(self.cfg), "Space Facts")["language"]  # noqa: E731
        watch = lambda *w: quietly(fleet.cmd_trends, self.cfg, fleet.parse_cli(["trends", "watch", "Space Facts", *w]))[1]  # noqa: E731
        self.assertEqual(look(), "ar")
        self.assertIn("Space Facts (about Old cars, in Moroccan Arabic, made on vps2): looking for Old cars (from its subject) "
                      "in FR in the language es,", watch("--language", "Spanish", "--region", "fr"))
        self.assertEqual(look(), "es")
        out = watch("--language", "--region")  # what Windows PowerShell makes of --language "" --region ""
        self.assertNotIn("in FR", out)
        self.assertEqual(look(), "")  # any language, as asked
        (self.tmp / "channels").mkdir()
        (self.tmp / "channels" / "space-facts.json").write_text(json.dumps({"language": "Italian"}), encoding="utf-8")
        self.assertEqual(fleet.channel_language(self.cfg, "Space Facts", self.cfg.nodes["vps2"]), "Italian")
        self.assertIn("vps2 has no language of its own now", self.subject("vps2", "--language", "any"))
        for bad, why in ((["vps1", "--language", "x" * 61], "is not a language"), (["vps1", "--language", "42"], "is not a language"),
                         (["--language", "French"], "name the VPS")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                fleet.cmd_subject(self.cfg, fleet.parse_cli(["subject", *bad]))
        with self.assertRaisesRegex(fleet.FleetError, "\"language\" must be text of at most 60"):
            job(language=["French"])

    def test_the_code_of_a_language(self):
        for words, code in (("French", "fr"), ("fran\u00e7ais", "fr"), ("FR", "fr"), ("pt-br", "pt-BR"), ("zh-hant", "zh-Hant"),
                            ("Moroccan Arabic (Darija)", "ar"), ("\u0627\u0644\u0639\u0631\u0628\u064a\u0629", "ar"),
                            ("Portugu\u00eas do Brasil", "pt"), ("\u0939\u093f\u0928\u094d\u0926\u0940", "hi"),
                            ("\u092e\u0930\u093e\u0920\u0940", ""), ("\u65e5\u672c\u8a9e", "ja"), ("\u0420\u0443\u0441\u0441\u043a\u0438\u0439", "ru"),
                            ("Traditional Chinese", "zh-Hant"), ("Chinese", "zh-Hans"), ("English and French", ""),
                            ("Klingon", ""), ("", ""), (None, "")):
            self.assertEqual(fleet.language_code(words), code, words)

    def test_the_studio_shows_and_changes_it(self):
        out = fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "subject", "subject": "Deep sea creatures", "language": "French"})
        self.assertIn("vps1 makes videos about: Deep sea creatures\nvps1's videos are in French", out["said"])
        out = fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "subject", "subject": "Deep sea creatures", "language": "Spanish"})
        self.assertTrue(out["said"].startswith("vps1's videos are in Spanish"), out["said"])  # only what changed
        fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "subject", "subject": "Deep sea creatures", "language": "French"})
        self.assertEqual(fleet.stage_snapshot(self.cfg, "vps1", {}, None, True)["language"], "French")
        self.assertEqual(fleet.studio_base(self.cfg.nodes["vps1"])["language"], "French")
        fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "subject", "subject": "", "language": ""})
        self.assertEqual((self.cfg.nodes["vps1"].subject, self.cfg.nodes["vps1"].language), ("", ""))
        out = fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "subject", "subject": "Deep sea creatures"})
        self.assertIn("vps1 makes videos about: Deep sea creatures", out["said"])
        self.assertEqual(fleet.load_config(self.ini).nodes["vps1"].subject, "Deep sea creatures")
        snap = fleet.stage_snapshot(self.cfg, "vps1", {}, None, True)
        self.assertEqual((snap["subject"], snap["subject_max"], snap["channels"]), ("Deep sea creatures", 200, ["vps1"]))
        self.assertEqual(fleet.studio_base(self.cfg.nodes["vps1"])["subject"], "Deep sea creatures")
        fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "subject", "subject": ""})
        self.assertEqual(self.cfg.nodes["vps1"].subject, "")
        for body, why in (({"vps": "vps1", "op": "subject"}, "which subject"), ({"vps": "vps9", "op": "subject"}, "there is no VPS")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                fleet.stage_post(self.cfg, None, body)
        # a change in a terminal while the studio runs
        read = {"at": fleet.file_stamp(self.ini)}
        self.assertIsNone(fleet.nodes_again(self.cfg, read))
        self.ini.write_text(self.INI.replace("sessions = 1", "subject = Old cars"), encoding="utf-8")
        self.assertIsNone(fleet.nodes_again(self.cfg, read))
        self.assertEqual(self.cfg.nodes["vps1"].subject, "Old cars")
        self.ini.write_text("[vps1]\n[vps1]\n[x", encoding="utf-8")
        self.assertIn("cannot be read", fleet.nodes_again(self.cfg, read))
        self.assertEqual(self.cfg.nodes["vps1"].subject, "Old cars")  # the last good one stays

    def test_a_purge_without_a_video_leaves_the_bin_alone(self):
        d = fleet.bin_root(self.cfg) / "vps1" / "job-1"
        d.mkdir(parents=True)
        with self.assertRaisesRegex(fleet.FleetError, "not in the bin"):
            fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "purge"})
        self.assertTrue(d.is_dir())


class FewerVpssTest(TempDirTest):
    """A fleet with fewer VPSs than fleet.ini lists: the others are no problem, and stop nothing."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2", "vps3", "vps4", "vps5")
        self.cfg.transport = "ssh"
        for n in ("vps1", "vps2", "vps3"):
            self.cfg.nodes[n].public_ip = "203.0.113.10"
        p = mock.patch.object(fleet, "host_found", return_value=False)
        p.start()
        self.addCleanup(p.stop)

    def test_which_ones_were_never_set_up(self):
        up, waiting = fleet.split_set_up(self.cfg, list(self.cfg.nodes.values()))
        self.assertEqual(([n.name for n in up], [n.name for n in waiting]), (["vps1", "vps2", "vps3"], ["vps4", "vps5"]))
        (self.cfg.results_dir / "vps5").mkdir(parents=True)  # it sent videos once: it is down, not new
        with mock.patch.object(fleet, "host_found", side_effect=lambda h: h == "vps4"):  # it is on Tailscale
            self.assertEqual(fleet.split_set_up(self.cfg, list(self.cfg.nodes.values()))[1], [])
        rc, _, err = quietly(lambda: [n.name for n in fleet.resolve_targets(self.cfg, "all", note=True)])
        self.assertEqual(rc, ["vps1", "vps2", "vps3", "vps5"])
        self.assertEqual(err, "note: vps4 is not set up yet, so left out\n")
        self.assertEqual([n.name for n in fleet.resolve_targets(self.cfg, "vps4")], ["vps4"])  # asked by name: tried

    def test_health_status_and_report_stay_calm(self):
        ssh = subprocess.CompletedProcess([], 255, b"", b"ssh: Could not resolve hostname")
        up = lambda c, n, *a, **k: ssh if n.name in ("vps4", "vps5") else subprocess.CompletedProcess(  # noqa: E731
            [], 0, json.dumps(healthy()).encode(), b"")
        with mock.patch.object(fleet, "remote", side_effect=up):
            self.assertEqual(fleet.health_problems(self.cfg), {})
            rc, out, _ = quietly(fleet.cmd_health, self.cfg, fleet.parse_cli(["health"]))
            self.assertEqual((rc, out), (0, "Fleet health: all 3 nodes OK (vps4, vps5 are not set up yet)\n"))
            rc, out, _ = quietly(fleet.cmd_status, self.cfg, fleet.parse_cli(["status"]))
            self.assertRegex(out, r"vps4 +NOT SET UP .*fleet bootstrap vps4 --public")
            snap = fleet.studio_snapshot(self.cfg, 20)
        self.assertEqual([bool(x.get("not_set_up")) for x in snap["nodes"]], [False] * 3 + [True] * 2)
        for n in self.cfg.nodes.values():
            n.public_ip = ""
        with mock.patch.object(fleet, "remote", side_effect=AssertionError("a VPS was asked")):
            d = fleet.report_data(self.cfg, 24)
            self.assertEqual((d["nodes"], d["not_set_up"]), ([], ["vps1", "vps2", "vps3", "vps4", "vps5"]))
            self.assertIn("No VPS is set up yet.", fleet.report_text(d))
        with self.assertRaisesRegex(fleet.FleetError, r"no VPS is set up yet: fill in public_ip for \[vps1\]"):
            fleet.resolve_targets(self.cfg, None)

    def test_an_install_goes_on_without_the_one_that_fails(self):
        ran = []

        def push(cfg, n):
            if n.name == "vps2":
                raise fleet.FleetError("no answer")
            return "synced"

        def remote(cfg, n, cmd, **kw):
            ran.append((n.name, "install.sh" in cmd))
            return subprocess.CompletedProcess([], 0, b"fine", b"")
        with mock.patch.object(fleet, "push_code", side_effect=push), mock.patch.object(fleet, "remote", side_effect=remote):
            rc, out, err = quietly(fleet.cmd_provider, self.cfg, fleet.parse_cli(["provider", "install", "claude"]))
            self.assertEqual(rc, 1)
            self.assertIn("vps2: FAILED, nothing installed there: no answer", out)
            self.assertIn("vps4, vps5 are not set up yet, so left out", err)
            self.assertEqual(sorted(ran), [("vps1", True)] * 2 + [("vps3", True)] * 2)  # Claude Code, then the skills
            ran.clear()
            self.assertEqual(quietly(fleet.cmd_skills, self.cfg, fleet.parse_cli(["skills", "install", "vps1", "vps2"]))[0], 1)
            self.assertEqual({n for n, _ in ran}, {"vps1"})

    def test_a_host_name_can_come_from_the_ssh_config(self):
        mock.patch.stopall()
        fleet._host_looks.clear()
        said = subprocess.CompletedProcess([], 0, b"user fleet\nhostname 203.0.113.20\nport 22\n", b"")
        real = lambda h, p: [1] if h == "203.0.113.20" else (_ for _ in ()).throw(socket.gaierror())  # noqa: E731
        with mock.patch.object(fleet.socket, "getaddrinfo", side_effect=real), \
                mock.patch.object(fleet, "ssh_binary", return_value="ssh"), \
                mock.patch.object(fleet.subprocess, "run", return_value=said):
            self.assertTrue(fleet.host_found("my-vps"))
            fleet._host_looks.clear()
            said.stdout = b"hostname my-vps\n"
            self.assertFalse(fleet.host_found("my-vps"))
        fleet._host_looks.clear()


class GlassesTest(TempDirTest):
    """The owner's rule for every video: the people and animals in it wear glasses. It is a standing
    order that every lab starts with, so it goes with each job of each channel."""

    PATH = ".claude/rules/lab-glasses.md"

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2", "vps3")
        self.cfg.nodes["vps1"].subject = "Deep sea creatures"
        self.cfg.nodes["vps2"].channels = "Space Facts"
        self.cfg.nodes["vps3"].channels = "all"
        self.cfg.path.write_text("", encoding="utf-8")

    def rules(self, job) -> list:
        up = []
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: healthy(node=n.name)), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: up.append(j)):
            rc, _, err = quietly(fleet.dispatch_jobs, self.cfg, [fleet.validate_job(job)], "auto", False, False)
        self.assertEqual(rc, 0, err)
        return [f["content"] for f in up[0].get("files") or [] if f["path"] == self.PATH]

    def test_every_job_of_every_channel_has_it(self):
        for ch in ("vps1", "Space Facts", "Something new"):
            got = self.rules({"prompt": "Make a video", "channel": ch})
            self.assertEqual(len(got), 1, ch)
        for word in ("sunglasses", "goggles", "dive mask", "under water", "animal", "background", "thumbnail"):
            self.assertIn(word, got[0])
        planned = fleet.plan_job(self.cfg, {"id": 1, "channel": "vps1", "title": "Squid", "day": "2026-12-24"})
        self.assertEqual(len(self.rules(planned)), 1)
        pitched = fleet.topic_job(self.cfg, "Space Facts", "Mars", "A brief.", "2026-12-24")
        self.assertEqual(len(self.rules(pitched)), 1)
        again = dict(planned, files=[{"path": self.PATH, "content": "old", "lab": True}])  # fleet retry: once, and as it is now
        self.assertEqual(self.rules(again), got)

    def test_the_owner_changes_or_removes_it(self):
        lab = lambda *w: quietly(fleet.cmd_lab, self.cfg, fleet.parse_cli(["lab", *w]))[1]  # noqa: E731
        self.assertIn("glasses", lab())
        lab("off", "rule", "glasses", "--channel", "Space Facts")
        self.assertEqual([len(self.rules({"prompt": "x", "channel": c})) for c in ("Space Facts", "vps1")], [0, 1])
        lab("edit", "rule", "glasses", "--body", "Everyone wears red glasses.")
        self.assertEqual(self.rules({"prompt": "x", "channel": "vps1"}), ["Everyone wears red glasses.\n"])
        lab("remove", "rule", "glasses")
        self.assertEqual(self.rules({"prompt": "x", "channel": "vps1"}), [])
        lab("add", "rule", "short", "--body", "Under 60 seconds.")
        self.assertEqual([p["name"] for p in fleet.load_lab(self.cfg)["parts"]], ["short"])  # and it does not come back

    def test_a_lab_from_before_gets_it_once(self):
        fleet.lab_file(self.cfg).parent.mkdir(parents=True)
        fleet.lab_file(self.cfg).write_text(json.dumps({"parts": [{"kind": "rule", "name": "short", "body": "Under 60 seconds."}]}),
                                            encoding="utf-8")
        d = fleet.load_lab(self.cfg)
        self.assertEqual([p["name"] for p in d["parts"]], ["short", "glasses"])
        fleet.save_lab(self.cfg, d)
        self.assertEqual([p["name"] for p in fleet.load_lab(self.cfg)["parts"]], ["short", "glasses"])


class HandoverTest(TempDirTest):
    listing = [{"id": "q1", "state": "inbox", "channel": "Space Facts", "provider": "claude"},
               {"id": "q2", "state": "outgoing", "channel": "Space Facts", "provider": "claude"},
               {"id": "r1", "state": "running", "channel": "Space Facts"},
               {"id": "d1", "state": "done", "channel": "Space Facts"},
               {"id": "o1", "state": "inbox", "channel": "Space Facts", "provider": "other"}]

    def handover(self, listing, ids=(), dry_run=False, to_status=None, fail=()):
        cfg = make_cfg(self.tmp, "vps1", "vps2")
        cfg.nodes["vps1"].channels, cfg.nodes["vps2"].channels = "Space Facts", "History"
        moved = []

        def fake_remote(c, n, command, **kw):
            self.assertEqual((n.name, command.split()[-2:]), ("vps1", ["jobs", "--json"]))
            return subprocess.CompletedProcess([], 0, json.dumps(listing).encode(), b"")

        def fake_hand_over(c, frm, to, jid, extra=None, fresh_only=False):
            self.assertEqual(extra, {"relay": None})  # no relay here: a job never carries one to vps2
            if jid in fail:
                raise fleet.FleetError(f"{jid} stays on {frm.name}: boom")
            moved.append(jid)
            return f"moved {jid}"
        a = argparse.Namespace(from_node="vps1", to_node="vps2", job_ids=list(ids), dry_run=dry_run)
        with mock.patch.object(fleet, "remote", side_effect=fake_remote), \
                mock.patch.object(fleet, "fetch_status", return_value=to_status or healthy()), \
                mock.patch.object(fleet, "hand_over", side_effect=fake_hand_over):
            rc, out, err = quietly(fleet.cmd_handover, cfg, a)
        return rc, moved, out, err

    def test_moves_every_queued_job_by_default(self):
        rc, moved, out, err = self.handover(self.listing)
        self.assertEqual((rc, moved), (1, ["q1", "q2"]))  # o1 stays: vps2 does not offer its provider
        self.assertIn("vps2 does not offer provider 'other'", err)
        self.assertIn("running jobs stay on vps1: r1", err)
        self.assertIn("note: only these jobs moved. New Space Facts jobs still go to the VPS", out)

    def test_a_question_stays_on_the_vps_it_was_asked_of(self):
        listing = self.listing[:1] + [{"id": "ask1", "kind": "question", "state": "inbox", "channel": "Space Facts", "provider": "claude"}]
        rc, moved, _, err = self.handover(listing)
        self.assertEqual((rc, moved), (0, ["q1"]))  # every queued video moves; the question is not one
        self.assertIn("note: ask1 stays on vps1: it is a question for that VPS", err)
        rc, moved, _, err = self.handover(listing, ids=["ask1"])
        self.assertEqual((rc, moved), (1, []))  # named: it says no
        self.assertIn('fleet: ask1 stays on vps1: it is a question for that VPS. To ask vps2 too: fleet ask vps2 "..."', err)
        rc, moved, out, _ = self.handover(listing[1:])
        self.assertEqual((rc, moved), (0, []))
        self.assertIn("nothing to hand over: what waits on vps1 stays there", out)

    def test_named_jobs(self):
        rc, moved, _, err = self.handover(self.listing, ids=["q2", "r1", "d1", "zz"])
        self.assertEqual((rc, moved), (1, ["q2"]))
        self.assertIn("fleet cancel vps1 r1, then fleet retry vps1 r1 --to vps2", err)
        self.assertIn("d1 is not queued on vps1 (it is done)", err)
        self.assertIn("vps1 has no job zz", err)

    def test_dry_run_and_nothing_to_move(self):
        rc, moved, out, _ = self.handover(self.listing[:2], dry_run=True)
        self.assertEqual((rc, moved), (0, []))
        self.assertIn("would move q1 (channel Space Facts) from vps1 to vps2", out)
        rc, moved, out, _ = self.handover([{"id": "d1", "state": "done"}])
        self.assertEqual((rc, moved), (0, []))
        self.assertIn("nothing to hand over", out)

    def test_target_checks(self):
        rc, moved, _, err = self.handover(self.listing[:1], to_status=UsageLimitTest.limited(2))
        self.assertEqual((rc, moved), (0, ["q1"]))
        self.assertIn("warning: vps2: at its usage limit", err)
        broken = healthy(providers=[{"provider": "claude", "installed": True, "ok": False, "error": "no credentials"}])
        rc, moved, _, err = self.handover(self.listing[:1], to_status=broken)
        self.assertEqual((rc, moved), (1, []))  # it would only fail there
        self.assertIn("q1 stays on vps1: on vps2, claude is not ok (no credentials), so it would fail there", err)
        with self.assertRaisesRegex(fleet.FleetError, "unreachable, so nothing was moved"):
            self.handover(self.listing[:1], to_status={"reachable": False, "error": "timed out"})
        a = argparse.Namespace(from_node="vps1", to_node="vps1", job_ids=[], dry_run=False)
        with self.assertRaisesRegex(fleet.FleetError, "same VPS"):
            fleet.cmd_handover(make_cfg(self.tmp, "vps1"), a)
        a = argparse.Namespace(from_node="vps1", to_node="vps2", job_ids=["../x"], dry_run=False)
        with self.assertRaisesRegex(fleet.FleetError, "invalid job id"):
            fleet.cmd_handover(make_cfg(self.tmp, "vps1", "vps2"), a)

    def test_failures_are_reported(self):
        rc, moved, _, err = self.handover(self.listing[:2], fail=("q1",))
        self.assertEqual((rc, moved), (1, ["q2"]))
        self.assertIn("q1 stays on vps1: boom", err)


class FixTest(TempDirTest):
    """fleet fix: a change to a finished video is a job of its own, on the same VPS, made in a copy
    of the video's project; without words, it fixes what the check found or finishes a failed job."""
    JID = "20261201-090000-space-facts-ab12c"

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.path.write_text("", encoding="utf-8")
        self.first = {
            "id": self.JID, "node": "vps1", "submitted_at": "2026-12-01T09:00:00Z", "channel": "Space Facts",
            "title": "Black holes", "prompt": "Make a video about black holes.", "provider": "claude", "timeout_minutes": 120,
            "subject": "space", "template": "shorts", "retry_of": "older", "relay": {"slug": "x"}, "handed_over_from": "vps2",
            "handed_over_at": "t", "checks": {"vertical": True},
            "files": [{"path": "topic.md", "content": "the topic"},
                      {"path": fleet.LAB_SETTINGS, "content": '{"permissions": {"deny": ["Mine"]}}'},
                      {"path": ".claude/rules/lab-glasses.md", "content": "as it was that day", "lab": True}]}
        self.vps = {}      # what `fleet-worker project <id>` answers on vps1
        self.queued = []   # (VPS, the job, first)

    def project(self, job, state="done", **kw) -> dict:
        return dict({"state": state, "reason": None, "check": {"ok": True, "problems": []}, "kb": 9, "ids": list(self.vps) or [self.JID],
                     "changes": [], "job": job}, **kw)

    def fix(self, *words, status=None):
        def fake_remote(c, n, command, **_):
            self.assertEqual((n.name, command.split()[-2]), ("vps1", "project"))
            got = self.vps.get(command.split()[-1])
            if isinstance(got, tuple):
                return ran(got[0], b"", got[1].encode())
            return ran(0, json.dumps(got).encode()) if got else ran(4, b"", b"there is no such job here")

        def fake_upload(c, n, job, first=False):
            self.queued.append((n.name, job, first))
        with mock.patch.object(fleet, "remote", side_effect=fake_remote), \
                mock.patch.object(fleet, "fetch_status", return_value=status or healthy()), \
                mock.patch.object(fleet, "upload_job", side_effect=fake_upload):
            return quietly(fleet.cmd_fix, self.cfg, fleet.parse_cli(["fix", "vps1", *words]))

    def test_a_change_is_a_new_job_that_starts_from_the_video(self):
        self.vps[self.JID] = self.project(self.first)
        rc, out, _ = self.fix(self.JID, "make the captions bigger")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines(), [
            f"queued {self.JID}-f1 on vps1, first in its queue",
            f'  it changes "Black holes" ({self.JID}): make the captions bigger',
            "  the video it starts from stays as it is"])
        (node, job, first), = self.queued
        self.assertEqual((node, first, job["id"], job["fix"]), ("vps1", True, self.JID + "-f1",
                                                               {"of": self.JID, "say": "make the captions bigger"}))
        self.assertEqual((job["title"], job["timeout_minutes"], job["subject"], job["checks"]),
                         ("Black holes", 120, "space", {"vertical": True}))  # the rest is the first job's
        for gone in ("template", "retry_of", "relay", "handed_over_from", "handed_over_at"):
            self.assertNotIn(gone, job)
        files = {f["path"]: f for f in job["files"]}
        self.assertNotIn("topic.md", files)  # it is in the copy already, as the first session left it
        self.assertEqual(files["before/brief.md"]["content"], "Make a video about black holes.")
        self.assertIn("goggles", files[".claude/rules/lab-glasses.md"]["content"])  # the lab's of today, not of that day
        self.assertIn("Mine", files[fleet.LAB_SETTINGS]["content"])  # the job's own settings go on
        self.assertIn("This job changes a video that is already made.", job["prompt"])
        self.assertIn("What the owner asks for:\nmake the captions bigger\n", job["prompt"])
        self.assertIn("Change only what is asked.", job["prompt"])
        self.assertNotIn("black holes", job["prompt"])  # not the whole video again
        self.assertEqual(fleet.validate_job(json.loads(json.dumps(job)))["id"], job["id"])

    def test_a_change_goes_by_the_title_of_its_video(self):
        self.first.pop("title")  # a job sent with a prompt alone
        self.vps[self.JID] = self.project(self.first, title="What a black hole eats")
        self.assertIn(f'it changes "What a black hole eats" ({self.JID}): a slower voice', self.fix(self.JID, "a slower voice")[1])
        self.assertEqual(self.queued[0][1]["title"], "What a black hole eats")

    def test_a_change_to_a_change_keeps_the_ones_before(self):
        one = dict(self.first, id=self.JID + "-f1", fix={"of": self.JID, "say": "make the captions bigger"},
                   prompt="This job changes a video", files=[{"path": "before/brief.md", "content": "Make a video about black holes."}])
        self.vps = {self.JID: self.project(self.first), self.JID + "-f1": self.project(one)}
        (self.cfg.results_dir / "vps1" / (self.JID + "-f2")).mkdir(parents=True)  # its VPS forgot it; this computer has it
        (fleet.bin_root(self.cfg) / "vps1" / (self.JID + "-f3")).mkdir(parents=True)  # and one more in the bin
        rc, out, _ = self.fix(self.JID + "-f1", "a slower", "voice")
        self.assertIn(f"queued {self.JID}-f4 on vps1", out)
        job = self.queued[0][1]
        self.assertEqual(job["fix"], {"of": self.JID + "-f1", "say": "a slower voice", "earlier": ["make the captions bigger"]})
        self.assertIn("Keep them:\n- make the captions bigger\n", job["prompt"])
        self.assertEqual([f["content"] for f in job["files"] if f["path"] == "before/brief.md"], ["Make a video about black holes."])
        self.assertEqual(fleet.fix_name(self.cfg, "vps2", self.JID + "-r2-f1", []), self.JID + "-f1")  # another VPS's ids are its own

    def test_without_words(self):
        self.vps[self.JID] = self.project(self.first)
        with self.assertRaisesRegex(fleet.FleetError, f'say what to change, for example: fleet fix vps1 {self.JID} "make'):
            self.fix(self.JID)
        self.vps[self.JID] = self.project(self.first, check={"ok": False, "problems": ["the sound is silent", "no thumbnail"]})
        rc, out, _ = self.fix(self.JID)
        self.assertIn("fix what the video check found: the sound is silent; no thumbnail", out)
        self.assertIn("video found:\n- the sound is silent\n- no thumbnail\n", self.queued[0][1]["prompt"])
        self.vps[self.JID] = self.project(self.first, "failed", reason="timed out after 120m")
        rc, out, _ = self.fix(self.JID)
        job = self.queued[1][1]
        self.assertIn(f'it finishes "Black holes" ({self.JID}): finish it', out)
        self.assertIn("This job finishes a video that an earlier session did not finish: timed out after 120m.", job["prompt"])
        self.assertIn("carry on from there", job["prompt"])
        # a change that failed, asked again without words, is the same change
        half = dict(self.first, id=self.JID + "-f1", fix={"of": self.JID, "say": "make it 20 seconds", "earlier": ["no music"]})
        self.vps[self.JID + "-f1"] = self.project(half, "failed", reason="provider exited 1")
        self.fix(self.JID + "-f1")
        job = self.queued[2][1]
        self.assertEqual((job["fix"]["say"], job["fix"]["earlier"]), ("make it 20 seconds", ["no music"]))
        self.assertIn("This job finishes a change to a video that an earlier session did not finish", job["prompt"])
        self.assertIn("What the owner asks for:\nmake it 20 seconds", job["prompt"])

    def test_one_change_at_a_time(self):
        going = [{"id": self.JID + "-f1", "state": "running", "say": "bigger captions"}]
        self.vps[self.JID] = self.project(self.first, changes=going, ids=[self.JID, self.JID + "-f1"])
        with self.assertRaisesRegex(fleet.FleetError, re.escape(f"{self.JID}-f1 is changing this video already (bigger captions)")):
            self.fix(self.JID, "no music")
        rc, out, _ = self.fix(self.JID, "no music", "--anyway")
        self.assertIn(f"queued {self.JID}-f2 on vps1", out)
        going[0]["state"] = "done"
        rc, out, _ = self.fix(self.JID, "no music")
        self.assertIn(f"note: {self.JID}-f1 is a newer version of this video (bigger captions). This change starts from "
                      f"{self.JID}, without it.", out)

    def test_when_it_cannot(self):
        for answer, why in (((1, "fleet-worker: unknown command 'project' (try: fleet-worker help)"), "run fleet sync vps1"),
                            ((3, f"job {self.JID} is being made here now"), "is being made here now"),
                            ((4, f"the files of {self.JID} are no longer here"), "are no longer here")):
            self.vps[self.JID] = answer
            with self.assertRaisesRegex(fleet.FleetError, re.escape(why)) as e:
                self.fix(self.JID, "bigger")
        self.assertNotIn("This computer has the finished files", str(e.exception))
        pulled_job(self.cfg, self.JID)
        with self.assertRaisesRegex(fleet.FleetError, "This computer has the finished files, but not what they were made from"):
            self.fix(self.JID, "bigger")
        self.vps[self.JID] = self.project(self.first)
        with self.assertRaisesRegex(fleet.FleetError, "in 2000 characters at most"):
            self.fix(self.JID, "x" * 2001)
        with self.assertRaisesRegex(fleet.FleetError, "invalid job id"):
            self.fix("../x", "bigger")
        with self.assertRaisesRegex(fleet.FleetError, "the change was not queued: .*vps1 unreachable"):
            self.fix(self.JID, "bigger", status={"reachable": False, "error": "timed out"})
        self.assertEqual(self.queued, [])

    def test_a_vps_at_its_limit_says_when_it_starts(self):
        self.vps[self.JID] = self.project(self.first)
        rc, out, _ = self.fix(self.JID, "bigger", status=UsageLimitTest.limited(2))
        self.assertRegex(out, r"^queued \S+-f1 on vps1, first in its queue \(vps1: at its usage limit until .*waits in its queue")

    def test_any_words_dashes_too(self):
        a = fleet.parse_cli(["fix", "vps1", self.JID, "-20%", "volume", "--json"])
        self.assertEqual((a.words, a.json, a.anyway), (["-20%", "volume"], True, False))
        a = fleet.parse_cli(["fix", "--dry-run", "vps1", self.JID])
        self.assertEqual((a.node, a.job_id, a.words, a.dry_run), ("vps1", self.JID, [], True))
        self.vps[self.JID] = self.project(self.first)
        rc, out, _ = self.fix(self.JID, "bigger", "--json")
        self.assertEqual(json.loads(out), [{"node": "vps1", "id": self.JID + "-f1", "channel": "Space Facts"}])
        rc, out, _ = self.fix(self.JID, "bigger", "--dry-run")
        self.assertEqual((json.loads(out)["fix"]["of"], len(self.queued)), (self.JID, 1))

    def test_a_change_never_leaves_its_vps(self):
        change = {"id": "a-f1", "state": "inbox", "channel": "Space Facts", "provider": "claude", "fix_of": "a", "node": "vps1"}
        move, stay = fleet.sort_out([change, {"id": "b", "state": "inbox", "node": "vps1"}])
        self.assertEqual(([j["id"] for j in move], [(j["id"], j["why"]) for j in stay]),
                         (["b"], [("a-f1", "it changes a video whose files are there")]))
        with mock.patch.object(fleet, "remote", return_value=ran(0, json.dumps([change]).encode())):
            for ids, code in (([], 0), (["a-f1"], 1)):
                a = argparse.Namespace(from_node="vps1", to_node="vps2", job_ids=ids, dry_run=False)
                rc, _, err = quietly(fleet.cmd_handover, self.cfg, a)
                self.assertEqual(rc, code)
                self.assertIn("a-f1 stays on vps1: it changes a video whose files are there", err)
        with mock.patch.object(fleet, "remote", return_value=ran(0, json.dumps({"prompt": "x", "fix": {"of": "a"}}).encode())):
            with self.assertRaisesRegex(fleet.FleetError, "changes a video whose files are on vps1, so it can only run there"):
                fleet.cmd_retry(self.cfg, argparse.Namespace(node="vps1", job_id="a-f1", to="vps2"))
        with self.assertRaisesRegex(fleet.FleetError, '"fix" must be an object'):
            fleet.validate_job({"prompt": "x", "fix": {"of": "../x"}})


# --------------------------------------------------------------------------- secrets

class SecretsTest(TempDirTest):
    def test_read_env_file(self):
        p = self.tmp / "claude.env"
        p.write_bytes(b"\xef\xbb\xbf# comment\n\nANTHROPIC_API_KEY = \"sk-ant-1\"\nexport CLAUDE_MAX_TURNS='40'\n"
                      b"CLAUDE_CODE_OAUTH_TOKEN=\nnot a pair\n")
        self.assertEqual(fleet.read_env_file(p), {"ANTHROPIC_API_KEY": "sk-ant-1", "CLAUDE_MAX_TURNS": "40",
                                                  "CLAUDE_CODE_OAUTH_TOKEN": ""})

    def test_shipped_templates_have_no_values(self):
        for name in ("claude.env.example", "tailscale.env.example"):
            values = fleet.read_env_file(REPO / "home" / "secrets.example" / name)
            self.assertTrue(values, name)
            self.assertFalse({k: v for k, v in values.items() if v and k.endswith(("KEY", "TOKEN"))}, name)
            self.assertTrue(all(fleet.ENV_KEY_RE.match(k) for k in values), name)

    @unittest.skipUnless(POSIX, "file modes are POSIX only")
    def test_secret_file_lookup_and_permissions(self):
        cfg = make_cfg(self.tmp, "vps1", "vps2")
        (self.tmp / "secrets" / "vps1").mkdir(parents=True)
        shared, own = self.tmp / "secrets" / "claude.env", self.tmp / "secrets" / "vps1" / "claude.env"
        shared.write_text("A=1\n", encoding="utf-8")
        own.write_text("A=2\n", encoding="utf-8")
        os.chmod(shared, 0o600)
        os.chmod(own, 0o600)
        self.assertEqual(fleet.secret_file(cfg, cfg.nodes["vps1"], "claude"), own)
        self.assertEqual(fleet.secret_file(cfg, cfg.nodes["vps2"], "claude"), shared)
        self.assertIsNone(fleet.secret_file(cfg, cfg.nodes["vps2"], "tailscale"))
        os.chmod(own, 0o644)
        with self.assertRaisesRegex(fleet.FleetError, "chmod 600"):
            fleet.secret_file(cfg, cfg.nodes["vps1"], "claude")

    @unittest.skipIf(POSIX, "Windows folder permissions")
    def test_a_private_folder_stays_readable_on_windows(self):
        d = self.tmp / "secrets"
        (d / "vps1").mkdir(parents=True)
        files = {d / "tailscale.env": "A=1\n", d / "vps1" / "claude.env": "B=2\n"}
        for f, body in files.items():
            f.write_text(body, encoding="utf-8")
        # what versions before this fix did: icacls /T left each file with no access at all
        who = f"{os.environ.get('USERDOMAIN')}\\{os.environ.get('USERNAME')}"
        subprocess.run(["icacls", str(d), "/inheritance:r", "/grant:r", f"{who}:(OI)(CI)F", "/grant:r",
                        "SYSTEM:(OI)(CI)F", "/T", "/Q"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with self.assertRaises(PermissionError):
            (d / "tailscale.env").read_text(encoding="utf-8")
        fleet.restrict_dir(d)  # mends them, and keeps the folder private
        for f, body in files.items():
            self.assertEqual(f.read_text(encoding="utf-8"), body)
            f.write_text(body + "C=3\n", encoding="utf-8")
        (d / "new.env").write_text("D=4\n", encoding="utf-8")
        self.assertEqual((d / "new.env").read_text(encoding="utf-8"), "D=4\n")
        acl = subprocess.run(["icacls", str(d)], capture_output=True, text=True).stdout
        self.assertNotIn("(I)", acl)  # nothing inherited from the folders above
        self.assertIn("SYSTEM", acl)
        cfg = make_cfg(self.tmp, "vps1")  # the first secret in a new folder, like the YouTube API key
        fleet.save_private(cfg, fleet.trends_key_file(cfg), {"key": "k"})
        self.assertEqual(fleet.trends_key(cfg), "k")

    @unittest.skipUnless(POSIX, "file modes are POSIX only")
    def test_push_refuses_bad_names(self):
        cfg = make_cfg(self.tmp, "vps1")
        (self.tmp / "secrets").mkdir()
        f = self.tmp / "secrets" / "claude.env"
        f.write_text("GOOD=1\nBAD-NAME=2\n", encoding="utf-8")
        os.chmod(f, 0o600)
        a = argparse.Namespace(name="claude", targets="vps1")
        with mock.patch.object(fleet, "remote") as remote:
            with self.assertRaisesRegex(fleet.FleetError, "BAD-NAME"):
                fleet.cmd_secrets(cfg, a)
            remote.assert_not_called()


class LockdownTest(TempDirTest):
    """fleet lockdown runs a script as root on the VPS, so it must be this computer's own copy."""

    def test_it_sends_its_own_copy_of_the_script(self):
        cfg = make_cfg(self.tmp, "vps1")
        for argv, tail in ((["lockdown", "vps1"], ""), (["lockdown", "vps1", "--undo"], " --undo")):
            with self.subTest(argv=argv), mock.patch.object(fleet, "remote", return_value=ran(3)) as remote:
                self.assertEqual(fleet.cmd_lockdown(cfg, fleet.parse_cli(argv)), 3)
            (_, node, command), kw = remote.call_args
            self.assertEqual((node.name, kw["user"]), ("vps1", "root"))
            self.assertEqual(command, 'bash -c "$(cat)" lockdown.sh' + tail)
            self.assertEqual(kw["stdin"], (REPO / "vps" / "lockdown.sh").read_bytes().replace(b"\r\n", b"\n"))

    @unittest.skipUnless(POSIX and shutil.which("bash"), "needs bash")
    def test_the_script_runs_when_it_comes_that_way(self):
        box = self.tmp / "bin"  # the only commands it finds: stand-ins that write down what it asked for
        box.mkdir()
        for name in ("bash", "cat"):
            os.symlink(shutil.which(name), box / name)
        for name, says in (("id", "echo 0"), ("ufw", "echo Status: active"), ("rm", ":")):
            (box / name).write_text(f'#!/bin/sh\necho {name} "$@" >> "{self.tmp}/log"\n{says}\n', encoding="utf-8")
            (box / name).chmod(0o755)
        with mock.patch.object(fleet, "remote", return_value=ran()) as remote:
            fleet.cmd_lockdown(make_cfg(self.tmp, "vps1"), fleet.parse_cli(["lockdown", "vps1", "--undo"]))
        p = subprocess.run([shutil.which("bash"), "-c", remote.call_args[0][2]], input=remote.call_args[1]["stdin"],
                           env={"PATH": str(box)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn(b"public SSH re-opened", p.stdout)
        self.assertEqual((self.tmp / "log").read_text(encoding="utf-8").splitlines(),
                         ["id -u", "ufw limit 22/tcp", "rm -f /etc/fleet/locked-down", "ufw status"])


class FindHermesTest(TempDirTest):
    def look(self, *made, on_path=None, windows=True):
        for f in made:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("", encoding="utf-8")
        with mock.patch.object(fleet, "IS_WINDOWS", windows), mock.patch.object(fleet, "HOME", self.tmp / "home"), \
                mock.patch.object(fleet.shutil, "which", return_value=on_path), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.tmp / "local")}):
            return fleet.find_hermes()

    def test_where_the_installer_puts_it(self):
        folder = self.tmp / "local" / "hermes" / "bin"
        home = self.tmp / "home" / ".local" / "bin" / "hermes"
        self.assertIsNone(self.look())
        self.assertEqual(self.look(folder / "hermes.cmd"), str(folder / "hermes.cmd"))
        self.assertEqual(self.look(folder / "hermes.exe"), str(folder / "hermes.exe"))  # the .exe first
        self.assertIsNone(self.look(windows=False))
        self.assertEqual(self.look(home, windows=False), str(home))
        self.assertEqual(self.look(on_path="C:/x/hermes.exe"), "C:/x/hermes.exe")


class SkillsTest(TempDirTest):
    """vps/skills/skills.json: the Claude Code skills every VPS installs (fleet skills)."""

    def test_the_list_pins_each_skill_and_node(self):
        data = json.loads((REPO / "vps" / "skills" / "skills.json").read_text(encoding="utf-8"))
        self.assertRegex(data["node"]["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(set(data["node"]["sha256"]), {"x64", "arm64"})
        for sha in data["node"]["sha256"].values():
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
        names = [s["name"] for s in data["skills"]]
        self.assertEqual(len(names), len(set(names)))
        for sk in data["skills"]:
            self.assertRegex(sk["name"], r"^[a-z0-9][a-z0-9-]{0,63}$")
            self.assertTrue(sk["repo"].startswith("https://github.com/"), sk["repo"])
            self.assertRegex(sk["commit"], r"^[0-9a-f]{40}$")
            self.assertTrue(sk["tag"] and sk["about"])
            if "node" in sk:  # the pinned Node.js is new enough for it
                need = tuple(int(x) for x in sk["node"].split("."))
                have = tuple(int(x) for x in data["node"]["version"].split("."))
                self.assertGreaterEqual(have[:len(need)], need)
        lumina = next(s for s in data["skills"] if s["name"] == "lumina-sfx")
        self.assertIn("sound effects", lumina["about"])
        self.assertEqual([s["name"] for s in fleet.skills_listed()], names)

    def test_cli(self):
        a = fleet.parse_cli(["skills"])
        self.assertEqual((a.action, a.targets), ("check", "all"))
        a = fleet.parse_cli(["skills", "vps2"])
        self.assertEqual((a.action, a.targets), ("check", ["vps2"]))
        a = fleet.parse_cli(["skills", "install", "vps1,vps3"])
        self.assertEqual((a.action, a.targets), ("install", ["vps1,vps3"]))
        self.assertEqual(fleet.parse_cli(["skills", "list"]).action, "list")

    def vps_cfg(self, *names):  # the VPS side's paths are POSIX paths, on Windows too
        cfg = make_cfg(self.tmp, *names)
        cfg.remote_root = "/home/fleet/fleet-{node}"
        return cfg

    def test_install_syncs_then_runs_the_installer_as_the_fleet_user(self):
        cfg = self.vps_cfg("vps1", "vps2")
        with mock.patch.object(fleet, "push_code", return_value="synced worker x") as push, \
                mock.patch.object(fleet, "remote", return_value=ran(0, b"lumina-sfx: installed v1.5.0\n")) as remote:
            rc, out, _ = quietly(fleet.cmd_skills, cfg, argparse.Namespace(action="install", targets="all"))
        self.assertEqual(rc, 0)
        self.assertEqual(push.call_count, 2)
        cmds = sorted(c.args[2] for c in remote.call_args_list)
        self.assertEqual(cmds, [f"bash /home/fleet/fleet-{n}/app/skills/install.sh" for n in ("vps1", "vps2")])
        self.assertTrue(all("user" not in c.kwargs for c in remote.call_args_list))
        self.assertIn("--- vps1 (exit 0)\nlumina-sfx: installed v1.5.0", out)

    def test_check_reports_a_problem_and_does_not_sync(self):
        cfg = self.vps_cfg("vps1")
        with mock.patch.object(fleet, "push_code") as push, \
                mock.patch.object(fleet, "remote", return_value=ran(1, b"lumina-sfx v1.5.0: missing\n")) as remote:
            rc, out, _ = quietly(fleet.cmd_skills, cfg, argparse.Namespace(action="check", targets="vps1"))
        self.assertEqual(rc, 1)
        push.assert_not_called()
        self.assertEqual(remote.call_args.args[2], "bash /home/fleet/fleet-vps1/app/skills/install.sh --check")
        self.assertIn("missing", out)

    def test_installing_claude_brings_the_skills_where_it_worked(self):
        cfg = self.vps_cfg("vps1", "vps2")

        def fake_remote(cfg, n, cmd, **kw):
            if "providers/claude/install.sh" in cmd:
                return ran(0 if n.name == "vps1" else 1, b"==> Installed: 9.9.9\n")
            return ran(0, b"lumina-sfx: installed v1.5.0\n")
        with mock.patch.object(fleet, "push_code", return_value="ok"), \
                mock.patch.object(fleet, "remote", side_effect=fake_remote) as remote:
            rc, out, _ = quietly(fleet.cmd_provider, cfg, argparse.Namespace(
                action="install", name="claude", targets="all", version=None, smoke=False))
        self.assertEqual(rc, 1)  # vps2's Claude Code install failed
        skills = [c.args[1].name for c in remote.call_args_list if "skills/install.sh" in c.args[2]]
        self.assertEqual(skills, ["vps1"])
        self.assertIn("--- vps1 skills (exit 0)", out)

    def test_list_needs_no_inventory(self):
        cfg = make_cfg(self.tmp, "vps1")
        cfg.nodes.clear()
        rc, out, _ = quietly(fleet.cmd_skills, cfg, argparse.Namespace(action="list", targets="all"))
        self.assertEqual(rc, 0)
        self.assertIn("lumina-sfx v1.5.0: sound effects", out)
        self.assertIn("https://github.com/LuminaBench/lumina-sfx", out)


# --------------------------------------------------------------------------- home setup

class CronScriptTest(TempDirTest):
    def render(self, config, cli, args=("health", "--changes-only")):
        return fleet.CRON_SCRIPT.format(config=str(config), args=list(args), cli=str(cli))

    def test_windows_paths_survive(self):
        cfg = r"C:\Users\Owner Name\.config\fleet\fleet.ini"
        cli = r"C:\Users\Owner Name\hermes-fleet\home\bin\fleet"
        src = self.render(cfg, cli)
        tree = ast.parse(src)
        literals = [ast.literal_eval(node) for node in ast.walk(tree)
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)]
        self.assertIn(cfg, literals)
        self.assertIn(cli, literals)

    def test_exit_codes(self):
        fake = self.tmp / "fake-fleet"
        fake.write_text("import os, sys\nprint(os.environ['FLEET_CONFIG'], *sys.argv[1:])\n"
                        "rc = os.environ.get('RC')\nif rc: sys.exit(int(rc))\n", encoding="utf-8")
        script = self.tmp / "fleet_health.py"
        script.write_text(self.render(self.tmp / "fleet.ini", fake), encoding="utf-8")
        for rc, want in (("", 0), ("0", 0), ("2", 0), ("1", 1), ("3", 3)):
            env = {k: v for k, v in os.environ.items() if k != "FLEET_CONFIG"}
            env["RC"] = rc
            r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, want, (rc, r.stderr))
            self.assertEqual(r.stdout.split(), [str(self.tmp / "fleet.ini"), "health", "--changes-only"])


class FakeHermes:
    """Stands in for `hermes config get/set`, storing values in a dict."""

    def __init__(self, store=None):
        self.store, self.sets = dict(store or {}), []

    def __call__(self, exe, *args, profile=None, timeout=120):
        if args[:2] == ("config", "get"):
            out = json.dumps(self.store[args[2]]) if args[2] in self.store else "null"
            return subprocess.CompletedProcess(args, 0, out.encode(), b"")
        if args[:2] == ("config", "set"):
            try:
                value = json.loads(args[3])
            except ValueError:
                value = args[3]
            self.store[args[2]] = value
            self.sets.append(args[2])
            return subprocess.CompletedProcess(args, 0, b"", b"")
        return subprocess.CompletedProcess(args, 1, b"", b"unsupported")


class ProfileHermes(FakeHermes):
    """FakeHermes with profiles: `profile create` makes the profile's folder under root."""

    def __init__(self, root, store=None):
        super().__init__(store)
        self.root, self.calls, self.cron = Path(root), [], []

    def __call__(self, exe, *args, profile=fleet.HERMES_PROFILE, timeout=120):
        self.calls.append((profile, args))
        if args[:2] == ("profile", "show"):
            home = self.root / "profiles" / args[2]
            if not home.is_dir():
                return subprocess.CompletedProcess(args, 1, b"", b"no such profile")
            return subprocess.CompletedProcess(args, 0, f"Profile: {args[2]}\nPath:    {home}\n".encode(), b"")
        if args[:2] == ("profile", "create"):
            (self.root / "profiles" / args[2]).mkdir(parents=True)
            return subprocess.CompletedProcess(args, 0, b"", b"")
        if args[:2] == ("cron", "list"):
            return subprocess.CompletedProcess(args, 0, "\n".join(self.cron).encode(), b"")
        if args[:2] == ("cron", "create"):
            self.cron.append(args[args.index("--name") + 1])
            return subprocess.CompletedProcess(args, 0, b"", b"")
        if args[:2] == ("cron", "edit"):
            return subprocess.CompletedProcess(args, 0, b"", b"")
        if args[:2] == ("cron", "remove") and args[2] in self.cron:
            self.cron.remove(args[2])
            return subprocess.CompletedProcess(args, 0, b"", b"")
        return super().__call__(exe, *args, timeout=timeout)


class DirectorProfileTest(TempDirTest):
    """Hermes directs the fleet from its own profile, `director`."""

    def test_hermes_commands_target_the_director(self):
        seen = []
        with mock.patch.object(fleet.subprocess, "run", side_effect=lambda argv, **kw: seen.append(argv)):
            fleet.hermes_cmd("hermes", "cron", "list")
            fleet.hermes_cmd("hermes", "profile", "list", profile="")
        self.assertEqual(seen, [["hermes", "-p", "director", "cron", "list"], ["hermes", "profile", "list"]])

    def test_profile_is_created_once(self):
        fake = ProfileHermes(self.tmp)
        with mock.patch.object(fleet, "hermes_cmd", fake):
            home, lines = fleet.ensure_director("hermes")
            self.assertEqual(home, self.tmp / "profiles" / "director")
            self.assertIn("+ profile director", lines[0])
            again, lines = fleet.ensure_director("hermes")
        self.assertEqual(again, home)
        self.assertIn("= profile director", lines[0])
        creates = [args for _, args in fake.calls if args[:2] == ("profile", "create")]
        self.assertEqual(len(creates), 1)
        self.assertIn("--no-skills", creates[0])
        self.assertEqual({p for p, _ in fake.calls}, {""})  # profile commands run without -p

    def test_hermes_without_profiles(self):
        with mock.patch.object(fleet, "hermes_cmd", FakeHermes()):
            home, lines = fleet.ensure_director("hermes")
        self.assertIsNone(home)
        self.assertIn("could not create the Hermes profile 'director': unsupported", lines[0])
        self.assertIn("hermes update", lines[1])

    def test_init_sets_up_the_director(self):
        (self.tmp / "key").write_text("private", encoding="utf-8")
        (self.tmp / "key.pub").write_text("ssh-ed25519 AAAA test", encoding="utf-8")
        ini = self.tmp / "fleet.ini"
        ini.write_text(f"[defaults]\nssh_key = {(self.tmp / 'key').as_posix()}\n"
                       f"secrets_dir = {(self.tmp / 'secrets').as_posix()}\n[vps1]\n", encoding="utf-8")
        fake = ProfileHermes(self.tmp / "hermes", {"model.provider": "openrouter", "model.default": "some/model"})
        with mock.patch.object(fleet, "HOME", self.tmp), mock.patch.object(fleet, "STATE_DIR", self.tmp / "state"), \
                mock.patch.object(fleet, "find_hermes", return_value="hermes"), \
                mock.patch.object(fleet, "hermes_cmd", fake):
            rc, out, _ = quietly(fleet.cmd_init, ini, argparse.Namespace(no_hermes=False))
        self.assertEqual(rc, 0)
        home = self.tmp / "hermes" / "profiles" / "director"
        self.assertEqual((home / "SOUL.md").read_bytes(), (REPO / "home" / "hermes" / "SOUL.md").read_bytes())
        for script in ("fleet_health.py", "fleet_pull.py", "fleet_report.py", "fleet_plan.py", "fleet_trends.py"):
            self.assertTrue((home / "scripts" / script).is_file(), script)
        self.assertEqual(fake.store["terminal.cwd"], fleet.REPO_ROOT.as_posix())
        self.assertEqual({p for p, args in fake.calls if args[0] == "config"}, {"director"})
        self.assertIn("model: openrouter / some/model", out)
        self.assertIn("hermes -p director model", out)

    def test_cron_jobs_of_an_older_version_get_todays_instructions(self):
        fake, cfg, a = ProfileHermes(self.tmp), make_cfg(self.tmp, "vps1"), argparse.Namespace(deliver="telegram")
        home = self.tmp / "profiles" / "director"
        (home / "cron").mkdir(parents=True)
        fleet.write_file(home / "cron" / "jobs.json", json.dumps({"jobs": [
            {"id": "abc1", "name": "fleet-week-plan", "prompt": "Plan the week, the old way."},
            {"id": "abc2", "name": "fleet-trends", "prompt": fleet.TRENDS_PROMPT},
            {"id": "abc3", "name": "fleet-health", "prompt": ""}]}))
        fake.cron = ["fleet-week-plan", "fleet-trends", "fleet-health"]
        with mock.patch.object(fleet, "find_hermes", return_value="hermes"), mock.patch.object(fleet, "hermes_cmd", fake):
            rc, out, _ = quietly(fleet.cmd_hermes_cron, cfg, a)
        self.assertEqual(rc, 0)
        self.assertEqual([args for _, args in fake.calls if args[:2] == ("cron", "edit")],
                         [("cron", "edit", "abc1", "--prompt", fleet.WEEK_PLAN_PROMPT)])
        self.assertIn("~ fleet-week-plan: new instructions (it keeps its time", out)
        self.assertIn("= fleet-trends already exists", out)
        self.assertIn("= fleet-health already exists", out)  # a script job has no instructions
        old = list(home.glob("fleet-week-plan.prompt.bak-*.txt"))
        self.assertEqual([p.read_text(encoding="utf-8") for p in old], ["Plan the week, the old way.\n"])

    def test_fleet_cmd_works_with_an_accent_in_the_windows_user_name(self):
        py, cli = "C:\\Users\\Zo\u00e9\\AppData\\Local\\Python\\python.exe", "C:\\Users\\Zo\u00e9\\hermes-fleet\\home\\bin\\fleet"
        self.assertEqual(fleet.cmd_shim(py, cli, "c:\\users\\zo\u00e9"),
                         '@echo off\r\n"%USERPROFILE%\\AppData\\Local\\Python\\python.exe" '
                         '"%USERPROFILE%\\hermes-fleet\\home\\bin\\fleet" %*\r\n')
        plain = ("C:\\Python313\\python.exe", "C:\\Users\\Sam\\hermes-fleet\\home\\bin\\fleet")
        self.assertEqual(fleet.cmd_shim(*plain, "C:\\Users\\Sam"), f'@echo off\r\n"{plain[0]}" "{plain[1]}" %*\r\n')
        elsewhere = fleet.cmd_shim(plain[0], "D:\\Vid\u00e9os\\100%\\fleet", "C:\\Users\\Sam")
        self.assertEqual(elsewhere, '@echo off\r\nchcp 65001 >nul\r\n"C:\\Python313\\python.exe" "D:\\Vid\u00e9os\\100%%\\fleet" %*\r\n')

    def test_a_pipe_on_windows_gets_utf8(self):
        for windows, env, want in ((True, {}, "utf-8"), (True, {"PYTHONIOENCODING": "cp1252"}, "cp1252"), (False, {}, "cp1252")):
            out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
            with mock.patch.object(fleet, "IS_WINDOWS", windows), mock.patch.dict(os.environ, env), \
                    mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", out):
                if not env:
                    os.environ.pop("PYTHONIOENCODING", None)
                fleet.utf8_output()
            self.assertEqual((out.encoding, out.errors), (want, "replace"))

    def test_cron_jobs_belong_to_the_director(self):
        fake, cfg, a = ProfileHermes(self.tmp), make_cfg(self.tmp, "vps1"), argparse.Namespace(deliver="telegram")
        with mock.patch.object(fleet, "find_hermes", return_value="hermes"), mock.patch.object(fleet, "hermes_cmd", fake):
            with self.assertRaisesRegex(fleet.FleetError, "run `fleet init` first"):
                fleet.cmd_hermes_cron(cfg, a)
            (self.tmp / "profiles" / "director").mkdir(parents=True)
            fake.cron = ["fleet-health", "fleet-daily-report"]  # made by an older fleet
            rc, out, _ = quietly(fleet.cmd_hermes_cron, cfg, a)
            self.assertEqual(rc, 0)
            self.assertIn("- fleet-daily-report (replaced by fleet-report)", out)
            self.assertEqual(fake.cron, ["fleet-health", "fleet-pull", "fleet-report", "fleet-plan", "fleet-boxoffice",
                                         "fleet-week-plan", "fleet-trends", "fleet-niches"])
            self.assertIn("= fleet-health already exists", quietly(fleet.cmd_hermes_cron, cfg, a)[1])
        self.assertEqual({p for p, args in fake.calls if args[0] == "cron"}, {"director"})
        creates = {args[args.index("--name") + 1]: args for _, args in fake.calls if args[:2] == ("cron", "create")}
        self.assertEqual(creates["fleet-report"][2:6], ("0 9 * * *", "--no-agent", "--script", "fleet_report.py"))
        self.assertEqual(creates["fleet-plan"][2:6], ("every 1h", "--no-agent", "--script", "fleet_plan.py"))
        week = creates["fleet-week-plan"]
        self.assertEqual(week[2], "0 10 * * 0")
        self.assertIn("fleet plan import", week[3])
        self.assertIn("Do not approve anything yourself", week[3])
        self.assertIn("fleet-ops", week)
        trends = creates["fleet-trends"]  # an agent job that sleeps unless its script finds something to pitch
        self.assertEqual(trends[2], "0 8,13,18 * * *")
        self.assertIn("fleet trends pitch", trends[3])
        self.assertIn("Never say go or shift yourself", trends[3])
        self.assertIn("--swap", trends[3])
        self.assertEqual(trends[trends.index("--script") + 1], "fleet_trends.py")
        self.assertNotIn("--no-agent", trends)
        scripts = self.tmp / "profiles" / "director" / "scripts"
        self.assertIn("'plan', 'run', '--quiet'", (scripts / "fleet_plan.py").read_text(encoding="utf-8"))
        self.assertIn("['trends', 'look', '--wake']", (scripts / "fleet_trends.py").read_text(encoding="utf-8"))
        self.assertIn("['report']", (scripts / "fleet_report.py").read_text(encoding="utf-8"))


class SoundPackTest(TempDirTest):
    MP3 = b"ID3\x04" + bytes(40)

    def pack(self, files: dict) -> Path:
        import zipfile
        src = self.tmp / "pack.zip"
        with zipfile.ZipFile(src, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)
        return src

    def test_only_the_studios_sounds_go_in(self):
        src = self.pack({"pack/way-slam.mp3": self.MP3, "../../lot-done.mp3": self.MP3, "..\\lab-air.mp3": b"\xff\xfb" + bytes(9),
                         "README.txt": b"hello", "evil.mp3": self.MP3, "lot-fail.mp3": b"<html>", "lab-ON.mp3": self.MP3})
        folder = self.tmp / "own" / "sounds"
        self.assertEqual(fleet.add_sounds(folder, src), 3)
        self.assertEqual({p.name for p in folder.iterdir()}, {"way-slam.mp3", "lot-done.mp3", "lab-air.mp3"})
        self.assertEqual({p.name for p in self.tmp.iterdir()}, {"pack.zip", "own"})  # nothing outside the folder
        self.assertEqual(set(fleet.own_sounds(folder)), {"way-slam", "lot-done", "lab-air"})
        other = self.tmp / "other"  # a folder is a pack too
        self.assertEqual(fleet.add_sounds(other, folder), 3)

    def test_a_pack_that_is_none(self):
        bad = self.tmp / "bad.zip"
        bad.write_bytes(b"not a zip")
        for src in (bad, self.tmp / "gone.zip", self.pack({"README.txt": b"hello"})):
            with self.assertRaises(fleet.FleetError):
                fleet.add_sounds(self.tmp / "sounds", src)
        self.assertFalse((self.tmp / "sounds").exists())

    def test_the_studio_plays_the_pack_first(self):
        folder = self.tmp / "sounds"
        usual = fleet.studio_files()
        self.assertEqual(fleet.studio_files(folder), usual)  # no pack: nothing changes
        self.assertNotIn(b"window.FLEET_SOUNDS =", usual["/studio-data.js"][0])
        fleet.add_sounds(folder, self.pack({"lot-done.mp3": self.MP3, "way-slam.mp3": self.MP3}))
        files = fleet.studio_files(folder)
        self.assertEqual(files["/sounds/lot-done.mp3"], (self.MP3, "audio/mpeg"))
        self.assertEqual(files["/sounds/way-slam.mp3"], (self.MP3, "audio/mpeg"))
        self.assertEqual(files["/sounds/lot-fail.mp3"], usual["/sounds/lot-fail.mp3"])
        self.assertTrue(files["/studio-data.js"][0].startswith(
            b'window.FLEET_STUDIO_LIVE = true;\nwindow.FLEET_SOUNDS = ["lot-done", "way-slam"];\n'))

    def test_every_name_the_pages_ask_for_can_be_in_a_pack(self):
        studio = fleet.STUDIO_DIR
        names = re.findall(r'\["([a-z0-9-]+)", [\d.]+\]', re.search(
            r"const WAYS = \{(.*?)\};", (studio / "airlock.js").read_text(encoding="utf-8"), re.S).group(1))
        self.assertGreater(len(names), 20)
        for room in ("stage", "zeppelin", "boxoffice", "biplane"):
            own = re.search(r"const OWN = \{([^}]*)\}", (studio / f"{room}.html").read_text(encoding="utf-8")).group(1)
            names += re.findall(r':\s*"([a-z0-9-]+)"', own)
        for name in names:
            self.assertRegex(f"{name}.mp3", fleet.SOUND_NAME.pattern + r"\Z")

    def test_fleet_sounds(self):
        cfg = make_cfg(self.tmp, "vps1")
        cfg.path = self.tmp / "conf" / "fleet.ini"

        def run(action, source=None):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(fleet.cmd_sounds(cfg, argparse.Namespace(action=action, source=source)), 0)
            return out.getvalue()

        self.assertIn("usual sounds", run("list"))
        self.assertIn("Added 1 sound(s)", run("add", str(self.pack({"way-slam.mp3": self.MP3}))))
        self.assertIn("way-slam", run("list"))
        self.assertIn("Removed 1 sound(s)", run("remove"))
        self.assertIn("usual sounds", run("list"))
        with self.assertRaises(fleet.FleetError):
            run("add")


class HermesSettingsTest(unittest.TestCase):
    def test_merge_and_idempotence(self):
        skills = (REPO / "home" / "hermes" / "skills").as_posix()
        fake = FakeHermes({"skills.external_dirs": ["/mine"], "terminal.timeout": 1800,
                           "approvals.deny": ["my rule"], "model.default": "something-else"})
        with mock.patch.object(fleet, "hermes_cmd", fake):
            report = fleet.apply_hermes_settings("hermes", "/repo")
            self.assertEqual(fake.store["skills.external_dirs"], ["/mine", skills])
            self.assertEqual(fake.store["terminal.timeout"], 1800)
            self.assertEqual(fake.store["terminal.cwd"], "/repo")
            deny = fake.store["approvals.deny"]
            self.assertEqual((deny[0], len(deny)), ("my rule", 7))
            for cmd in ("fleet allow everything", r"C:\Users\me\bin\fleet.cmd allow on"):  # only the owner turns it on
                self.assertTrue(any(fnmatch.fnmatchcase(cmd, d) for d in deny), cmd)
            for cmd in ("fleet allow", "fleet allow off"):
                self.assertFalse(any(fnmatch.fnmatchcase(cmd, d) for d in deny), cmd)
            for secret in ("cat ~/.hermes/.env", "cat ~/.hermes/profiles/director/.env",
                           r"type %LOCALAPPDATA%\hermes\profiles\director\.env", "cat ~/.config/fleet/secrets/vps1/claude.env"):
                self.assertTrue(any(fnmatch.fnmatchcase(secret, d) for d in deny), secret)
            self.assertFalse(any(fnmatch.fnmatchcase("fleet status", d) for d in deny))
            self.assertEqual(fake.store["skills.auto_load"], ["fleet-ops"])
            self.assertTrue(any("terminal.cwd" in line for line in report))
            fake.sets.clear()
            fleet.apply_hermes_settings("hermes", "/repo")
            self.assertEqual(fake.sets, [])

    def test_model_is_left_to_the_owner(self):
        fake = FakeHermes({"terminal.timeout": 60, "model.provider": "openrouter", "model.default": "some/model"})
        with mock.patch.object(fleet, "hermes_cmd", fake):
            fleet.apply_hermes_settings("hermes", "/repo")
        self.assertEqual(fake.store["terminal.timeout"], 900)
        self.assertEqual((fake.store["model.provider"], fake.store["model.default"]), ("openrouter", "some/model"))
        self.assertFalse([k for k in fake.sets if k.startswith("model.")])

    def test_hermes_model(self):
        for store, want in (({}, ""), ({"model.default": "some/model"}, "some/model"),
                            ({"model.provider": "nous", "model.default": "hermes-x"}, "nous / hermes-x")):
            with mock.patch.object(fleet, "hermes_cmd", FakeHermes(store)):
                self.assertEqual(fleet.hermes_model("hermes"), want)


class AllowTest(TempDirTest):
    """Allow everything mode: Hermes stops asking, topics and proposals count as approved, and what
    cannot be undone stays with the owner."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1")
        self.cfg.nodes["vps1"].channels = "Cooking"
        self.cfg.path.write_text("", encoding="utf-8")
        self.fake = FakeHermes({"approvals.mode": "smart", "approvals.deny": ["my rule"],
                                "approvals.tools": {"send_message": "ask", "mcp__hostinger*delete*": "deny"}})

    def allow(self, action="status", again=False, as_json=False, hermes="hermes"):
        with mock.patch.object(fleet, "hermes_cmd", self.fake), mock.patch.object(fleet, "find_hermes", lambda: hermes):
            return quietly(fleet.cmd_allow, self.cfg, argparse.Namespace(action=action, again=again, json=as_json))[1]

    def test_on_and_off_put_hermes_back(self):
        self.assertIn("is off", self.allow())
        self.assertFalse(fleet.allow_on(self.cfg))
        out = self.allow("everything")
        self.assertIn("Allow everything mode is ON", out)
        self.assertIn("Deleting a video", out)
        self.assertTrue(fleet.allow_on(self.cfg))
        store = self.fake.store
        self.assertEqual(store["approvals.mode"], "off")
        tools = store["approvals.tools"]
        self.assertEqual((tools["send_message"], tools["mcp__hostinger*delete*"]), ("ask", "deny"))  # theirs, never loosened
        for call in ("mcp__hostinger_1__VPS_recreateVirtualMachineV1", "mcp__hostinger_2__vps_restoresnapshotv1"):
            self.assertTrue(any(v == "ask" and fnmatch.fnmatch(call.lower(), k) for k, v in tools.items()), call)
        self.assertFalse(any(fnmatch.fnmatch("mcp__hostinger_1__vps_getmetricsv1", k) for k in tools))
        deny = store["approvals.deny"]
        for cmd in ("fleet exec vps1 --root -- rm -rf /", "fleet exec all -- mkfs.ext4 /dev/sda1", "fleet videos bin --empty --yes"):
            self.assertTrue(any(fnmatch.fnmatchcase(cmd, d) for d in deny), cmd)
        for cmd in ("fleet status", "fleet exec vps1 -- df -h", "fleet videos delete vps1 abc --yes", "fleet plan approve all"):
            self.assertFalse(any(fnmatch.fnmatchcase(cmd, d) for d in deny), cmd)
        self.assertIn("already on", self.allow("on"))
        self.assertEqual(json.loads(self.allow(as_json=True))["on"], True)
        self.assertIn("is ON", self.allow("show"))
        out = self.allow("off")
        self.assertIn("back to smart", out)
        self.assertFalse(fleet.allow_on(self.cfg))
        self.assertEqual(store["approvals.mode"], "smart")
        self.assertEqual(store["approvals.deny"], ["my rule", *fleet.ALLOW_GUARD])
        self.assertEqual(store["approvals.tools"], {"send_message": "ask", "mcp__hostinger*delete*": "deny"})
        self.assertIn("already off", self.allow("off"))

    def test_a_rule_hermes_does_not_keep_leaves_it_asking(self):
        real = self.fake.__call__

        def broken(exe, *args, **kw):
            if args[:3] == ("config", "set", "approvals.tools"):
                self.fake.store["approvals.tools"] = args[3]  # kept as text: not a rule set
                return subprocess.CompletedProcess(args, 0, b"", b"")
            return real(exe, *args, **kw)
        with mock.patch.object(fleet, "hermes_cmd", broken), mock.patch.object(fleet, "find_hermes", lambda: "hermes"):
            with self.assertRaisesRegex(fleet.FleetError, "did not keep approvals.tools"):
                quietly(fleet.cmd_allow, self.cfg, argparse.Namespace(action="everything", again=False, json=False))
        self.assertEqual(self.fake.store["approvals.mode"], "smart")
        self.assertFalse(fleet.allow_on(self.cfg))

    def test_without_hermes_and_a_broken_file(self):
        out = self.allow("everything", hermes=None)
        self.assertIn("fleet allow everything --again", out)
        self.assertTrue(fleet.allow_on(self.cfg))
        self.assertEqual(self.fake.sets, [])
        self.allow("everything", again=True)
        self.assertEqual(self.fake.store["approvals.mode"], "off")
        self.allow("off")
        self.assertEqual(self.fake.store["approvals.mode"], "smart")
        fleet.allow_file(self.cfg).write_text("{not json", encoding="utf-8")
        self.assertFalse(fleet.allow_on(self.cfg))
        fleet.allow_file(self.cfg).write_text('{"on": "yes"}', encoding="utf-8")
        self.assertFalse(fleet.allow_on(self.cfg))

    def off_without_hermes(self):
        with mock.patch.object(fleet, "hermes_cmd", self.fake), mock.patch.object(fleet, "find_hermes", lambda: None):
            return quietly(fleet.cmd_allow, self.cfg, argparse.Namespace(action="off", again=False, json=False))

    def test_off_without_hermes_remembers_what_to_put_back(self):
        self.allow("everything")
        mine = dict(self.fake.store)
        rc, out, err = self.off_without_hermes()
        self.assertEqual(rc, 1)
        self.assertIn("plan topics and proposals wait for your yes", out)
        self.assertNotIn("Hermes asks", out)
        self.assertIn("its own settings were not put back", err)
        self.assertFalse(fleet.allow_on(self.cfg))                # topics and proposals wait again at once
        self.assertEqual(self.fake.store, mine)                   # and Hermes is as the mode left it
        self.assertIn("still runs a command without asking", self.allow())
        self.assertEqual(json.loads(self.allow(as_json=True))["on"], False)
        self.assertEqual(self.off_without_hermes()[0], 1)         # said again: still not put back
        out = self.allow("off")                                   # Hermes is found again
        self.assertIn("back to smart", out)
        self.assertEqual(self.fake.store["approvals.mode"], "smart")
        self.assertEqual(self.fake.store["approvals.deny"], ["my rule", *fleet.ALLOW_GUARD])
        self.assertEqual(self.fake.store["approvals.tools"], {"send_message": "ask", "mcp__hostinger*delete*": "deny"})
        self.assertIn("already off", self.allow("off"))
        self.assertIn("Turn it on", self.allow())

    def test_on_again_after_an_off_without_hermes_keeps_the_first_memory(self):
        self.allow("everything")
        self.off_without_hermes()
        self.assertIn("is ON", self.allow("everything"))
        self.assertEqual(fleet.load_allow(self.cfg)["mode_before"], "smart")
        self.assertIn("back to smart", self.allow("off"))
        self.assertEqual(self.fake.store["approvals.mode"], "smart")
        self.assertEqual(self.fake.store["approvals.deny"], ["my rule", *fleet.ALLOW_GUARD])
        self.assertEqual(self.fake.store["approvals.tools"], {"send_message": "ask", "mcp__hostinger*delete*": "deny"})

    def test_plan_topics_are_approved_as_they_are_added(self):
        day = (fleet.datetime.now().date() + fleet.timedelta(days=2)).isoformat()

        def add(title, time):
            a = argparse.Namespace(action="add", args=[], week=None, status=None, channel="Cooking", day=day, time=time,
                                   title=title, brief="Make it.", quiet=False, dry_run=False, json=False)
            return quietly(fleet.cmd_plan, self.cfg, a)[1]
        self.assertIn("wait for the owner's yes", add("Bread", "09:00"))
        self.allow("everything")
        out = add("Soup", "10:00")
        self.assertIn("approved by allow everything mode", out)
        items = {i["title"]: i for i in fleet.load_plan(self.cfg)["items"]}
        self.assertEqual((items["Bread"]["status"], items["Soup"]["status"]), ("draft", "approved"))
        self.assertEqual(items["Soup"]["approved_by"], "allow everything mode")
        self.allow("off")
        self.assertIn("wait for the owner's yes", add("Rice", "11:00"))

    def test_what_a_proposal_may_do(self):
        self.assertTrue(fleet.allow_covers({"op": "off", "kind": "tool", "name": "WebSearch"}))
        self.assertTrue(fleet.allow_covers({"op": "relay", "what": "vps1", "to": ["vps2"]}))
        self.assertFalse(fleet.allow_covers({"op": "remove", "kind": "skill", "name": "hook-writer"}))
        self.assertFalse(fleet.allow_covers({"op": "off", "kind": "order", "name": "Glasses"}))


class ShimTest(TempDirTest):
    def test_windows_shims(self):
        with mock.patch.object(fleet, "IS_WINDOWS", True):
            made = fleet.install_shims(self.tmp / "bin")
        self.assertEqual(len(made), 2)
        sh = (self.tmp / "bin" / "fleet").read_bytes()
        cmd = (self.tmp / "bin" / "fleet.cmd").read_bytes()
        self.assertTrue(sh.startswith(b"#!/bin/sh\nexec "))
        self.assertNotIn(b"\r\n", sh)
        self.assertTrue(cmd.startswith(b"@echo off\r\n"))
        self.assertIn(b"%*", cmd)

    @unittest.skipUnless(POSIX, "symlinks need extra rights on Windows")
    def test_posix_symlink(self):
        fleet.install_shims(self.tmp / "bin")
        fleet.install_shims(self.tmp / "bin")  # a second run replaces the link
        link = self.tmp / "bin" / "fleet"
        self.assertTrue(link.is_symlink())
        self.assertEqual(link.resolve(), CLI.resolve())


# --------------------------------------------------------------------------- studio

def ran(code: int = 0, out: bytes = b"", err: bytes = b"") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=out, stderr=err)


def step(*content) -> str:
    """One assistant message of a Claude Code transcript."""
    return json.dumps({"type": "assistant", "message": {"content": list(content)}})


class FakeStudioServer:
    def __init__(self, host, port, handler, looked):
        self.server_address = (host, port)
        self.handler, self.looked, self.closed = handler, looked, False

    def serve_forever(self, poll_interval=0.5):
        self.looked.wait(5)  # the first look at the VPSs has happened
        raise KeyboardInterrupt

    def server_close(self):
        self.closed = True


class FakeTimer:
    def __init__(self, delay, fn):
        self.fn, self.daemon = fn, False

    def start(self):
        self.fn()


class StudioTest(TempDirTest):
    def worker_output(self) -> bytes:
        jobs = [{"id": "job-a", "state": "running", "channel": "Space Facts"}, {"id": "job-b", "state": "inbox"}]
        return "\n".join([
            "Welcome to Ubuntu 24.04 LTS",
            json.dumps(healthy()),
            json.dumps(jobs),
            '{"cut": ',
            json.dumps({"kind": "tool", "name": "Bash", "detail": "Render the video", "id": "job-a", "mtime": 1}),
            json.dumps({"kind": "text", "text": "Writing the script", "id": "job-c", "mtime": 2}),
            json.dumps({"kind": "other", "id": "job-d"}),
        ]).encode("utf-8") + b"\n"

    def test_parse_studio_keeps_the_json_and_skips_the_rest(self):
        status, jobs, activity = fleet.parse_studio(self.worker_output())
        self.assertEqual(status["queue"]["inbox"], 0)
        self.assertEqual([j["id"] for j in jobs], ["job-a", "job-b"])
        self.assertEqual(sorted(activity), ["job-a", "job-c"])
        self.assertEqual(activity["job-a"]["detail"], "Render the video")
        self.assertEqual(fleet.parse_studio(b""), (None, [], {}))

    def test_studio_node(self):
        cfg = make_cfg(self.tmp, "vps1", channels="Space Facts, History")
        n = cfg.nodes["vps1"]
        with mock.patch.object(fleet, "remote", return_value=ran(0, self.worker_output())):
            got = fleet.studio_node(cfg, n)
        self.assertEqual((got["name"], got["channels"], got["sessions"]), ("vps1", ["Space Facts", "History"], 1))
        self.assertTrue(got["reachable"] and got["status"]["reachable"])
        self.assertEqual((len(got["jobs"]), sorted(got["activity"])), (2, ["job-a", "job-c"]))
        timeout = ran(255, err=b"ssh: connect to host vps1 port 22: Connection timed out\n")
        with mock.patch.object(fleet, "remote", return_value=timeout):
            got = fleet.studio_node(cfg, n)
        self.assertFalse(got["reachable"])
        self.assertIn("Connection timed out", got["error"])
        with mock.patch.object(fleet, "remote", return_value=ran(0, b"[]\n")):
            self.assertEqual(fleet.studio_node(cfg, n)["error"], "worker returned no status (run fleet sync)")

    def test_snapshot_lists_every_enabled_vps_in_order(self):
        cfg = make_cfg(self.tmp, "vps1", "vps2", "vps3")
        cfg.nodes["vps3"].enabled = False

        def look(cfg_, n):
            if n.name == "vps2":
                raise RuntimeError("no route to vps2")
            return dict(fleet.studio_base(n), reachable=True, status=healthy(), jobs=[], activity={})

        with mock.patch.object(fleet, "studio_node", side_effect=look):
            snap = fleet.studio_snapshot(cfg, 20)
        self.assertEqual([x["name"] for x in snap["nodes"]], ["vps1", "vps2"])
        self.assertEqual((snap["every"], snap["fleet_version"]), (20, fleet.VERSION))
        self.assertEqual(snap["nodes"][1], dict(fleet.studio_base(cfg.nodes["vps2"]), reachable=False,
                                                error="no route to vps2"))
        self.assertEqual(snap["screenings"], [])  # nothing collected yet
        self.assertEqual((snap["ideas"][0]["title"], snap["ideas_starter"]), ("Post everywhere", True))
        self.assertEqual(snap["ideas"][-1]["status"], "built")  # the trend looker: the zeppelin
        self.assertEqual((snap["trends"]["key"], snap["trends"]["pitches"]), (False, []))
        json.dumps(snap)

    @unittest.skipUnless(POSIX and shutil.which("jq"), "the VPS side runs on Linux, with jq")
    def test_activity_is_the_last_step_of_the_transcript(self):
        def last(*lines):
            r = subprocess.run(["jq", "-cR", fleet.STUDIO_ACTIVITY_JQ], input=("\n".join(lines) + "\n").encode(),
                               capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            got = [json.loads(x) for x in r.stdout.decode("utf-8").splitlines() if x.strip()]
            return got[-1] if got else None

        render = {"type": "tool_use", "name": "Bash",
                  "input": {"command": "ffmpeg -i a.mp4 b.mp4", "description": "Render the video"}}
        self.assertEqual(last('of a line cut in half"}', json.dumps({"type": "system", "subtype": "init"}),
                              step({"type": "text", "text": "Planning"}),
                              step({"type": "text", "text": "Rendering"}, render),
                              json.dumps({"type": "user", "message": {"content": [{"type": "tool_result"}]}}),
                              json.dumps({"type": "result", "subtype": "success"})),
                         {"kind": "tool", "name": "Bash", "detail": "Render the video"})
        self.assertEqual(last(step({"type": "text", "text": "x" * 1000})), {"kind": "text", "text": "x" * 300})
        write = {"type": "tool_use", "name": "Write", "input": {"file_path": "/w/script.md", "content": "..."}}
        self.assertEqual(last(step(write))["detail"], "/w/script.md")
        self.assertIsNone(last(json.dumps({"type": "result"}), step({"type": "thinking", "thinking": "hm"})))

    @unittest.skipUnless(POSIX and shutil.which("bash") and shutil.which("jq"), "needs bash and jq")
    def test_studio_script_over_the_local_transport(self):
        cfg = make_cfg(self.tmp, "vps1")
        n = cfg.nodes["vps1"]
        root = Path(fleet.root_of(cfg, n))
        worker = root / "app" / "worker" / "fleet-worker"
        worker.parent.mkdir(parents=True)
        worker.write_text("#!/bin/bash\ncase \"$1\" in\n"
                          f"  status) echo '{json.dumps(healthy())}' ;;\n"
                          "  jobs) echo '[{\"id\": \"job-a\", \"state\": \"running\"}]' ;;\nesac\n", encoding="utf-8")
        worker.chmod(0o755)
        (root / "jobs" / "running").mkdir(parents=True)
        for job in ("job-a", "job-b"):  # job-b has no transcript yet
            (root / "jobs" / "running" / f"{job}.json").write_text("{}", encoding="utf-8")
        logs = root / "work" / "job-a" / "logs"
        logs.mkdir(parents=True)
        render = {"type": "tool_use", "name": "Bash", "input": {"command": "ffmpeg", "description": "Render the video"}}
        (logs / "transcript.jsonl").write_text(json.dumps({"type": "system"}) + "\n" + step(render) + "\n",
                                               encoding="utf-8")
        got = fleet.studio_node(cfg, n)
        self.assertTrue(got["reachable"], got)
        self.assertEqual(got["jobs"], [{"id": "job-a", "state": "running"}])
        self.assertEqual(list(got["activity"]), ["job-a"])
        act = got["activity"]["job-a"]
        self.assertEqual((act["kind"], act["name"], act["detail"]), ("tool", "Bash", "Render the video"))
        self.assertIsInstance(act["mtime"], int)

    def test_host_check(self):
        for host in ("127.0.0.1:8740", "127.0.0.1", "localhost:8740", "LOCALHOST", "[::1]:8740", "::1"):
            self.assertTrue(fleet.studio_host_ok(host, fleet.LOOPBACK_NAMES), host)
        for host in ("", "evil.example", "evil.example:8740", "127.0.0.1.evil.example", "[::1", "my-pc:8740"):
            self.assertFalse(fleet.studio_host_ok(host, fleet.LOOPBACK_NAMES), host)
        tailnet = {"100.101.102.103", "my-pc.tailnet-name.ts.net", "my-pc"}
        for host in ("my-pc:8740", "My-PC.tailnet-name.ts.net:8740", "100.101.102.103:8740"):
            self.assertTrue(fleet.studio_host_ok(host, tailnet), host)
        self.assertFalse(fleet.studio_host_ok("127.0.0.1:8740", tailnet))

    def serve(self, snapshot, media_root=None) -> int:
        files = {"/": (b"<p>page</p>", "text/html; charset=utf-8"), "/app.js": (b"go()", "text/javascript; charset=utf-8")}
        handler = fleet.studio_handler(files, {"snapshot": snapshot}, threading.Lock(), fleet.LOOPBACK_NAMES, media_root)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_address[1]

    def get(self, port, path, method="GET", host=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            c.request(method, path, headers=dict({"Host": host} if host else {}, **(headers or {})))
            r = c.getresponse()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
        finally:
            c.close()

    def test_server_answers_only_to_this_computer(self):
        snap = {"generated_at": "2026-01-01T00:00:00Z", "every": 20, "fleet_version": fleet.VERSION, "nodes": []}
        port = self.serve(snap)
        code, headers, body = self.get(port, "/")
        self.assertEqual((code, body), (200, b"<p>page</p>"))
        self.assertTrue(headers["content-type"].startswith("text/html"))
        self.assertEqual((headers["cache-control"], headers["x-content-type-options"]), ("no-store", "nosniff"))
        code, headers, body = self.get(port, "/api/studio?t=1")
        self.assertEqual((code, headers["content-type"], json.loads(body)), (200, "application/json", snap))
        self.assertEqual(self.get(port, "/", method="HEAD")[::2], (200, b""))
        code, headers, body = self.get(port, "/app.js")
        self.assertEqual((code, headers["content-type"], body), (200, "text/javascript; charset=utf-8", b"go()"))
        self.assertEqual(self.get(port, "/nope")[0], 404)
        self.assertEqual(self.get(port, "/", host=f"localhost:{port}")[0], 200)
        for host in ("evil.example", f"evil.example:{port}", f"127.0.0.1.evil.example:{port}"):
            code, _, body = self.get(port, "/api/studio", host=host)
            self.assertEqual(code, 403, host)
            self.assertNotIn(b"generated_at", body)

    def screening_lot(self):
        """A results folder as fleet pull leaves it: an index, and each job's output folder."""
        cfg = make_cfg(self.tmp, "vps1", "vps2")
        lines = []

        def job(node, jid, files, **kw):
            for name, data in files.items():
                p = cfg.results_dir / node / jid / "output" / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            lines.append(json.dumps(dict({"node": node, "id": jid, "state": "done", "channel": "Space Facts",
                                          "title": "Title of " + jid, "finished_at": "2026-01-01T00:00:00Z"}, **kw)))

        job("vps1", "job-a", {"final.mp4": b"0123456789", "thumb.png": b"png"})
        job("vps1", "job-b", {"raw take.mp4": b"x" * 50, "renders/video.mp4": b"small", "frames/f001.png": b"f"})
        job("vps2", "job-c", {"script.md": b"# no video"})
        job("vps2", "job-d", {"final.mp4": b"v"}, state="failed")
        job("vps2", "job-e", {"final.mp4": b"v"}, pull_error="timed out")
        job("vps2", "job-f", {"a.mp4": b"a", "b.webm": b"bbbb", "Cover Art.jpg": b"j", ".hidden.mp4": b"h" * 99})
        lines.insert(1, "not json")
        lines.append(lines[0])  # pulled twice: listed once
        (cfg.results_dir / "index.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return cfg

    def test_screenings_are_the_newest_videos_collected(self):
        cfg = self.screening_lot()
        got = fleet.studio_screenings(cfg)
        self.assertEqual([(s["node"], s["id"]) for s in got], [("vps1", "job-a"), ("vps2", "job-f"), ("vps1", "job-b")])
        a, f, b = got
        self.assertEqual((a["video"], a["poster"], a["bytes"], a["title"], a["channel"]),
                         ("media/vps1/job-a/final.mp4", "media/vps1/job-a/thumb.png", 10, "Title of job-a", "Space Facts"))
        self.assertEqual((f["video"], f["poster"]), ("media/vps2/job-f/b.webm", "media/vps2/job-f/Cover%20Art.jpg"))
        self.assertEqual((b["video"], b["poster"]), ("media/vps1/job-b/renders/video.mp4", None))
        self.assertEqual(len(fleet.studio_screenings(cfg, limit=1)), 1)
        self.assertEqual(fleet.studio_screenings(make_cfg(self.tmp / "none")), [])

    def test_media_serves_collected_videos_and_nothing_else(self):
        cfg = self.screening_lot()
        outside = cfg.results_dir / "secret.mp4"
        outside.write_bytes(b"secret")
        if POSIX:  # a link out of the job's folder is not followed
            (cfg.results_dir / "vps1" / "job-a" / "output" / "link.mp4").symlink_to(outside)
        port = self.serve({"nodes": []}, media_root=cfg.results_dir)
        url = "/media/vps1/job-a/final.mp4"
        code, headers, body = self.get(port, url)
        self.assertEqual((code, body, headers["content-type"], headers["accept-ranges"]), (200, b"0123456789", "video/mp4", "bytes"))
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        code, headers, body = self.get(port, url, headers={"Range": "bytes=2-5"})
        self.assertEqual((code, body, headers["content-range"]), (206, b"2345", "bytes 2-5/10"))
        self.assertEqual(self.get(port, url, headers={"Range": "bytes=7-"})[2], b"789")
        self.assertEqual(self.get(port, url, headers={"Range": "bytes=-3"})[2], b"789")
        code, headers, _ = self.get(port, url, headers={"Range": "bytes=10-"})
        self.assertEqual((code, headers["content-range"]), (416, "bytes */10"))
        self.assertEqual(self.get(port, url, headers={"Range": "lines=1-2"})[0], 416)
        self.assertEqual(self.get(port, url, method="HEAD")[::2], (200, b""))
        self.assertEqual(self.get(port, "/media/vps1/job-b/renders/video.mp4")[2], b"small")
        self.assertEqual(self.get(port, "/media/vps2/job-f/Cover%20Art.jpg")[1]["content-type"], "image/jpeg")
        for bad in ("/media/vps1/job-a/../../secret.mp4", "/media/vps1/job-a/..%2F..%2Fsecret.mp4",
                    "/media/vps1/job-a/%2e%2e/%2e%2e/secret.mp4", "/media/../secret.mp4", "/media/vps2/job-c/script.md",
                    "/media/vps1/job-a/link.mp4", "/media/vps1/job-a/missing.mp4", "/media/vps1/job-b/frames",
                    "/media/vps1/job-a/thumb.png/x.mp4", "/media/VPS1/job-a/final.mp4", "/media/vps1/.job-a/final.mp4",
                    "/media/vps2/job-f/.hidden.mp4", "/media/vps1/job-a"):
            code, _, body = self.get(port, bad)
            self.assertEqual(code, 404, bad)
            self.assertNotIn(b"secret", body)
        self.assertEqual(self.get(port, url, host="evil.example")[0], 403)
        self.assertEqual(self.get(self.serve({"nodes": []}), url)[0], 404)  # no results folder, no media

    def test_a_busy_port_is_refused(self):
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES)
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            with self.assertRaises(OSError):
                fleet.studio_server("127.0.0.1", busy.getsockname()[1], handler).server_close()
        cfg = make_cfg(self.tmp, "vps1")
        with mock.patch.object(fleet, "studio_server", side_effect=OSError(98, "Address already in use")):
            with self.assertRaisesRegex(fleet.FleetError, "pick another with --port"):
                fleet.cmd_studio(cfg, self.args())

    def test_pages(self):
        board = fleet.STUDIO_PAGE.read_text(encoding="utf-8")
        self.assertTrue(board.startswith("<title>Hermes Fleet Studio</title>"))
        self.assertNotRegex(board, r"(?i)<!doctype|<(html|head|body)[\s>]")  # a fragment, for the preview too
        pixel = (fleet.STUDIO_DIR / "pixel.html").read_text(encoding="utf-8")
        self.assertTrue(pixel.lower().startswith("<!doctype html>"))
        shared = (fleet.STUDIO_DIR / "studio-data.js").read_text(encoding="utf-8")
        lab = (fleet.STUDIO_DIR / "lab.html").read_text(encoding="utf-8")
        airlock = (fleet.STUDIO_DIR / "airlock.js").read_text(encoding="utf-8")
        stage = (fleet.STUDIO_DIR / "stage.html").read_text(encoding="utf-8")
        zeppelin = (fleet.STUDIO_DIR / "zeppelin.html").read_text(encoding="utf-8")
        boxoffice = (fleet.STUDIO_DIR / "boxoffice.html").read_text(encoding="utf-8")
        biplane = (fleet.STUDIO_DIR / "biplane.html").read_text(encoding="utf-8")
        self.assertTrue(boxoffice.lower().startswith("<!doctype html>"))
        self.assertTrue(biplane.lower().startswith("<!doctype html>"))
        self.assertTrue(lab.lower().startswith("<!doctype html>"))
        self.assertTrue(stage.lower().startswith("<!doctype html>"))
        self.assertTrue(zeppelin.lower().startswith("<!doctype html>"))
        for page in (board, pixel):  # the shared script comes first, and the views link to each other
            self.assertLess(page.index('<script src="studio-data.js"></script>'), page.index("FleetStudio"))
        self.assertIn('href="pixel.html"', board)
        self.assertIn('href="index.html"', pixel)
        for page in (board, pixel, lab, stage, zeppelin, boxoffice, biplane):  # every view reaches a room through the airlock
            self.assertIn('<script src="airlock.js"></script>', page)
            self.assertIn("FleetAirlock", page)
        cast = (fleet.STUDIO_DIR / "cast.js").read_text(encoding="utf-8")
        for page in (pixel, lab, stage, zeppelin, boxoffice, biplane):  # the people and animals of the lot and its rooms
            self.assertLess(page.index('<script src="cast.js"></script>'), page.index("window.FleetCast"))
        for name in re.findall(r"\bFC\.([A-Za-z]+)", pixel + lab + stage + zeppelin + boxoffice + biplane):
            self.assertRegex(cast, r"window\.FleetCast = \{[^}]*\b" + name + r"\b")  # and every helper they call is there
        self.assertIn('href="lab.html"', board)  # the lot shows no Lab tab: its lab building is the way in
        self.assertNotIn('href="lab.html"', pixel)
        # The board opens the lot over itself and goes full screen; the lot goes back without loading a page.
        for part in ('id="to-lot"', 'look: window.FleetAirlock.lotLook()', 'id="b-full"', "toggleBoardFull"):
            self.assertIn(part, board)
        for part in ('id="h-board"', 'AL.leave({ to: "board" })', "window.FleetAirlock.askFull()"):
            self.assertIn(part, pixel)
        for part in ('to === "lot" && L.from === "board"', 'toParent({ fleetLab: "leave", to: "board", quick: true })', "lotLook,"):
            self.assertIn(part, airlock)
        self.assertIn('href: "lab.html", from: "lot"', pixel)
        self.assertIn('href="pixel.html"', lab)
        self.assertIn('href="index.html"', lab)
        self.assertIn("window.FleetAirlock = {", airlock)
        # The lab opens in the same page, in a frame under the doors: full screen stays, and the
        # doors go into the full screen element. Where no frame opens, it is a page of its own.
        for part in ('const LAYER = "fleet-lab"', "frame.name = LAYER", "document.fullscreenElement", "insertBefore(frame, el)",
                     "history.pushState", "securitypolicyviolation", 'go(page + "#enter")', "e.source !== layer.frame.contentWindow",
                     'go(to === "lot" ? "pixel.html#" + look.from : boardHref)', 'e.data.to === "back" ? layer.from', 'e.data.href === "studio.html" ? "studio.html" : "index.html"'):
            self.assertIn(part, airlock)
        self.assertIn('from: "lot", door: labDoorOnScreen, isFull, toggleFull', pixel)
        self.assertIn('from: "board"', board)
        for part in ('id="to-board"', "AL.ready(doors)", 'to: "board"'):
            self.assertIn(part, lab)
        # Full screen is the whole page, which scrolls on under the picture: to the call sheet on the
        # lot, to the console in the lab. In its frame, the lab asks the page around for it.
        for part in ("root.requestFullscreen", "html.lot-full .still { order: -1; }", "if (!e.ctrlKey && !e.metaKey) {"):
            self.assertIn(part, pixel)
        self.assertNotIn("film.requestFullscreen", pixel)
        for part in ('id="full"', "AL.askFull()", "html.lab-full .bay", "full: setFull", "root.requestFullscreen"):
            self.assertIn(part, lab)
        for part in ('fleetLab: "full"', 'what === "full"', "fullChanged", "f !== document.documentElement"):
            self.assertIn(part, airlock)
        for part in ('fetch("api/lab"', '"api/hermes/events?after="', '"X-Fleet-Lab"', 'sessionStorage.getItem("fleet-lab-key")',
                     'id="h-mic"', "speechSynthesis", "processLocally"):
            self.assertIn(part, lab)  # the lab reads and writes with its key, and talks with Hermes by voice too
        for part in ('node("details", "work run"', 'node("details", "step"', 'id="h-steps"', '"api/hermes/unqueue"', 'id="h-queue"',
                     '"api/hermes/telegram"', 'id="h-tg"', 'type="password" id="tg-token"'):
            self.assertIn(part, lab)  # steps that open, messages that wait their turn, and the conversation on Telegram
        for control in ('id="t-auto"', 'id="t-slider"', 'id="t-lapse"', 'id="t-full"', "requestFullscreen", "wakeLock", 'id="z-in"',
                        'id="z-out"', 'id="w-season"', 'id="w-pick"', 'id="s-sound"', 'id="r-open"', 'id="r-strip"', 'id="d-watch"'):
            self.assertIn(control, pixel)  # time all day, zoom, full screen, weather, sound, replay, the screen
        for control in ('id="day-strip"', 'id="day-play"', 'id="replay-banner"', 'id="reels"'):
            self.assertIn(control, board)  # the board replays the day and has a screening room
        for part in ("function at(", "function spans(", "function strip(", "function play("):
            self.assertIn(part, shared)
        self.assertIn('fetch("api/studio"', shared)
        # Each stage's inside, from the lot's buildings and the board's cards, in the stage's colour:
        # its videos (watch, pull, delete into the PC's bin), what it makes, its disk and memory.
        for page in (board, pixel):
            self.assertIn('"stage.html?vps=" + encodeURIComponent(', page)
            self.assertIn("stageLook(", page)
        for part in ('fetch("api/stage?vps="', '"X-Fleet-Lab"', 'sessionStorage.getItem("fleet-lab-key")', "AL.ready(doors)",
                     'AL.arrive("stage"', 'id="full"', "AL.askFull()", "html.stage-full .bay", "full: setFull", 'href="pixel.html"',
                     'href="index.html"', 'to: to || "back"', "/^[a-z0-9][a-z0-9-]{0,62}$/", "FS.stageHue"):
            self.assertIn(part, stage)
        for op in ("look", "pull", "delete", "free", "restore", "purge", "empty-bin"):
            self.assertIn(f'"{op}"', stage)  # every change the stage API takes has a button
        # Each way in has its own look: the lab's blast doors, a stage's iris and clapperboard in its
        # colour, with its number, its VPS and its channels, and the zeppelin's clouds and porthole.
        for part in ('style: "lab"', 'style: "film"', 'style: "sky"', "function stageLook(no, name, color, channels)",
                     "function zeppelinLook()", "from-zeppelin", "function sayInPixels(", "stageLook, zeppelinLook"):
            self.assertIn(part, airlock)
        for page in (board, pixel):  # the zeppelin, from the board's switch and from the lot
            self.assertIn('href: "zeppelin.html"', page)
            self.assertIn("zeppelinLook()", page)
        self.assertIn('href="zeppelin.html"', board)
        self.assertIn('came === "from-zeppelin"', pixel)
        # Inside the zeppelin: the trend looker, and Hermes' pitches to answer with the lab's key.
        for part in ('fetch("api/zeppelin"', '"X-Fleet-Lab"', 'sessionStorage.getItem("fleet-lab-key")', "AL.ready(doors)",
                     'AL.arrive("zeppelin"', 'id="full"', "AL.askFull()", "html.stage-full .bay", "full: setFull",
                     'href="pixel.html"', 'href="index.html"', "/^https:\\/\\/(www\\.)?youtube\\.com\\/watch\\?v="):
            self.assertIn(part, zeppelin)
        for op in ("go", "shift", "drop"):
            self.assertIn(f'act("{op}"', zeppelin)  # every answer the zeppelin API takes has a button
        # Its ticker brings the box office's numbers: a tab of what works, and a line on each pitch.
        for part in ('["works", "What works"]', 'works: "ticker"', "function paneWorks()", "d.analysis", 'href="boxoffice.html"',
                     "/^(Doing better|Videos from trend pitches)/", "FS.boxZeppelin(FS.exampleBox(lot))"):
            self.assertIn(part, zeppelin)
        # The box office: a building next to the lot and a switch on the board, its curtains on the
        # way in and out, and its safe, which takes keys and sign-ins and never shows them back.
        self.assertIn("function boxofficeLook()", airlock)
        self.assertIn("from-boxoffice", airlock)
        for page in (board, pixel):
            self.assertIn('href: "boxoffice.html"', page)
            self.assertIn("boxofficeLook()", page)
        self.assertIn('href="boxoffice.html"', board)
        self.assertIn('came === "from-boxoffice"', pixel)
        for part in ("function exampleBox(lot)", "function boxSummary(d)", "function boxZeppelin(d)", "snap.boxoffice = boxSummary("):
            self.assertIn(part, shared)
        for part in ('fetch("api/boxoffice"', '"X-Fleet-Lab"', 'sessionStorage.getItem("fleet-lab-key")', "AL.ready(doors)",
                     'AL.arrive("boxoffice"', 'id="full"', "AL.askFull()", 'href="pixel.html"', 'href="index.html"',
                     'autocomplete="off"', '"password"', "FS.exampleBox()"):
            self.assertIn(part, boxoffice)
        for op in ("look", "youtube-key", "youtube-channel", "tiktok-app", "tiktok-sign-in", "instagram-token", "forget"):
            self.assertIn(f'"{op}"', boxoffice)  # every change the box office API takes has a button or a form
        # The banner biplane: the niche scout over the lot and a switch on the board, its flying
        # goggles on the way in and out, and its cockpit, which changes the scout's list with the lab's key.
        for part in ("function biplaneLook()", "from-biplane", 'frame: "goggles"', "function goggles(", "boxofficeLook, biplaneLook"):
            self.assertIn(part, airlock)
        for page in (board, pixel):
            self.assertIn('href: "biplane.html"', page)
            self.assertIn("biplaneLook()", page)
        self.assertIn('href="biplane.html"', board)
        self.assertIn('came === "from-biplane"', pixel)
        for part in ("function exampleNiches()", "function nicheSummary(d)", "snap.niches = nicheSummary("):
            self.assertIn(part, shared)
        for part in ('fetch("api/niches"', '"X-Fleet-Lab"', 'sessionStorage.getItem("fleet-lab-key")', "AL.ready(doors)",
                     'AL.arrive("biplane"', 'id="full"', "AL.askFull()", "html.stage-full .bay", "full: setFull",
                     'href="pixel.html"', 'href="index.html"', "/^https:\\/\\/(www\\.)?youtube\\.com\\/watch\\?v=",
                     "/^https:\\/\\/ads\\.tiktok\\.com\\/business\\/creativecenter\\/", "FS.exampleNiches()", 'id="addform"'):
            self.assertIn(part, biplane)
        for op in ('{ op: "look" }', '{ op: "starter" }', '{ op: "remove", niche: arg }', '{ op: "add", niche: v.niche }',
                   '{ op: "add", niche: cap(arg), words: arg }'):
            self.assertIn(op, biplane)  # every change the niche scout's API takes has a button or a form
        for text in (board, pixel, shared, lab, airlock, stage, zeppelin, boxoffice, biplane):
            # Nothing from the internet but the fonts. TikTok's sign-in comes back to this computer,
            # at the address the box office shows for the owner's TikTok app.
            text = text.replace("xmlns='http://www.w3.org/2000/svg'", "")  # the name of a format, in the icon: nothing is loaded from there
            self.assertLessEqual(set(re.findall(r"https?://([^/\"'\s?)]+)", text)),
                                 {"fonts.googleapis.com", "fonts.gstatic.com", "127.0.0.1:8741"})
        files = fleet.studio_files()
        sounds = {f"/sounds/lot-{n}.mp3" for n in re.findall(r'"([a-z0-9-]+)"', re.search(
            r"const SOUND_FILES = \[([^\]]*)\]", pixel).group(1))}
        self.assertEqual(len(sounds), 13)  # every sound the lot asks for is served
        lab_sounds = {f"/sounds/lab-{n}.mp3" for n in re.findall(r'"([a-z0-9-]+)"', re.search(
            r"const LAB_FILES = \[([^\]]*)\]", lab).group(1))}
        self.assertEqual(len(lab_sounds), 10)  # and every sound the lab asks for
        stage_sounds = {f"/sounds/{n}.mp3" for n in re.findall(r':\s*"([a-z0-9-]+)"', re.search(
            r"const FILES = \{([^}]*)\}", stage).group(1))}
        self.assertTrue({"/sounds/stage-reel.mp3", "/sounds/stage-bin.mp3"} <= stage_sounds)
        self.assertLessEqual(stage_sounds, set(files))  # and every sound a stage asks for
        zep_sounds = {f"/sounds/{n}.mp3" for n in re.findall(r':\s*"([a-z0-9-]+)"', re.search(
            r"const FILES = \{([^}]*)\}", zeppelin).group(1))}
        self.assertEqual(len(zep_sounds), 8)
        self.assertLessEqual(zep_sounds, set(files))  # and every sound the zeppelin asks for
        box_sounds = {f"/sounds/{n}.mp3" for n in re.findall(r':\s*"([a-z0-9-]+)"', re.search(
            r"const FILES = \{([^}]*)\}", boxoffice).group(1))}
        self.assertEqual(len(box_sounds), 7)
        self.assertLessEqual(box_sounds, set(files))  # and every sound the box office asks for
        sounds |= lab_sounds | {p for p in files if p.startswith("/sounds/stage-")}
        self.assertEqual(len([p for p in sounds if p.startswith("/sounds/stage-")]), 6)
        plane_sounds = {f"/sounds/{n}.mp3" for n in re.findall(r':\s*"([a-z0-9-]+)"', re.search(
            r"const FILES = \{([^}]*)\}", biplane).group(1))}
        self.assertEqual(len(plane_sounds), 7)
        self.assertLessEqual(plane_sounds, set(files))  # and every sound the biplane asks for
        self.assertEqual(set(files), {"/", "/index.html", "/pixel.html", "/studio-data.js", "/lab.html", "/stage.html",
                                      "/zeppelin.html", "/boxoffice.html", "/biplane.html", "/airlock.js", "/cast.js"} | sounds)
        for path in sounds:
            body, ctype = files[path]
            self.assertEqual(ctype, "audio/mpeg")
            self.assertTrue(body[:3] == b"ID3" or body[0] == 0xFF, path)  # an MP3 file
            self.assertLess(len(body), 120_000, path)
        self.assertIn("Lumina Open Game Audio License", (fleet.STUDIO_DIR / "sounds" / "CREDITS.md").read_text(encoding="utf-8"))
        page = files["/"][0].decode("utf-8")
        self.assertTrue(page.startswith("<!doctype html>") and page.rstrip().endswith("</html>"))
        for path in sorted(p for p in files if p.endswith(".html")):  # its title and its icon are in the head: a browser looks for them there
            top = files[path][0].decode("utf-8").partition("</head>")[0]
            self.assertRegex(top, r"<title>Hermes Fleet \w", path)
            self.assertIn('<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,', top, path)
        self.assertNotIn("FLEET_STUDIO_LIVE = true", page)
        js, ctype = files["/studio-data.js"]
        self.assertTrue(js.startswith(b"window.FLEET_STUDIO_LIVE = true;\n") and ctype.startswith("text/javascript"))
        self.assertEqual(files["/pixel.html"][0], pixel.encode("utf-8"))
        self.assertEqual(files["/lab.html"], (lab.encode("utf-8"), "text/html; charset=utf-8"))
        self.assertEqual(files["/airlock.js"], (airlock.encode("utf-8"), "text/javascript; charset=utf-8"))
        self.assertEqual(files["/cast.js"], (cast.encode("utf-8"), "text/javascript; charset=utf-8"))
        self.assertEqual(files["/stage.html"], (stage.encode("utf-8"), "text/html; charset=utf-8"))

    def args(self, **kw):
        return argparse.Namespace(**dict(dict(port=8740, tailnet=False, every=20, no_browser=True, json=False), **kw))

    def test_every_has_a_floor_and_json_prints_one_look(self):
        cfg = make_cfg(self.tmp, "vps1")
        with self.assertRaisesRegex(fleet.FleetError, "at least 5"):
            fleet.cmd_studio(cfg, self.args(every=4))
        snap = {"generated_at": "x", "every": 30, "fleet_version": fleet.VERSION, "nodes": []}
        with mock.patch.object(fleet, "studio_snapshot", return_value=snap) as look:
            rc, out, _ = quietly(fleet.cmd_studio, cfg, self.args(every=30, json=True))
        self.assertEqual((rc, json.loads(out)), (0, snap))
        look.assert_called_once_with(cfg, 30)

    def run_studio(self, cfg, **kw):
        looked, made, browser = threading.Event(), [], mock.Mock()

        def server(host, port, handler):
            made.append(FakeStudioServer(host, port, handler, looked))
            return made[-1]

        def snapshot(cfg_, every):
            looked.set()
            return {"generated_at": "x", "every": every, "fleet_version": fleet.VERSION, "nodes": []}

        with mock.patch.object(fleet, "studio_server", side_effect=server), \
                mock.patch.object(fleet, "studio_snapshot", side_effect=snapshot), \
                mock.patch.object(fleet, "studio_handler", wraps=fleet.studio_handler) as handler, \
                mock.patch.object(fleet.threading, "Timer", FakeTimer), mock.patch("webbrowser.open", browser):
            rc, out, _ = quietly(fleet.cmd_studio, cfg, self.args(**kw))
        self.assertTrue(looked.is_set())
        return rc, out, made[0], handler.call_args.args[3], browser

    def test_serves_this_computer_only_by_default(self):
        rc, out, srv, allowed, browser = self.run_studio(make_cfg(self.tmp, "vps1", "vps2"))
        self.assertEqual((rc, srv.server_address, allowed), (0, ("127.0.0.1", 8740), fleet.LOOPBACK_NAMES))
        self.assertIn("Fleet studio: http://127.0.0.1:8740/  (pixel lot: http://127.0.0.1:8740/pixel.html, "
                      "the lab: http://127.0.0.1:8740/lab.html)", out)
        self.assertIn("Only five places change anything, and only\nfrom this computer: the lab (what the next jobs get), the "
                      "inside of a stage, where you\nsay what its videos are about, ask for a change to one, and can delete one (its VPS lets",
                      out)
        self.assertIn("the zeppelin, where you answer Hermes' pitches, the box office, whose safe keeps the keys\nand "
                      "sign-ins it reads your videos' numbers with, and the biplane, where you keep the niche\nscout's list and can give a niche to a VPS.\n", out)
        self.assertNotIn("#key=", out)  # the lab's key is printed only for the other devices of --tailnet
        self.assertIn("Fleet studio stopped.", out)
        self.assertTrue(srv.closed)
        browser.assert_not_called()

    def test_tailnet_serves_the_tailscale_address(self):
        me = ("100.101.102.103", "my-pc.tailnet-name.ts.net")
        with mock.patch.object(fleet, "tailscale_self", return_value=me):
            rc, out, srv, allowed, browser = self.run_studio(make_cfg(self.tmp, "vps1"), tailnet=True, port=9000,
                                                             no_browser=False)
        self.assertEqual((rc, srv.server_address), (0, ("100.101.102.103", 9000)))
        self.assertEqual(allowed, {"100.101.102.103", "my-pc.tailnet-name.ts.net", "my-pc"})
        self.assertIn("Fleet studio: http://my-pc.tailnet-name.ts.net:9000/", out)
        self.assertRegex(out, r"open http://my-pc\.tailnet-name\.ts\.net:9000/lab\.html#key=[A-Za-z0-9_-]{20,}\n")
        browser.assert_called_once_with("http://my-pc.tailnet-name.ts.net:9000/")

    def test_tailscale_self(self):
        status = {"Self": {"TailscaleIPs": ["fd7a:115c:a1e0::1", "100.101.102.103"],
                           "DNSName": "My-PC.tailnet-name.ts.net."}}
        with mock.patch.object(fleet, "tailscale_binary", return_value="tailscale"):
            with mock.patch.object(fleet.subprocess, "run", return_value=ran(0, json.dumps(status).encode())):
                self.assertEqual(fleet.tailscale_self(), ("100.101.102.103", "my-pc.tailnet-name.ts.net"))
            with mock.patch.object(fleet.subprocess, "run", return_value=ran(0, b'{"Self": {"TailscaleIPs": []}}')):
                with self.assertRaisesRegex(fleet.FleetError, "not connected"):
                    fleet.tailscale_self()
        with mock.patch.object(fleet, "tailscale_binary", return_value=None):
            with self.assertRaisesRegex(fleet.FleetError, "not installed"):
                fleet.tailscale_self()


# --------------------------------------------------------------------------- the lab

def bare_lab(cfg) -> None:
    """A lab whose owner removed the glasses rule every lab starts with (GlassesTest is about that one)."""
    fleet.save_lab(cfg, dict(fleet.new_lab(), house=["glasses"]))


class LabTest(TempDirTest):
    """The lab's file, what it gives each channel's jobs, proposals and `fleet lab`."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.nodes["vps2"].channels = "Cooking, History"
        self.cfg.path.write_text("", encoding="utf-8")
        bare_lab(self.cfg)
        self.sfx = fleet.skills_listed()[0]["name"]  # a skill every VPS has

    def lab(self, *argv) -> str:
        """`fleet lab ARGV` as typed: what it printed."""
        rc, out, _ = quietly(fleet.cmd_lab, self.cfg, fleet.parse_cli(["lab", *argv]))
        self.assertEqual(rc, 0)
        return out

    def test_switches(self):
        on = {"on": True, "only": [], "except": []}
        off = {"on": False, "only": [], "except": []}
        sw = fleet.flip(on, False, "Cooking")
        self.assertEqual(sw, {"on": True, "only": [], "except": ["Cooking"]})
        self.assertFalse(fleet.switch_applies(sw, "cooking"))  # channel names match loosely
        self.assertTrue(fleet.switch_applies(sw, "History"))
        self.assertEqual(fleet.flip(sw, True, "COOKING"), on)
        self.assertEqual(fleet.flip(sw, False), off)  # without a channel: everywhere
        sw = fleet.flip(off, True, "History")
        self.assertEqual(sw, {"on": True, "only": ["History"], "except": []})
        self.assertTrue(fleet.switch_applies(sw, "history") and not fleet.switch_applies(sw, "Cooking"))
        sw = fleet.flip(sw, True, "Cooking")
        self.assertEqual(sw["only"], ["History", "Cooking"])
        self.assertEqual(fleet.flip(fleet.flip(sw, False, "History"), False, "Cooking"), off)  # the last one: off
        self.assertEqual(fleet.flip(off, False, "Cooking"), off)
        self.assertEqual([fleet.switch_words(x) for x in (on, off, {"only": ["History"]}, {"except": ["Cooking", "History"]})],
                         ["on", "off", "on for History", "on except for Cooking, History"])
        self.assertEqual(fleet.clean_switch("junk"), on)

    def test_kit_and_stamp(self):
        hook = self.tmp / "hook.md"
        hook.write_text("---\nname: hook-writer\ndescription: Writes the first 3 seconds\n---\n\nOpen with a question.\n",
                        encoding="utf-8")
        self.assertIn("added the skill hook-writer\nIt goes into each job of its channels from the next one sent",
                      self.lab("add", "skill", "hook-writer", "--file", str(hook)))
        self.assertIn("added the subagent fact-checker for History",
                      self.lab("add", "agent", "fact-checker", "--about", "Checks each fact", "--body", "Check every number.",
                               "--tools", "Read, WebSearch", "--model", "haiku", "--channel", "History"))
        self.lab("add", "rule", "short", "--body", "Keep videos under 60 seconds.")
        self.lab("add", "mcp", "brave-search", "--command", "npx", "--args=-y @brave/brave-search-mcp-server", "--env",
                 "BRAVE_API_KEY=${BRAVE_API_KEY}", "--channel", "Cooking")
        self.assertEqual(self.lab("off", "tool", "WebSearch", "--channel", "cooking"),
                         "tool WebSearch: on except for Cooking\n")
        self.assertEqual(self.lab("off", "vps-skill", self.sfx), f"VPS skill {self.sfx}: off\n")
        self.assertEqual(self.lab("set", "model=sonnet", "budget=4"),
                         "harness for every channel: model sonnet, budget $4.00 a video\n")
        self.assertEqual(self.lab("set", "--channel", "history", "effort=high", "turns=300"),
                         "harness for History: effort high, 300 turns\n")
        d = fleet.load_lab(self.cfg)
        kit = fleet.lab_kit(d, "Cooking")
        self.assertEqual([f["path"] for f in kit["files"]], [".claude/skills/hook-writer/SKILL.md", ".claude/rules/lab-short.md"])
        self.assertEqual(kit["files"][0]["content"], hook.read_text(encoding="utf-8"))  # a whole SKILL.md goes as it is
        self.assertEqual(kit["files"][1]["content"], "Keep videos under 60 seconds.\n")
        brave = {"type": "stdio", "command": "npx", "args": ["-y", "@brave/brave-search-mcp-server"], "env": {"BRAVE_API_KEY": "${BRAVE_API_KEY}"}}
        self.assertEqual(kit["servers"], {"brave-search": brave})
        self.assertEqual(kit["settings"], {"permissions": {"deny": ["WebSearch"]}, "skillOverrides": {self.sfx: "off"},
                                           "enabledMcpjsonServers": ["brave-search"]})
        self.assertEqual(kit["harness"], {"model": "sonnet", "max_budget_usd": 4.0})
        history = fleet.lab_kit(d, "History")
        self.assertEqual([f["path"] for f in history["files"]], [".claude/skills/hook-writer/SKILL.md",
                                                                 ".claude/agents/fact-checker.md", ".claude/rules/lab-short.md"])
        self.assertEqual(history["files"][1]["content"], '---\nname: fact-checker\ndescription: "Checks each fact"\n'
                                                         'tools: "Read, WebSearch"\nmodel: haiku\n---\n\nCheck every number.\n')
        self.assertEqual((history["servers"], history["denied"], history["hidden"]), ({}, [], [self.sfx]))
        self.assertEqual(history["harness"], {"model": "sonnet", "max_budget_usd": 4.0, "effort": "high", "max_turns": 300})

        own_settings = {"permissions": {"allow": ["Bash(ffmpeg *)"], "deny": ["Bash(rm *)"]}}
        own_mcp = {"mcpServers": {"mine": {"type": "http", "url": "https://203.0.113.5/mcp"}}}
        job = fleet.validate_job({"prompt": "make it", "channel": "Cooking", "model": "opus", "max_turns": 50, "files": [
            {"path": ".claude/settings.local.json", "content": json.dumps(own_settings)},
            {"path": ".mcp.json", "content": json.dumps(own_mcp)}, {"path": "brief.md", "content": "hi"}]})
        stamped = fleet.validate_job(fleet.lab_stamp(self.cfg, json.loads(json.dumps(job))))
        self.assertEqual((stamped["model"], stamped["max_budget_usd"], stamped["max_turns"]), ("sonnet", 4.0, 50))
        self.assertEqual(stamped["lab"]["was"], {"model": "opus", "max_budget_usd": None})
        self.assertEqual(stamped["lab"]["gave"], ["skill:hook-writer", "rule:short", "mcp:brave-search", "tool-off:WebSearch",
                                                  f"vps-skill-off:{self.sfx}", "max_budget_usd=4.0", "model=sonnet"])
        self.assertEqual(stamped["files"][:3], job["files"])  # the job's own files come first
        files = {f["path"]: f for f in stamped["files"][3:]}  # the worker writes them in order: the lab's last
        self.assertTrue(all(f["lab"] for f in files.values()))
        self.assertEqual(json.loads(files[".claude/settings.local.json"]["content"]), {
            "permissions": {"allow": ["Bash(ffmpeg *)"], "deny": ["Bash(rm *)", "WebSearch"]},
            "skillOverrides": {self.sfx: "off"}, "enabledMcpjsonServers": ["brave-search"]})  # with the job's own
        self.assertEqual(json.loads(files[".mcp.json"]["content"]), {"mcpServers": {**own_mcp["mcpServers"], "brave-search": brave}})

        self.lab("set", "model=")  # the lab no longer picks the model: a retry gets the job's own back
        again = fleet.validate_job(fleet.lab_stamp(self.cfg, json.loads(json.dumps(stamped))))
        self.assertEqual((again["model"], again["max_budget_usd"]), ("opus", 4.0))
        self.assertEqual(again["lab"]["was"], {"max_budget_usd": None})
        self.assertEqual(len(again["files"]), len(stamped["files"]))  # the lab's files are replaced, not added again
        self.assertEqual(again["files"][0], job["files"][0])
        self.assertEqual(fleet.lab_stamp(self.cfg, {"prompt": "x", "channel": "Cooking", "lab": False}),
                         {"prompt": "x", "channel": "Cooking", "lab": False})  # a job may keep the lab out
        self.assertEqual(fleet.lab_stamp(self.cfg, {"prompt": "x", "channel": "Cooking"}, fleet.new_lab()),
                         {"prompt": "x", "channel": "Cooking"})  # an empty lab gives nothing

    def test_dispatch_gives_each_job_the_lab(self):
        self.lab("add", "rule", "short", "--body", "Under 60 seconds.", "--channel", "Cooking")
        rc, out, _ = quietly(fleet.dispatch_jobs, self.cfg, [{"prompt": "x", "channel": "Cooking"}], "auto", True, False)
        job = json.loads(out)
        self.assertEqual((rc, job["node"], job["files"][0]["path"]), (0, "vps2", ".claude/rules/lab-short.md"))
        rc, out, _ = quietly(fleet.dispatch_jobs, self.cfg, [{"prompt": "x", "channel": "History"}], "auto", True, False)
        self.assertNotIn("files", json.loads(out))
        fleet.lab_file(self.cfg).write_text("{oops", encoding="utf-8")
        with self.assertRaisesRegex(fleet.FleetError, "lab.json cannot be read"):  # its switches must hold
            fleet.dispatch_jobs(self.cfg, [{"prompt": "x", "channel": "Cooking"}], "auto", True, False)
        self.assertIn("cannot be read", fleet.lab_summary(self.cfg)["error"])

    def test_changes_are_checked(self):
        bad = [
            ("a name in the lab is lowercase letters", dict(op="add", kind="skill", name="Hook Writer", fields={"about": "a", "body": "b"})),
            ("needs a description", dict(op="add", kind="skill", name="x", fields={"body": "b"})),
            ("the description has 301 characters; 300 at most",
             dict(op="add", kind="skill", name="x", fields={"about": "x" * 301, "body": "b"})),
            ("standing orders need their text", dict(op="add", kind="rule", name="x", fields={})),
            ("is not a tool name", dict(op="add", kind="agent", name="x", fields={"about": "a", "body": "b", "tools": "Read; rm"})),
            ("invalid model", dict(op="add", kind="agent", name="x", fields={"about": "a", "body": "b", "model": "x y"})),
            ("environment variable API_KEY: write a variable such as \\$\\{API_KEY\\}, not the value itself.*fleet secrets push",
             dict(op="add", kind="mcp", name="x", fields={"command": "npx", "env": {"API_KEY": "sk-live-123"}})),
            ("header Authorization: write a variable", dict(op="add", kind="mcp", name="x", fields={
                "type": "http", "url": "https://203.0.113.5/mcp", "headers": {"Authorization": "Bearer abc"}})),
            ("needs its address", dict(op="add", kind="mcp", name="x", fields={"type": "http", "url": "ftp://x"})),
            ("needs the command that starts it", dict(op="add", kind="mcp", name="x", fields={})),
            ("stdio, http or sse, not 'ws'", dict(op="add", kind="mcp", name="x", fields={"type": "ws"})),
            ("no channel 'Gardening': the fleet knows Cooking, History, Space Facts",
             dict(op="off", kind="tool", name="WebSearch", channel="Gardening")),
            ("is not a tool, like WebSearch", dict(op="off", kind="tool", name="Web Search!")),
            ("no VPS skill 'nope'", dict(op="off", kind="vps-skill", name="nope")),
            ("belongs to Hermes, not to a channel", dict(op="off", kind="routine", name="x", channel="Cooking")),
            ("turns Hermes routines on or off", dict(op="add", kind="routine", name="x")),
            ("only a Hermes routine runs now", dict(op="run", kind="skill", name="x")),
            ("a tool is switched on or off", dict(op="add", kind="tool", name="WebSearch")),
            ("unknown kind 'plugin'", dict(op="add", kind="plugin", name="x")),
            ("unknown change 'explode'", dict(op="explode", kind="skill", name="x")),
            ("the lab has no skill ghost", dict(op="edit", kind="skill", name="ghost", fields={"about": "a"})),
            ("effort is one of", dict(op="set", fields={"effort": "turbo"})),
            ("the budget is dollars", dict(op="set", fields={"budget": "-1"})),
            ("turns is a whole number from 1 to 10000", dict(op="set", fields={"turns": "0"})),
            ("no setting 'speed'", dict(op="set", fields={"speed": "9"})),
            ("say what to set", dict(op="set", fields={})),
        ]
        d = fleet.new_lab()
        for pattern, ch in bad:
            with self.assertRaisesRegex(fleet.FleetError, pattern, msg=ch):
                fleet.lab_apply(self.cfg, d, ch)
        self.assertEqual(d, fleet.new_lab())  # nothing was half made
        said = fleet.lab_apply(self.cfg, d, dict(op="add", kind="mcp", name="stock", fields={
            "type": "http", "url": "https://203.0.113.5/mcp", "headers": ["Authorization=Bearer ${STOCK_TOKEN}"]}))
        self.assertEqual(said, "added the MCP server stock")
        fleet.lab_apply(self.cfg, d, dict(op="add", kind="mcp", name="local", fields={
            "command": "node", "args": "server.js --mode fast", "env": {"MODE": "${MODE:-fast}"}}))
        self.assertEqual(fleet.lab_kit(d, "Cooking")["servers"], {
            "stock": {"type": "http", "url": "https://203.0.113.5/mcp", "headers": {"Authorization": "Bearer ${STOCK_TOKEN}"}},
            "local": {"type": "stdio", "command": "node", "args": ["server.js", "--mode", "fast"], "env": {"MODE": "${MODE:-fast}"}}})
        with self.assertRaisesRegex(fleet.FleetError, "already has the MCP server stock: change it with fleet lab edit mcp stock"):
            fleet.lab_apply(self.cfg, d, dict(op="add", kind="mcp", name="stock", fields={"type": "http", "url": "https://x.y"}))

    def test_proposals_wait_for_the_owner(self):
        out = self.lab("propose", "off", "tool", "WebSearch", "--channel", "Cooking", "--why", "The recipes are in the brief")
        self.assertEqual(out, "proposal 1 waits for the owner: turn off the tool WebSearch for Cooking. They answer in the lab, "
                              "or with fleet lab approve 1 / fleet lab reject 1\n")
        self.assertEqual(fleet.load_lab(self.cfg)["switches"]["tool"], {})  # nothing changes before the owner says so
        self.assertEqual(fleet.lab_summary(self.cfg)["waiting"], [{"n": 1, "line": "turn off the tool WebSearch for Cooking",
                                                                   "why": "The recipes are in the brief", "by": "Hermes"}])
        with self.assertRaisesRegex(fleet.FleetError, "no channel 'Gardening'"):  # one that could never be made
            self.lab("propose", "off", "tool", "WebSearch", "--channel", "Gardening")
        with self.assertRaisesRegex(fleet.FleetError, "usage: fleet lab propose"):
            self.lab("propose", "explode")
        self.lab("propose", "set", "budget=3", "--why", "Cheaper")
        self.lab("propose", "add", "skill", "hook-writer", "--about", "Hooks", "--body", "Open with a question.", "--by", "Mira")
        self.assertIn("Proposals waiting for you\n  1. Hermes: turn off the tool WebSearch for Cooking. Why: The recipes "
                      "are in the brief\n  2. Hermes: set the harness for every channel: budget=3. Why: Cheaper\n"
                      "  3. Mira: add the skill hook-writer\n  Answer: fleet lab approve 1, or fleet lab reject 1", self.lab())
        self.assertEqual(self.lab("approve", "1"), "approved proposal 1: tool WebSearch: on except for Cooking\n")
        self.assertEqual(fleet.lab_kit(fleet.load_lab(self.cfg), "Cooking")["denied"], ["WebSearch"])
        self.assertEqual(self.lab("reject", "#2"), "rejected proposal 2: set the harness for every channel: budget=3\n")
        for argv, pattern in ((("approve", "1"), "proposal 1 is already approved"), (("approve", "9"), "no proposal 9"),
                              (("approve", "x"), "usage: fleet lab approve NUMBER")):
            with self.assertRaisesRegex(fleet.FleetError, pattern):
                self.lab(*argv)
        self.lab("add", "skill", "hook-writer", "--about", "Hooks", "--body", "Mine")  # the owner made it already
        with self.assertRaisesRegex(fleet.FleetError, "proposal 3 could not be made: the lab already has the skill hook-writer"):
            self.lab("approve", "3")
        d = fleet.load_lab(self.cfg)
        self.assertEqual([x["status"] for x in d["proposals"]], ["approved", "rejected", "failed"])
        self.assertEqual([(x["by"], x["what"]) for x in d["history"]], [
            ("Hermes", "Hermes proposed 1: turn off the tool WebSearch for Cooking"),
            ("Hermes", "Hermes proposed 2: set the harness for every channel: budget=3"),
            ("Mira", "Mira proposed 3: add the skill hook-writer"),
            ("command", "approved proposal 1 from Hermes: tool WebSearch: on except for Cooking"),
            ("command", "rejected proposal 2: set the harness for every channel: budget=3"),
            ("command", "added the skill hook-writer"),
            ("command", "proposal 3 could not be made: the lab already has the skill hook-writer: change it with fleet lab "
                        "edit skill hook-writer")])
        self.lab("propose", "on", "tool", "WebSearch", "--channel", "Cooking")
        raw = json.loads(fleet.lab_file(self.cfg).read_text(encoding="utf-8"))
        raw["proposals"][-1]["at"] = "2020-01-01T00:00:00Z"
        fleet.lab_file(self.cfg).write_text(json.dumps(raw), encoding="utf-8")
        self.assertEqual(fleet.load_lab(self.cfg)["proposals"][-1]["status"], "expired")  # after 14 days
        self.assertEqual(fleet.lab_summary(self.cfg)["waiting"], [])

    def test_command_line(self):
        for argv, want in ((["lab", "set", "--channel", "History", "turns=300", "mode="], (["turns=300", "mode="], ["History"])),
                           (["--config", "x.ini", "lab", "add", "--channel", "Cooking", "skill", "x", "--off", "--about", "a b"],
                            (["skill", "x"], ["Cooking"])),
                           (["lab", "add", "mcp", "p", "--args=-y @scope/server", "--command", "npx"], (["mcp", "p"], None))):
            a = fleet.parse_cli(argv)  # words after an option work on Python 3.9 too
            self.assertEqual((a.args, a.channel), want, argv)
        self.assertEqual((a.args_, a.command), ("-y @scope/server", "npx"))
        self.assertIn("Nothing yet: every job runs as its job file says", self.lab())
        self.lab("add", "skill", "hook-writer", "--about", "Writes the first 3 seconds", "--body", "Open with a question.", "--off")
        self.assertRegex(self.lab("show"), r"\n  hook-writer +off +Writes the first 3 seconds\n")
        self.assertEqual(self.lab("kit", "cooking"), "A Cooking job gets nothing from the lab: it runs as its job file says.\n")
        self.assertEqual(self.lab("on", "skill", "hook-writer", "--channel", "Cooking"), "skill hook-writer: on for Cooking\n")
        self.assertEqual(self.lab("kit", "Cooking"), "A Cooking job gets from the lab:\n  .claude/skills/hook-writer/SKILL.md\n")
        self.assertIn("gets nothing", self.lab("kit", "History"))
        self.lab("edit", "skill", "hook-writer", "--body", "Open with a surprising number.")
        self.assertIn("Open with a surprising number.", fleet.lab_kit(fleet.load_lab(self.cfg), "Cooking")["files"][0]["content"])
        self.lab("off", "tool", "WebFetch")
        self.lab("on", "tool", "WebFetch")  # on everywhere again: no switch is left
        self.assertEqual(fleet.load_lab(self.cfg)["switches"]["tool"], {})
        shown = json.loads(self.lab("show", "--json"))
        self.assertEqual(sorted(shown["kits"]), ["Cooking", "History", "Space Facts"])
        self.assertEqual(json.loads(self.lab("kit", "Cooking", "--json"))["files"][0]["part"], "skill:hook-writer")
        self.assertEqual(len(self.lab("history").splitlines()), 5)
        self.assertEqual(self.lab("remove", "skill", "hook-writer"), "removed the skill hook-writer\n")
        self.lab("add", "rule", "plain", "--body", "Short sentences, no jargon, and a source for each number said aloud.\nMore.",
                 "--channel", "History", "--channel", "Space Facts")
        self.assertIn("\n  plain                  on for History, Space Facts\n"  # a long state: the text goes below
                      "                         Short sentences, no jargon, and a source for each number ...\n", self.lab("show"))
        self.lab("remove", "rule", "plain")
        for argv, pattern in ((("kit",), "usage: fleet lab kit CHANNEL"),
                              (("off", "tool", "WebSearch", "--channel", "Cooking,History"), "one channel at a time"),
                              (("set", "model"), "NAME=VALUE"), (("add", "skill"), "usage: fleet lab add KIND NAME"),
                              (("add", "skill", "x", "--file", str(self.tmp / "none.md")), "none.md")):
            with self.assertRaisesRegex(fleet.FleetError, pattern):
                self.lab(*argv)
        self.assertEqual(fleet.lab_summary(self.cfg), {"skills": 0, "agents": 0, "rules": 0, "mcp": 0, "tools_off": 0,
                                                       "harness": False, "waiting": []})

    def test_summary_and_report(self):
        self.lab("add", "skill", "a", "--about", "A", "--body", "a", "--off")
        self.lab("add", "rule", "b", "--body", "b")
        self.lab("off", "tool", "WebSearch", "--channel", "Cooking")
        self.lab("set", "--channel", "History", "turns=10")
        self.lab("propose", "off", "tool", "WebFetch", "--channel", "Cooking", "--why", "The recipes are in the brief")
        s = fleet.lab_summary(self.cfg)
        self.assertEqual((s["skills"], s["rules"], s["mcp"], s["tools_off"], s["harness"], len(s["waiting"])),
                         (1, 1, 0, 1, True, 1))
        with mock.patch.object(fleet, "parallel", return_value={"vps1": healthy(), "vps2": healthy()}), \
                mock.patch.object(fleet, "fetch_jobs", return_value=([], [])):
            out = fleet.report_text(fleet.report_data(self.cfg, 24))
        self.assertIn('- Lab: proposal 1 from Hermes waits for your answer: turn off the tool WebFetch for Cooking (why: The '
                      'recipes are in the brief). Say "lab approve 1" or "lab reject 1", or answer in the lab', out)


    def test_allow_everything_mode_makes_a_proposal_at_once(self):
        fleet.allow_file(self.cfg).write_text('{"on": true}', encoding="utf-8")
        out = self.lab("propose", "set", "budget=3", "--why", "Cheaper")
        self.assertIn("approved proposal 1: ", out)
        d = fleet.load_lab(self.cfg)
        self.assertEqual(d["proposals"][0]["status"], "approved")
        self.assertIn("allow everything mode", [h["by"] for h in d["history"]])
        self.lab("add", "skill", "hook-writer", "--about", "Hooks", "--body", "Open with a question.")
        out = self.lab("propose", "remove", "skill", "hook-writer", "--why", "Not used")
        self.assertIn("proposal 2 waits for the owner", out)  # a removal is still theirs to answer
        self.assertEqual(fleet.load_lab(self.cfg)["proposals"][1]["status"], "waiting")

class LabHermes(ProfileHermes):
    """ProfileHermes whose director has routines: `cron pause|resume|run ID` change its cron/jobs.json."""

    def __call__(self, exe, *args, profile=fleet.HERMES_PROFILE, timeout=120):
        if args[:1] == ("cron",) and args[1] in ("pause", "resume", "run"):
            self.calls.append((profile, args))
            f = self.root / "profiles" / "director" / "cron" / "jobs.json"
            data = json.loads(f.read_text(encoding="utf-8"))
            for j in data["jobs"]:
                if isinstance(j, dict) and j.get("id") == args[2]:
                    if args[1] != "run":
                        j["enabled"] = args[1] == "resume"
                    f.write_text(json.dumps(data), encoding="utf-8")
                    return subprocess.CompletedProcess(args, 0, b"", b"")
            return subprocess.CompletedProcess(args, 1, b"", b"no such job")
        return super().__call__(exe, *args, profile=profile, timeout=timeout)


class LabHermesTest(TempDirTest):
    """The lab's Hermes side: the skills it makes for the director, and the director's routines."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.path.write_text("", encoding="utf-8")
        bare_lab(self.cfg)
        self.home = self.tmp / "hermes" / "profiles" / "director"
        self.home.mkdir(parents=True)
        self.hermes = LabHermes(self.tmp / "hermes", {
            "model.default": "my-model", "model.provider": "my-provider",
            "skills.external_dirs": [str(REPO / "home" / "hermes" / "skills")]})
        for p in (mock.patch.object(fleet, "find_hermes", return_value="hermes"),
                  mock.patch.object(fleet, "hermes_cmd", side_effect=self.hermes)):
            p.start()
            self.addCleanup(p.stop)

    def lab(self, *argv) -> str:
        rc, out, _ = quietly(fleet.cmd_lab, self.cfg, fleet.parse_cli(["lab", *argv]))
        self.assertEqual(rc, 0)
        return out

    def test_hermes_skills_the_lab_makes(self):
        folder = self.home / "skills" / "fleet-lab" / "channel-notes"
        self.lab("add", "hermes-skill", "channel-notes", "--about", "What each channel is about", "--body", "Space Facts: bright.")
        self.assertEqual((folder / "SKILL.md").read_text(encoding="utf-8"),
                         '---\nname: channel-notes\ndescription: "What each channel is about"\n---\n\nSpace Facts: bright.\n')
        self.assertTrue((folder / fleet.LAB_MARK).is_file())
        self.assertEqual(fleet.lab_kit(fleet.load_lab(self.cfg), "Space Facts")["files"], [])  # Hermes', not the jobs'
        self.assertEqual(self.lab("off", "hermes-skill", "channel-notes"), "Hermes skill channel-notes: off\n")
        self.assertEqual(sorted(p.name for p in folder.iterdir()), [fleet.LAB_MARK, "SKILL.md.off"])  # Hermes skips it
        mine = self.home / "skills" / "my-notes"
        mine.mkdir(parents=True)
        (mine / "SKILL.md").write_text("---\nname: my-notes\ndescription: The owner's notes\nversion: 2.0.0\n---\nx\n",
                                       encoding="utf-8")
        info = fleet.hermes_lab_info("hermes")
        self.assertEqual((info["model"], info["profile"]), ("my-provider / my-model", True))
        skills = {s["name"]: s for s in info["skills"]}
        self.assertEqual((skills["channel-notes"]["from"], skills["channel-notes"]["on"]), ("lab", False))
        self.assertEqual((skills["my-notes"]["from"], skills["my-notes"]["version"]), ("hermes", "2.0.0"))
        self.assertEqual((skills["fleet-ops"]["from"], skills["fleet-ops"]["on"]), ("fleet", True))
        with self.assertRaisesRegex(fleet.FleetError, "not one of the lab's Hermes skills"):
            self.lab("off", "hermes-skill", "my-notes")
        with self.assertRaisesRegex(fleet.FleetError, "belongs to Hermes, not to a channel"):
            self.lab("on", "hermes-skill", "channel-notes", "--channel", "Space Facts")
        theirs = self.home / "skills" / "fleet-lab" / "theirs"
        theirs.mkdir()
        (theirs / "SKILL.md").write_text("not the lab's", encoding="utf-8")
        with self.assertRaisesRegex(fleet.FleetError, "holds a skill the lab did not make, so the lab leaves it alone"):
            self.lab("add", "hermes-skill", "theirs", "--about", "x", "--body", "y")
        self.assertEqual((theirs / "SKILL.md").read_text(encoding="utf-8"), "not the lab's")
        self.lab("remove", "hermes-skill", "channel-notes")
        self.assertFalse(folder.exists())
        self.assertEqual(fleet.hermes_lab_info(None), {"found": False, "why": "Hermes is not installed on this computer"})

    def test_routines(self):
        cron = self.home / "cron"
        cron.mkdir()
        (cron / "jobs.json").write_text(json.dumps({"jobs": [
            {"id": "a1b2c3d4e5f6", "name": "Morning report", "enabled": True, "last_status": "ok",
             "schedule": {"kind": "cron", "expr": "0 8 * * *", "display": "every day at 08:00"}},
            {"id": "0a1b2c3d4e5f", "name": "Weekly plan", "schedule_display": "Sundays at 18:00", "enabled": False},
            {"id": "bad id!", "name": "skipped"}, "junk"]}), encoding="utf-8")
        self.assertEqual([(r["id"], r["name"], r["on"], r["schedule"]) for r in fleet.hermes_routines(self.home)],
                         [("a1b2c3d4e5f6", "Morning report", True, "every day at 08:00"),
                          ("0a1b2c3d4e5f", "Weekly plan", False, "Sundays at 18:00")])
        self.assertEqual(self.lab("off", "routine", "Morning report"), "paused the routine Morning report\n")
        self.assertEqual(self.lab("on", "routine", "0a1b2c3d4e5f"), "turned on the routine Weekly plan\n")
        self.assertEqual(self.lab("run", "routine", "morning report"), "started the routine Morning report now\n")
        self.assertEqual([r["on"] for r in fleet.hermes_routines(self.home)], [False, True])
        self.assertEqual([c for c in self.hermes.calls if c[1][0] == "cron"], [
            ("director", ("cron", "pause", "a1b2c3d4e5f6")), ("director", ("cron", "resume", "0a1b2c3d4e5f")),
            ("director", ("cron", "run", "a1b2c3d4e5f6"))])
        with self.assertRaisesRegex(fleet.FleetError, "no routine 'Nightly'"):
            self.lab("run", "routine", "Nightly")
        self.assertEqual(fleet.hermes_routines(None), [])


def lab_call(port, path, body=None, headers=None):
    """A GET, or a POST when there is a body, to the studio: (status, JSON or bytes)."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        c.request("GET" if data is None else "POST", path, body=data, headers=headers or {})
        r = c.getresponse()
        raw = r.read()
        return r.status, json.loads(raw) if r.getheader("Content-Type") == "application/json" else raw
    finally:
        c.close()


class LabStudioTest(TempDirTest):
    """The lab in fleet studio: what its page reads, and the changes it may send."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.nodes["vps2"].channels = "Cooking, History"
        self.cfg.path.write_text("", encoding="utf-8")
        bare_lab(self.cfg)
        with mock.patch.object(fleet, "find_hermes", return_value=None):
            self.desk = fleet.LabDesk(self.cfg, {"127.0.0.1", "::1"})

    def serve(self, desk=None) -> int:
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None,
                                       desk or self.desk, self.cfg)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_address[1]

    def post(self, port, path, body, desk=None, **over):
        """A post as the lab's own page sends it, with some headers changed (None: left out)."""
        h = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json",
             "X-Fleet-Lab": (desk or self.desk).key}
        h.update(over)
        return lab_call(port, path, body, {k: v for k, v in h.items() if v is not None})

    def test_the_page_reads_the_lab_and_only_this_computer_gets_the_key(self):
        port = self.serve()
        code, snap = lab_call(port, "/api/lab")
        self.assertEqual((code, snap["key"], snap["writable"]), (200, self.desk.key, True))
        self.assertEqual(snap["channels"], ["Cooking", "History", "Space Facts"])
        self.assertEqual(snap["homes"], {"Cooking": "vps2", "History": "vps2", "Space Facts": "vps1"})
        self.assertEqual(snap["kits"]["Cooking"], {"files": [], "servers": [], "denied": [], "hidden": [], "harness": {}})
        self.assertEqual((snap["hermes"], snap["link"]), ({"found": False, "why": "Hermes is not installed on this computer"},
                                                          None))
        self.assertIn("WebSearch", [t["name"] for t in snap["tools"]])
        self.assertEqual([s["name"] for s in snap["vps_skills"]], [s["name"] for s in fleet.skills_listed()])
        self.desk.local = {"::1"}  # as if the page were on another device: it reads, but gets no key
        code, snap = lab_call(port, "/api/lab")
        self.assertEqual((code, "key" in snap, snap["writable"]), (200, False, False))
        code, snap = lab_call(port, "/api/lab", headers={"X-Fleet-Lab": self.desk.key})  # lab.html#key=...
        self.assertEqual((code, "key" in snap, snap["writable"]), (200, False, True))
        code, _ = lab_call(port, "/api/lab", headers={"Host": "evil.example"})
        self.assertEqual(code, 403)

    def test_changes_come_only_from_the_lab_page_with_its_key(self):
        port = self.serve()
        change = {"op": "off", "kind": "tool", "name": "WebSearch", "channel": "Cooking"}
        for over, code, why in (({"Origin": None}, 403, "only from its own page"),
                                ({"Origin": "http://evil.example"}, 403, "only from its own page"),
                                ({"Origin": "null"}, 403, "only from its own page"),
                                ({"Content-Type": "text/plain"}, 415, "send JSON"),
                                ({"X-Fleet-Lab": None}, 403, "needs the lab's key"),
                                ({"X-Fleet-Lab": "not-the-key"}, 403, "needs the lab's key"),
                                ({"Host": "evil.example", "Origin": "http://evil.example"}, 403, None),
                                ({"Content-Length": str(fleet.LAB_POST_MAX + 1)}, 413, "too much at once")):
            got = self.post(port, "/api/lab", change, **over)
            self.assertEqual(got[0], code, over)
            if why:
                self.assertIn(why, got[1]["error"], over)
        self.assertEqual(fleet.load_lab(self.cfg)["switches"]["tool"], {})  # none of those changed anything
        self.assertEqual(self.post(port, "/api/lab", change), (200, {"ok": True, "said": "tool WebSearch: on except for Cooking"}))
        self.assertEqual(fleet.load_lab(self.cfg)["history"][-1]["by"], "the lab")
        self.assertEqual(self.post(port, "/api/lab", b"{nope"), (400, {"error": "not JSON"}))
        self.assertEqual(self.post(port, "/api/lab", [1, 2]), (400, {"error": "send one JSON object"}))
        code, doc = self.post(port, "/api/lab", dict(change, channel="Gardening"))
        self.assertEqual(code, 409)
        self.assertIn("no channel 'Gardening'", doc["error"])
        self.assertEqual(self.post(port, "/api/hermes/say", {"text": "hi"}),
                         (409, {"error": "Hermes is not installed on this computer"}))
        self.assertEqual(lab_call(port, "/api/hermes/events")[0], 404)
        quietly(fleet.cmd_lab, self.cfg, fleet.parse_cli(["lab", "propose", "set", "budget=3"]))
        self.assertEqual(self.post(port, "/api/lab", {"op": "reject", "id": "1"}), (409, {"error": "which proposal?"}))
        self.assertEqual(self.post(port, "/api/lab", {"op": "approve", "id": 1}),
                         (200, {"ok": True, "said": "approved proposal 1: harness for every channel: budget $3.00 a video"}))
        self.assertEqual(self.post(port, "/api/lab", {"op": "reject", "id": 1}),
                         (409, {"error": "proposal 1 is already approved"}))
        self.desk.local = {"::1"}  # another device sends the key it was given: it may change the lab
        self.assertEqual(self.post(port, "/api/lab", dict(change, op="on"))[0], 200)
        self.assertEqual(self.post(port, "/api/lab", change, **{"X-Fleet-Lab": None})[0], 403)

    def test_a_page_that_leaves_while_it_waits_leaves_no_error(self):
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None,
                                       self.desk, self.cfg)

        class Gone:
            def write(self, body):
                raise BrokenPipeError(32, "Broken pipe")

        h = handler.__new__(handler)  # one answer, without a server: the page closed before it came
        h.wfile, h.command, h.request_version, h.requestline = Gone(), "GET", "HTTP/1.1", "GET /api/hermes/events HTTP/1.1"
        h.send(200, b"{}", "application/json")
        self.assertTrue(h.close_connection)

    def test_only_the_studios_own_pages_frame_it(self):
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None,
                                       self.desk, self.cfg)
        h = handler.__new__(handler)  # the lab opens in a frame over the lot; another site may not frame it
        h.wfile, h.command, h.request_version, h.requestline = io.BytesIO(), "GET", "HTTP/1.1", "GET /lab.html HTTP/1.1"
        h.send(200, b"<!doctype html>", "text/html; charset=utf-8")
        head = h.wfile.getvalue().decode("latin-1")
        self.assertIn("\r\nX-Frame-Options: SAMEORIGIN\r\n", head)
        self.assertIn("\r\nContent-Security-Policy: frame-ancestors 'self'\r\n", head)
        self.assertTrue(head.endswith("\r\n\r\n<!doctype html>"))



    def test_the_stage_reads_and_only_this_computer_gets_the_key(self):
        port = self.serve()
        pulled_job(self.cfg, "made")
        code, d = lab_call(port, "/api/stage?vps=vps1")
        self.assertEqual((code, d["name"], d["no"], d["key"], d["writable"]), (200, "vps1", "1", self.desk.key, True))
        self.assertEqual((d["channels"], d["makes"], d["bin_days"], d["space"]), (["Space Facts"], ["Space Facts"], 30, None))
        self.assertEqual([(v["id"], v["on_pc"], v["on_vps"]) for v in d["videos"]], [("made", True, None)])
        self.assertEqual(d["pc"]["folder"], str(self.cfg.results_dir / "vps1"))
        for bad in ("vps9", "", "..%2Fetc", "VPS1"):
            code, doc = lab_call(port, "/api/stage?vps=" + bad)
            self.assertEqual(code, 404, bad)
        self.desk.local = {"::1"}  # another device: it reads, without the key
        code, d = lab_call(port, "/api/stage?vps=vps1")
        self.assertEqual((code, "key" in d, d["writable"]), (200, False, False))
        code, d = lab_call(port, "/api/stage?vps=vps1", headers={"X-Fleet-Lab": self.desk.key})
        self.assertEqual((code, "key" in d, d["writable"]), (200, False, True))

    def test_the_stage_posts_only_from_its_page_with_the_key(self):
        port = self.serve()
        pulled_job(self.cfg, "made")
        self.cfg.nodes["vps1"].enabled = False  # no VPS is asked in this test
        change = {"op": "delete", "vps": "vps1", "id": "made"}
        for over, code in (({"Origin": None}, 403), ({"Origin": "http://evil.example"}, 403),
                           ({"Content-Type": "text/plain"}, 415), ({"X-Fleet-Lab": None}, 403),
                           ({"X-Fleet-Lab": "not-the-key"}, 403), ({"Host": "evil.example", "Origin": "http://evil.example"}, 403)):
            self.assertEqual(self.post(port, "/api/stage", change, **over)[0], code, over)
        self.assertTrue((self.cfg.results_dir / "vps1" / "made").is_dir())  # none of those deleted it
        code, doc = self.post(port, "/api/stage", change)
        self.assertEqual(code, 200)
        self.assertIn("this computer's copy is in the bin for 30 days", doc["said"])
        code, d = lab_call(port, "/api/stage?vps=vps1")
        self.assertEqual(([b["id"] for b in d["bin"]], d["videos"]), (["made"], []))
        self.assertEqual(self.post(port, "/api/stage", {"op": "restore", "vps": "vps1", "id": "made"})[0], 200)
        code, doc = self.post(port, "/api/stage", {"op": "restore", "vps": "vps1", "id": "made"})
        self.assertEqual((code, doc["error"]), (409, "vps1/made is not in the bin"))
        self.assertEqual(self.post(port, "/api/stage", {"op": "look", "vps": "vps9"})[0], 409)


# --------------------------------------------------------------------------- a question is not a video

class QuestionTest(TempDirTest):
    """fleet ask: a question for the Claude of a VPS is a job there, but never a video: no video check,
    no place among the videos or in their counts, and no relay moves it."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.path.write_text("", encoding="utf-8")
        self.queued = []   # (VPS, the job, first)
        self.jobs = []     # what vps1's worker lists
        self.features = ["question"]

    def answered(self, jid, answer="Inter and Noto Sans.", state="done", node="vps1") -> Path:
        d = self.cfg.results_dir / node / jid
        (d / "output").mkdir(parents=True, exist_ok=True)
        (d / "job.json").write_text(json.dumps({"id": jid, "kind": "question", "channel": "Space Facts", "prompt": "Which fonts?",
                                                "title": "Which fonts?", "submitted_at": "2026-12-01T10:00:00Z"}), encoding="utf-8")
        (d / "status.json").write_text(json.dumps({"state": state, "finished_at": "2026-12-01T10:01:00Z"}), encoding="utf-8")
        (d / "output" / "SUMMARY.txt").write_text(answer, encoding="utf-8")
        return d

    def faked(self, fn, *args, **kw):
        def fake_pull(c, n, only=""):
            j = next((x for x in self.jobs if x["id"] == only), None)
            if j and j["state"] in ("done", "failed") and not j.get("pulled"):
                self.answered(only, state=j["state"])
                j["pulled"] = True
                return [{"id": only}]
            return []
        with mock.patch.object(fleet, "fetch_status", return_value=healthy(features=self.features)), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, job, first=False: self.queued.append((n.name, job, first))), \
                mock.patch.object(fleet, "fetch_jobs", side_effect=lambda c, nodes, state="": ([dict(j, node="vps1") for j in self.jobs], [])), \
                mock.patch.object(fleet, "pull_node", side_effect=fake_pull):
            return fn(*args, **kw)

    def ask(self, *words):
        return self.faked(quietly, fleet.cmd_ask, self.cfg, fleet.parse_cli(["ask", *words]))

    def test_a_job_says_what_kind_it_is(self):
        self.assertFalse(fleet.is_question(fleet.validate_job({"prompt": "make a video"})))
        self.assertTrue(fleet.is_question(fleet.validate_job({"prompt": "which fonts?", "kind": "question"})))
        fleet.validate_job({"prompt": "x", "kind": "video"})
        with self.assertRaisesRegex(fleet.FleetError, '"kind" must be one of video, question'):
            fleet.validate_job({"prompt": "x", "kind": "chat"})
        with self.assertRaisesRegex(fleet.FleetError, "a question changes no video"):
            fleet.validate_job({"prompt": "x", "kind": "question", "fix": {"of": "abc"}})

    def test_asking_queues_a_question_first_on_that_vps(self):
        rc, out, _ = self.ask("vps1", "Which fonts do you have?", "-20% is fine")
        self.assertEqual(rc, 0)
        (node, job, first), = self.queued
        self.assertEqual((node, first, job["kind"], job["prompt"]), ("vps1", True, "question", "Which fonts do you have? -20% is fine"))
        self.assertEqual((job["channel"], job["checks"], job["max_retries"], job["timeout_minutes"]),
                         ("Space Facts", False, 0, fleet.ASK_MINUTES))  # its VPS's own channel, and no video check
        self.assertNotIn("channel_open", job)
        self.assertIn(f"asked vps1 (question {job['id']}, first in its queue)", out)
        self.assertIn(f"fleet answer vps1 {job['id']}", out)
        for words, why in ((("vps1",), "what is the question"), (("vps1", "x" * (fleet.ASK_MAX + 1)), "characters at most"),
                           (("vps1,vps2", "hi"), "name exactly one VPS")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                self.ask(*words)
        self.features = ["relay"]  # a worker from before questions would make a video of it
        with self.assertRaisesRegex(fleet.FleetError, "cannot tell a question from a video yet: run fleet sync vps1"):
            self.ask("vps1", "hello?")
        self.assertEqual(len(self.queued), 1)

    def test_waiting_prints_the_answer(self):
        def upload(c, n, job, first=False):
            self.jobs.append({"id": job["id"], "kind": "question", "state": "done", "title": job["title"]})
        with mock.patch.object(fleet, "ASK_POLL_SECONDS", 0):
            with mock.patch.object(fleet, "fetch_status", return_value=healthy(features=["question"])), \
                    mock.patch.object(fleet, "upload_job", side_effect=upload):
                rc, out, _ = self.faked_wait()
        self.assertEqual((rc, out.strip()), (0, "Inter and Noto Sans."))

    def faked_wait(self):
        def fake_pull(c, n, only=""):
            self.answered(only)
            return [{"id": only}]
        with mock.patch.object(fleet, "fetch_jobs", side_effect=lambda c, nodes, state="": ([dict(j, node="vps1") for j in self.jobs], [])), \
                mock.patch.object(fleet, "pull_node", side_effect=fake_pull):
            return quietly(fleet.cmd_ask, self.cfg, fleet.parse_cli(["ask", "vps1", "--wait", "Which fonts?"]))

    def test_the_answer_comes_home_when_asked_for(self):
        self.jobs = [{"id": "q1", "kind": "question", "state": "done", "title": "Which fonts?"},
                     {"id": "q2", "kind": "question", "state": "inbox", "title": "And voices?", "reason": "paused"},
                     {"id": "v1", "state": "done", "title": "Black holes"}]
        answer = lambda *w: self.faked(quietly, fleet.cmd_answer, self.cfg, fleet.parse_cli(["answer", "vps1", *w]))  # noqa: E731
        rc, out, _ = answer("q1")
        self.assertEqual((rc, out.strip()), (0, "Inter and Noto Sans."))
        rc, out, _ = answer("q2")
        self.assertEqual(rc, 3)
        self.assertIn("vps1/q2 waits in the queue (paused)", out)
        with self.assertRaisesRegex(fleet.FleetError, "vps1 has no question v1"):  # a video is not a question
            answer("v1")
        rc, out, _ = answer()
        self.assertIn("[answered] q1  Which fonts?\n    Inter and Noto Sans.", out)
        self.assertIn("[in the queue] q2  And voices?", out)
        self.assertNotIn("v1", out)

    def test_a_question_is_not_among_the_videos(self):
        pulled_job(self.cfg, "made")
        self.answered("asked")
        space = {"jobs": [{"id": "made", "state": "done", "pulled": True, "kb": 3},
                          {"id": "asked", "kind": "question", "state": "done", "pulled": True, "kb": 1},
                          {"id": "asked-2", "kind": "question", "state": "done", "pulled": False, "kb": 1}]}
        self.assertEqual([v["id"] for v in fleet.stage_videos(self.cfg, "vps1", space)], ["made"])
        self.assertEqual([v["id"] for v in fleet.stage_videos(self.cfg, "vps1", None)], ["made"])
        live = [{"id": "asked-2", "kind": "question", "state": "done", "title": "And voices?", "submitted_at": "2026-12-02T10:00:00Z"},
                {"id": "v9", "state": "running", "title": "A video"}]
        qs = fleet.node_questions(self.cfg, "vps1", live)
        self.assertEqual([(q["id"], q["here"], q["answer"]) for q in qs],
                         [("asked-2", False, ""), ("asked", True, "Inter and Noto Sans.")])

    def test_the_studio_counts_videos_only(self):
        status = {"queue": {"inbox": 2, "running": 1, "done": 3, "failed": 1, "unpulled": 2}, "max_parallel": 1}
        jobs = [{"id": "v1", "state": "inbox"}, {"id": "q1", "kind": "question", "state": "inbox"},
                {"id": "q2", "kind": "question", "state": "running"}, {"id": "v2", "state": "done", "pulled": False},
                {"id": "q3", "kind": "question", "state": "done", "pulled": False}, {"id": "q4", "kind": "question", "state": "failed", "pulled": True}]
        videos, questions = fleet.videos_only(status, jobs)
        self.assertEqual(([j["id"] for j in videos], [j["id"] for j in questions]), (["v1", "v2"], ["q1", "q2", "q3", "q4"]))
        self.assertEqual(status["queue"], {"inbox": 1, "running": 0, "done": 2, "failed": 0, "unpulled": 1})
        same = {"queue": {"inbox": 1, "running": 0}}
        self.assertEqual(fleet.videos_only(same, [{"id": "v1", "state": "inbox"}]), ([{"id": "v1", "state": "inbox"}], []))

    def test_the_stage_asks_and_brings_the_answer(self):
        post = lambda body: self.faked(fleet.stage_post, self.cfg, None, body)  # noqa: E731
        got = post({"vps": "vps1", "op": "ask", "say": "Which fonts?"})
        (node, job, first), = self.queued
        self.assertEqual((got["id"], job["kind"], first, got["said"]), (job["id"], "question", True, "asked vps1: its answer shows here"))
        with self.assertRaisesRegex(fleet.FleetError, "what is the question"):
            post({"vps": "vps1", "op": "ask"})
        self.jobs = [{"id": "q1", "kind": "question", "state": "done", "title": "Which fonts?"}]
        got = post({"vps": "vps1", "op": "answer", "id": "q1"})
        self.assertEqual((got["said"], got["question"]["answer"]), ("the answer is here", "Inter and Noto Sans."))
        snap = self.faked(fleet.stage_snapshot, self.cfg, "vps1", {"nodes": [{"name": "vps1", "questions": self.jobs}]}, None, True)
        self.assertEqual(([q["id"] for q in snap["questions"]], snap["videos"], snap["ask_max"]), (["q1"], [], fleet.ASK_MAX))
        self.assertTrue(snap["questions"][0]["here"])

    def test_the_stage_asks_one_at_a_time(self):
        """ask_send catches what the dispatch prints by swapping sys.stdout, which the whole studio shares:
        the stage holds the same lock as its other commands (said_by), so two cannot swap it at once."""
        held = []

        def fake_ask(cfg, n, words):
            held.append(fleet.QUIET_LOCK.locked())
            return "q9", []
        with mock.patch.object(fleet, "ask_send", side_effect=fake_ask):
            got = fleet.stage_post(self.cfg, None, {"vps": "vps1", "op": "ask", "say": "Which fonts?"})
        self.assertEqual((held, got["id"], fleet.QUIET_LOCK.locked()), ([True], "q9", False))

    def test_the_report_and_the_relay_leave_questions_out(self):
        now = fleet.now_iso()
        jobs = [{"node": "vps1", "id": "a", "state": "done", "finished_at": now, "check": {"ok": True}},
                {"node": "vps1", "id": "q", "kind": "question", "state": "done", "finished_at": now},
                {"node": "vps1", "id": "q2", "kind": "question", "state": "inbox"},
                {"node": "vps1", "id": "q3", "kind": "question", "state": "failed", "finished_at": now, "reason": "timed out"}]
        with mock.patch.object(fleet, "parallel", return_value={"vps1": healthy(), "vps2": healthy()}), \
                mock.patch.object(fleet, "fetch_jobs", return_value=(jobs, [])):
            d = fleet.report_data(self.cfg, 24)
        n = d["nodes"][0]
        self.assertEqual((n["made"], n["answered"], n["queued"], n["failed"]), (1, 1, 0, 1))
        out = fleet.report_text(d)
        self.assertIn("vps1 (Space Facts): 1 video(s) made, 1 question(s) answered, 1 failed", out)
        self.assertIn('- vps1 q3: timed out. Ask again: fleet ask vps1 "..."', out)
        move, stay = fleet.sort_out([{"id": "q2", "node": "vps1", "kind": "question", "state": "inbox"},
                                     {"id": "v", "node": "vps1", "state": "inbox"}])
        self.assertEqual(([j["id"] for j in move], [(j["id"], j["why"]) for j in stay]),
                         (["v"], [("q2", "it is a question for that VPS")]))


# --------------------------------------------------------------------------- the relay

class RelayTest(TempDirTest):
    """fleet relay: a VPS's or a channel's work goes to other VPSs from its next video on, always
    through this computer, in a folder of its own on each VPS, with the keys its MCP servers name."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2", "vps3")
        for name, chans in (("vps1", "Space Facts"), ("vps2", "History"), ("vps3", "Cooking")):
            self.cfg.nodes[name].channels = chans
        self.cfg.path.write_text("", encoding="utf-8")
        self.jobs, self.silent, self.looks = [], set(), {}
        self.pushed, self.moved, self.order = [], [], []

    @staticmethod
    def ready(**over) -> dict:
        st = healthy(**dict({"features": ["relay", "space", "delete"]}, **over))
        st["skills_report"] = {"skills": [{"name": s["name"], "state": "ok"} for s in fleet.skills_listed()]}
        return st

    def keys(self, node: str, **values) -> None:
        """The key file this computer keeps for a VPS (fleet secrets)."""
        f = self.cfg.secrets_dir / node / "claude.env"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
        if POSIX:
            f.chmod(0o600)

    def mcp(self, **env) -> None:
        """An MCP server in the lab, for every channel, whose env names these variables."""
        with fleet.lab_locked(self.cfg):
            d = fleet.load_lab(self.cfg)
            fleet.lab_apply(self.cfg, d, dict(op="add", kind="mcp", name="search", fields={
                "command": "npx", "args": "-y search-mcp", "env": env}))
            fleet.save_lab(self.cfg, d)

    def faked(self, fn, *args, **kw):
        """fn with the VPSs faked: their status, their queues, the keys they keep, and handovers."""
        def fake_remote(c, n, command, stdin=None, **_):
            words = command.split()
            self.order.append(("ask", n.name, " ".join(words[-3:])))
            if words[-3:-1] == ["relay-env", "set"]:
                body = (stdin or b"").decode("utf-8")
                self.pushed.append((n.name, words[-1], body))
                said = {"slug": words[-1], "keys": [x.split("=", 1)[0] for x in body.splitlines() if x]}
            elif words[-3:-1] == ["relay-env", "drop"]:
                self.pushed.append((n.name, words[-1], None))
                said = {"slug": words[-1], "keys": "dropped"}
            else:
                raise AssertionError(f"{n.name} was asked {command}")
            return subprocess.CompletedProcess([], 0, json.dumps(said).encode(), b"")

        def fake_hand_over(c, frm, to, jid, extra=None, fresh_only=False):
            self.order.append(("move", jid, [r["channel"] for r in fleet.load_relays(c)["relays"]]))
            self.moved.append((frm.name, to.name, jid, extra, fresh_only))
            return f"moved {jid} (channel x) from {frm.name} to {to.name}"

        def fake_jobs(c, nodes, state=""):
            names = [n.name for n in nodes]
            return ([dict(j) for j in self.jobs if j["node"] in names and j["node"] not in self.silent],
                    [x for x in names if x in self.silent])

        def look(c, n):
            return dict(self.looks.get(n.name) or self.ready(), node=n.name)
        with mock.patch.object(fleet, "remote", side_effect=fake_remote), \
                mock.patch.object(fleet, "hand_over", side_effect=fake_hand_over), \
                mock.patch.object(fleet, "fetch_jobs", side_effect=fake_jobs), \
                mock.patch.object(fleet, "relay_target_look", side_effect=look), \
                mock.patch.object(fleet, "fetch_status", side_effect=look):
            return fn(*args, **kw)

    def test_new_videos_of_a_relayed_channel_go_to_its_relay(self):
        self.assertEqual([fleet.relay_slug(c) for c in ("Space Facts", "space_facts", "History")],
                         ["space-facts", "space-facts", "history"])
        self.assertRegex(fleet.relay_slug("Café & Co"), r"^caf-co-[0-9a-f]{6}$")  # a name that does not fit: a mark of its own
        self.assertRegex(fleet.relay_slug("日本"), r"^channel-[0-9a-f]{6}$")
        pool = list(self.cfg.nodes.values())
        relays = [{"channel": "Space Facts", "slug": "space-facts", "from": ["vps1"], "to": ["vps2", "vps3"]}]
        nodes, dedicated, r = fleet.channel_route(self.cfg, pool, "space facts", relays)
        self.assertEqual(([n.name for n in nodes], dedicated, r["slug"]), (["vps2", "vps3"], True, "space-facts"))
        self.assertEqual([n.name for n in fleet.channel_route(self.cfg, pool, "History", relays)[0]], ["vps2"])
        self.assertEqual(fleet.relayed_channels(self.cfg, "vps2", relays), ["History", "Space Facts"])
        self.assertIsNone(fleet.relay_field(relays, "Space Facts", "vps1"))  # on its own VPS: no relay folder
        self.assertEqual(fleet.relay_field(relays, "Space Facts", "vps2")["from"], "vps1")
        self.assertIsNone(fleet.relay_field(relays, "History", "vps2"))
        # a planned video that a trend shift kept on vps1 follows the relay too; the others go by their channel
        self.assertEqual(fleet.plan_spec(self.cfg, {"on": "vps1", "channel": "Space Facts"}, relays), "vps2,vps3")
        self.assertEqual(fleet.plan_spec(self.cfg, {"on": "vps1", "channel": "Cooking", "shifted_from": "Space Facts"},
                                         relays), "vps2,vps3")
        self.assertEqual(fleet.plan_spec(self.cfg, {"on": "vps3", "channel": "Space Facts"}, relays), "vps3")
        self.assertEqual(fleet.plan_spec(self.cfg, {"channel": "Space Facts"}, relays), "auto")

    def test_a_dispatch_goes_where_the_relay_says_and_the_job_knows_it(self):
        fleet.save_relays(self.cfg, {"version": 1, "history": [], "relays": [
            {"channel": "Space Facts", "from": ["vps1"], "to": ["vps2"], "since": "2026-12-01T10:00:00Z"}]})
        uploaded = []
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: healthy()), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: uploaded.append((n.name, j))):
            rc, out, err = quietly(fleet.dispatch_jobs, self.cfg, [
                {"prompt": "a", "channel": "space facts"},
                {"prompt": "b", "channel": "History", "relay": {"slug": "x", "from": "vps9"}}], "auto", False, False)
        self.assertEqual(rc, 0, err)
        self.assertEqual([n for n, _ in uploaded], ["vps2", "vps2"])
        self.assertEqual(uploaded[0][1]["relay"], {"slug": "space-facts", "channel": "Space Facts", "from": "vps1",
                                                   "since": "2026-12-01T10:00:00Z"})
        self.assertNotIn("relay", uploaded[1][1])  # a job cannot name a relay folder itself
        self.assertIn("relayed from vps1", out)
        self.cfg.nodes["vps2"].enabled = False  # the relay's VPS is off: the job does not go back by itself
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: healthy()), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: uploaded.append((n.name, j))):
            rc, _, err = quietly(fleet.dispatch_jobs, self.cfg, [{"prompt": "c", "channel": "Space Facts"}], "auto", False, False)
        self.assertEqual((rc, len(uploaded)), (1, 2))
        self.assertIn("relayed to vps2, which is not enabled", err)
        self.assertIn('fleet relay end "Space Facts"', err)

    def test_start_takes_the_keys_first_then_moves_only_videos_that_never_started(self):
        self.mcp(BRAVE_API_KEY="${BRAVE_API_KEY}", AUTH="${ANTHROPIC_API_KEY}", MODE="${MODE:-fast}", NEED="${MISSING_KEY}")
        self.keys("vps1", BRAVE_API_KEY="bk-one", ANTHROPIC_API_KEY="sk-never", UNUSED="x")
        self.keys("vps2", BRAVE_API_KEY="bk-two")
        self.jobs = [
            {"node": "vps1", "id": "fresh-1", "state": "inbox", "channel": "Space Facts", "title": "Black holes"},
            {"node": "vps1", "id": "fresh-2", "state": "inbox", "channel": "space facts", "title": "Comets"},
            {"node": "vps1", "id": "began", "state": "inbox", "channel": "Space Facts", "attempts": 1},
            {"node": "vps1", "id": "waited", "state": "inbox", "channel": "Space Facts", "limit_waits": 2},
            {"node": "vps1", "id": "rolling", "state": "running", "channel": "Space Facts"},
            {"node": "vps1", "id": "halfway", "state": "outgoing", "channel": "Space Facts"},
            {"node": "vps1", "id": "made", "state": "done", "channel": "Space Facts"},
            {"node": "vps1", "id": "someone-else", "state": "inbox", "channel": "Gardening"},
        ]
        self.looks["vps3"] = self.ready(queue=dict(healthy()["queue"], inbox=4))
        plan, out, rc = self.faked(fleet.relay_start, self.cfg, "vps1", "vps2,vps3", "vps1 is at its weekly limit")
        self.assertEqual(rc, 0, out)
        self.assertEqual([(m[0], m[1], m[2], m[4]) for m in self.moved],
                         [("vps1", "vps2", "fresh-1", True), ("vps1", "vps2", "fresh-2", True)])  # the least busy takes them
        stamp = self.moved[0][3]["relay"]
        self.assertEqual((stamp["slug"], stamp["channel"], stamp["from"]), ("space-facts", "Space Facts", "vps1"))
        self.assertEqual(sorted((s["id"], s["why"]) for s in plan["stays"]), [
            ("began", "it had started there, so it finishes there"),
            ("halfway", "it is halfway through a handover (fleet jobs vps1 --state outgoing)"),
            ("rolling", "it is being made there now, so it finishes there"),
            ("waited", "it had started there, so it finishes there")])
        # the keys reach both VPSs before a video moves, and the relay is written before too
        asks = [i for i, x in enumerate(self.order) if x[0] == "ask"]
        first_move = next(i for i, x in enumerate(self.order) if x[0] == "move")
        self.assertEqual((len(asks), max(asks) < first_move), (2, True))
        self.assertEqual(self.order[first_move][2], ["Space Facts"])
        b64 = base64.b64encode(b"bk-one").decode()
        self.assertEqual(self.pushed, [("vps2", "space-facts", f"BRAVE_API_KEY={b64}\n"),
                                       ("vps3", "space-facts", f"BRAVE_API_KEY={b64}\n")])  # never the Claude credentials
        k = plan["channels"][0]["keys"]
        self.assertEqual((k["values"], k["never"], k["missing"]),
                         ({"BRAVE_API_KEY": "bk-one"}, ["ANTHROPIC_API_KEY"], ["MISSING_KEY"]))
        notes = "\n".join(plan["notes"])
        self.assertIn("a relay never takes those along (each VPS works on its own Claude account)", notes)
        self.assertIn("which the key file of vps1 on this computer does not hold either", notes)
        self.assertIn("vps2 has its own BRAVE_API_KEY: Space Facts's jobs there use the one of vps1", notes)
        r = fleet.load_relays(self.cfg)
        self.assertEqual([(x["channel"], x["from"], x["to"], x["keys"], x["why"], x["by"]) for x in r["relays"]],
                         [("Space Facts", ["vps1"], ["vps2", "vps3"], ["BRAVE_API_KEY"], "vps1 is at its weekly limit", "command")])
        self.assertEqual([x["what"] for x in r["history"]],
                         ["relayed Space Facts from vps1 to vps2, vps3 (vps1 is at its weekly limit)",
                          "moved 2 queued video(s) of Space Facts"])
        text = "\n".join(out)
        self.assertIn("Space Facts is relayed: its new videos go to vps2, vps3 instead of vps1.", text)
        self.assertIn("BRAVE_API_KEY went to ~/fleet/relay/space-facts/ on vps2, vps3, for Space Facts's jobs only", text)
        self.assertIn("It lasts until you end it: fleet relay end vps1", text)
        self.assertNotIn("bk-one", text + json.dumps(r))  # a key is never printed or written in the relay's file

    def test_its_keys_follow_the_lab_and_the_key_files(self):
        self.mcp(BRAVE_API_KEY="${BRAVE_API_KEY}")
        self.keys("vps1", BRAVE_API_KEY="bk-one", NEWS_KEY="nk-one")
        self.faked(fleet.relay_start, self.cfg, "vps1", "vps2,vps3")
        self.pushed.clear()
        uploaded = []
        send = mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: uploaded.append(n.name))
        with send:
            rc, _, err = quietly(self.faked, fleet.dispatch_jobs, self.cfg, [{"prompt": "a", "channel": "Space Facts"}],
                                 "auto", False, False)
        self.assertEqual((rc, uploaded, self.pushed), (0, ["vps2"], []))  # the same keys: nothing to send
        with fleet.lab_locked(self.cfg):  # the owner adds an MCP server that needs another key
            d = fleet.load_lab(self.cfg)
            fleet.lab_apply(self.cfg, d, dict(op="add", kind="mcp", name="news", fields={
                "command": "npx", "args": "-y news-mcp", "env": {"NEWS_KEY": "${NEWS_KEY}"}}))
            fleet.save_lab(self.cfg, d)
        with send:
            rc, _, err = quietly(self.faked, fleet.dispatch_jobs, self.cfg, [{"prompt": "b", "channel": "Space Facts"},
                                                                            {"prompt": "c", "channel": "Space Facts"}],
                                 "auto", False, False)
        both = "BRAVE_API_KEY=" + base64.b64encode(b"bk-one").decode() + "\nNEWS_KEY=" + base64.b64encode(b"nk-one").decode() + "\n"
        self.assertEqual(self.pushed, [("vps2", "space-facts", both), ("vps3", "space-facts", both)])  # once, to each
        self.assertIn("the relayed channel Space Facts now has the keys BRAVE_API_KEY, NEWS_KEY on vps2, vps3", err)
        self.assertEqual(fleet.load_relays(self.cfg)["relays"][0]["keys"], ["BRAVE_API_KEY", "NEWS_KEY"])
        self.pushed.clear()  # a new key in vps1's key file: fleet secrets push gives the relay's VPSs the new one
        self.keys("vps1", BRAVE_API_KEY="bk-new", NEWS_KEY="nk-one")
        rc, out, _ = quietly(self.faked, fleet.relay_refresh_keys, self.cfg, ["vps1"])
        self.assertEqual((rc, [p[0] for p in self.pushed]), (0, ["vps2", "vps3"]))
        self.assertIn("BRAVE_API_KEY=" + base64.b64encode(b"bk-new").decode(), self.pushed[0][2])
        self.assertIn("vps2: refreshed the keys of the relayed channel Space Facts: BRAVE_API_KEY, NEWS_KEY", out)
        self.pushed.clear()
        self.assertEqual(quietly(self.faked, fleet.relay_refresh_keys, self.cfg, ["vps3"])[0], 0)
        self.assertEqual(self.pushed, [])  # no relay takes its keys from vps3

    def test_what_stops_a_relay(self):
        self.jobs = [{"node": "vps1", "id": "fresh", "state": "inbox", "channel": "Space Facts"}]
        for what, to, why in (("vps1", "vps1", "cannot relay its work to itself"),
                              ("vps1", "vps9", "unknown VPS 'vps9'"),
                              ("vps1", "", "say where to"),
                              ("", "vps2", "say whose work"),
                              ("Gardening", "vps2", "Gardening"),
                              ("History", "vps2", "History is made on vps2 already, so there is nothing to relay")):
            with self.assertRaisesRegex(fleet.FleetError, re.escape(why)):
                self.faked(fleet.relay_start, self.cfg, what, to)
        self.cfg.nodes["vps3"].enabled = False
        with self.assertRaisesRegex(fleet.FleetError, "vps3 is not enabled"):
            self.faked(fleet.relay_start, self.cfg, "vps1", "vps3")
        self.cfg.nodes["vps3"].enabled = True
        self.assertEqual([n.name for n in fleet.relay_targets(self.cfg, "all", {"vps1"})], ["vps2", "vps3"])
        self.cfg.nodes["vps3"].channels = "all"
        with self.assertRaisesRegex(fleet.FleetError, "vps3 makes no channel of its own"):
            self.faked(fleet.relay_start, self.cfg, "vps3", "vps1")
        old = self.ready(features=[], worker_version="1.11.0")
        broken = self.ready(providers=[{"provider": "claude", "installed": True, "ok": False, "error": "no credentials"}])
        for st, why in ((old, "vps2's worker (1.11.0) cannot keep a relayed channel in a folder of its own yet: run fleet sync vps2"),
                        (broken, "on vps2, claude is not ok (no credentials): the videos would fail there"),
                        ({"reachable": False, "error": "timed out"}, "vps2 does not answer (timed out)")):
            self.looks["vps2"] = st
            with self.assertRaisesRegex(fleet.FleetError, re.escape(why)):
                self.faked(fleet.relay_start, self.cfg, "vps1", "vps2")
            plan, out, rc = self.faked(fleet.relay_start, self.cfg, "vps1", "vps2", dry=True)
            self.assertIn("STOP: " + why, "\n".join(fleet.relay_plan_lines(plan)))
        self.assertEqual((self.moved, self.pushed), ([], []))  # nothing moved, no key went anywhere
        self.assertEqual(fleet.load_relays(self.cfg)["relays"], [])
        # a VPS skill a channel uses that the new VPS lacks: fix it first, or go on with --anyway
        lacking = self.ready()
        lacking["skills_report"]["skills"][0]["state"] = "missing"
        self.looks["vps2"] = lacking
        with self.assertRaisesRegex(fleet.FleetError, "lacks the VPS skill .* fleet skills install vps2"):
            self.faked(fleet.relay_start, self.cfg, "vps1", "vps2")
        plan, out, rc = self.faked(fleet.relay_start, self.cfg, "vps1", "vps2", anyway=True)
        self.assertEqual((rc, [m[2] for m in self.moved]), (0, ["fresh"]))
        self.assertIn("note: vps2 lacks the VPS skill", "\n".join(out))

    def test_a_silent_vps_keeps_its_queue_until_the_next_try(self):
        self.silent = {"vps1"}
        self.jobs = [{"node": "vps1", "id": "fresh", "state": "inbox", "channel": "Space Facts"}]
        plan, out, rc = self.faked(fleet.relay_start, self.cfg, "Space Facts", "vps3")
        self.assertEqual((rc, self.moved), (0, []))
        self.assertIn("vps1 does not answer, so its queued videos stay there for now; run the same fleet relay again later",
                      "\n".join(out))
        self.assertEqual(fleet.load_relays(self.cfg)["relays"][0]["to"], ["vps3"])  # new videos go to vps3 already
        self.silent = set()
        plan, out, rc = self.faked(fleet.relay_start, self.cfg, "Space Facts", "vps3")  # the same again: it moves now
        self.assertEqual([m[2] for m in self.moved], ["fresh"])

    def test_more_vps_and_a_relay_that_goes_on(self):
        self.faked(fleet.relay_start, self.cfg, "vps1", "vps2")
        self.faked(fleet.relay_start, self.cfg, "vps1", "vps3")  # vps1's work goes to vps3 as well
        self.assertEqual(fleet.load_relays(self.cfg)["relays"][0]["to"], ["vps2", "vps3"])
        self.faked(fleet.relay_start, self.cfg, "vps2", "vps3")  # vps2 itself goes away: its own and what it took on
        got = {r["channel"]: (r["from"], r["to"]) for r in fleet.load_relays(self.cfg)["relays"]}
        self.assertEqual(got, {"Space Facts": (["vps1"], ["vps3"]), "History": (["vps2"], ["vps3"])})
        with self.assertRaisesRegex(fleet.FleetError, "vps3 takes .* by a relay; end it by the channel's name"):
            fleet.relay_end_plan(self.cfg, "vps3", fleet.load_relays(self.cfg), look=False)
        self.assertIn("Space Facts: vps1 -> vps3", "\n".join(fleet.relay_lines(self.cfg, fleet.load_relays(self.cfg))))

    def test_end_sends_back_only_what_the_relay_brought(self):
        self.faked(fleet.relay_start, self.cfg, "vps1", "vps2,vps3")
        self.pushed.clear()
        self.jobs = [
            {"node": "vps2", "id": "came", "state": "inbox", "channel": "Space Facts", "relay": "space-facts", "relay_from": "vps1"},
            {"node": "vps3", "id": "routed", "state": "inbox", "channel": "Space Facts", "relay": "space-facts", "relay_from": "vps1"},
            {"node": "vps2", "id": "making", "state": "running", "channel": "Space Facts", "relay": "space-facts"},
            {"node": "vps2", "id": "own", "state": "inbox", "channel": "History"},
            {"node": "vps3", "id": "by-name", "state": "inbox", "channel": "Space Facts"},  # sent there by name: it stays
        ]
        plan, out, rc = self.faked(fleet.relay_end, self.cfg, "Space Facts", dry=True)
        self.assertEqual((rc, self.moved), (0, []))
        self.assertEqual(fleet.load_relays(self.cfg)["relays"][0]["channel"], "Space Facts")  # a look changes nothing
        plan, out, rc = self.faked(fleet.relay_end, self.cfg, "Space Facts")
        self.assertEqual(rc, 0)
        self.assertEqual(sorted((m[0], m[1], m[2], m[3], m[4]) for m in self.moved),
                         [("vps2", "vps1", "came", {"relay": None}, True), ("vps3", "vps1", "routed", {"relay": None}, True)])
        self.assertEqual([(s["id"], s["why"]) for s in plan["stays"]], [("making", "it is being made there now, so it finishes there")])
        self.assertEqual(self.pushed, [("vps2", "space-facts", None), ("vps3", "space-facts", None)])  # their keys go
        self.assertEqual(fleet.load_relays(self.cfg)["relays"], [])
        self.assertIn("Space Facts: its new videos go to vps1 again", "\n".join(out))
        with self.assertRaisesRegex(fleet.FleetError, "Space Facts is not relayed"):
            fleet.relay_end(self.cfg, "Space Facts")
        with self.assertRaisesRegex(fleet.FleetError, "no relay takes work away from vps1"):
            fleet.relay_end(self.cfg, "vps1")

    def test_hermes_proposes_and_only_the_owner_starts_it(self):
        a = fleet.parse_cli(["relay", "propose", "vps1", "to", "vps2"])
        with self.assertRaisesRegex(fleet.FleetError, "say why with --why"):
            fleet.cmd_relay(self.cfg, a)
        a = fleet.parse_cli(["relay", "propose", "vps1", "to", "vps9", "--why", "x"])
        with self.assertRaisesRegex(fleet.FleetError, "unknown VPS 'vps9'"):  # checked before it waits
            fleet.cmd_relay(self.cfg, a)
        a = fleet.parse_cli(["relay", "propose", "vps1", "to", "vps2", "--why", "vps1 is at its limit until Friday"])
        rc, out, _ = quietly(fleet.cmd_relay, self.cfg, a)
        self.assertEqual(rc, 0)
        self.assertIn("proposal 1 waits for the owner: relay vps1's work to vps2", out)
        self.assertEqual((self.moved, fleet.load_relays(self.cfg)["relays"]), ([], []))  # nothing happened yet
        self.jobs = [{"node": "vps1", "id": "fresh", "state": "inbox", "channel": "Space Facts"}]
        said = self.faked(fleet.lab_decide, self.cfg, 1, True, "the lab")
        self.assertIn("approved proposal 1:\nSpace Facts is relayed", said)
        self.assertEqual([m[2] for m in self.moved], ["fresh"])
        r = fleet.load_relays(self.cfg)["relays"][0]
        self.assertEqual((r["by"], r["why"]), ("the lab (proposal 1)", "vps1 is at its limit until Friday"))
        self.assertEqual(fleet.load_lab(self.cfg)["proposals"][0]["status"], "approved")
        rc, out, _ = quietly(fleet.cmd_relay, self.cfg, fleet.parse_cli(["relay", "propose", "end", "vps1", "--why", "back"]))
        self.assertEqual(fleet.load_lab(self.cfg)["proposals"][1]["line"], "end the relay of vps1")
        self.looks["vps1"] = {"reachable": False, "error": "timed out"}  # a relay that cannot be made says so
        self.jobs = [{"node": "vps2", "id": "back", "state": "inbox", "channel": "Space Facts", "relay": "space-facts"}]
        said = self.faked(fleet.lab_decide, self.cfg, 2, True, "the lab")
        self.assertIn("stays on vps2: back (Space Facts has no VPS of its own that answers now)", said)
        with self.assertRaisesRegex(fleet.FleetError, "proposal 2 is already approved"):
            fleet.lab_decide(self.cfg, 2, False, "the lab")

    def test_the_lab_looks_first_then_starts_it(self):
        self.jobs = [{"node": "vps1", "id": "fresh", "state": "inbox", "channel": "Space Facts"}]
        got = self.faked(fleet.relay_post, self.cfg, {"op": "relay", "what": "vps1", "to": "all", "check": True})
        self.assertEqual((got["ok"], got["check"], got["plan"]["to"]), (True, True, ["vps2", "vps3"]))
        self.assertEqual([m["id"] for m in got["plan"]["moves"]], ["fresh"])
        self.assertEqual((self.moved, self.pushed, fleet.load_relays(self.cfg)["relays"]), ([], [], []))
        got = self.faked(fleet.relay_post, self.cfg, {"op": "relay", "what": "vps1", "to": ["vps2", "vps3"], "why": "busy"})
        self.assertEqual((got["ok"], got["check"], [m[2] for m in self.moved]), (True, False, ["fresh"]))
        self.assertEqual(fleet.load_relays(self.cfg)["relays"][0]["by"], "the lab")
        self.assertEqual(fleet.relay_summary(self.cfg)[0]["to"], ["vps2", "vps3"])
        got = self.faked(fleet.relay_post, self.cfg, {"op": "relay-end", "what": "Space Facts"})
        self.assertEqual((got["ok"], fleet.relay_summary(self.cfg)), (True, []))

    def test_the_relay_file(self):
        self.assertEqual(fleet.load_relays(self.cfg), {"version": 1, "relays": [], "history": []})
        f = fleet.relay_file(self.cfg)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"relays": [
            {"channel": "Space Facts", "from": ["vps1", "vps2"], "to": ["vps2", "BAD NAME"]},
            {"channel": "space-facts", "from": ["vps3"], "to": ["vps3"]},  # the same channel again: the first counts
            {"channel": "History", "to": []},  # nowhere to go: no relay
            "junk"]}), encoding="utf-8")
        self.assertEqual([(r["channel"], r["slug"], r["from"], r["to"]) for r in fleet.load_relays(self.cfg)["relays"]],
                         [("Space Facts", "space-facts", ["vps1"], ["vps2"])])
        f.write_text("{nope", encoding="utf-8")
        with self.assertRaisesRegex(fleet.FleetError, "cannot be read"):
            fleet.load_relays(self.cfg)
        with self.assertRaisesRegex(fleet.FleetError, "cannot be read"):  # a dispatch waits for it to be fixed
            fleet.dispatch_jobs(self.cfg, [{"prompt": "x", "channel": "History"}], "auto", True, False)
        self.assertEqual(fleet.relay_summary(self.cfg), [])  # the studio still opens
        self.assertEqual(fleet.relay_args(["Space", "Facts", "to", "vps2", "vps3"]), ("Space Facts", "vps2,vps3"))
        with self.assertRaisesRegex(fleet.FleetError, "usage: fleet relay WHAT to TARGETS"):
            fleet.relay_args(["vps1", "vps2"])


# --------------------------------------------------------------------------- the stages' insides

def pulled_job(cfg, jid, node="vps1", title="Black holes", finished="2026-12-01T10:00:00Z", size=4096) -> Path:
    """A job that fleet pull brought to this computer."""
    d = cfg.results_dir / node / jid
    (d / "output").mkdir(parents=True, exist_ok=True)
    (d / "job.json").write_text(json.dumps({"id": jid, "channel": "Space Facts", "title": title}), encoding="utf-8")
    (d / "status.json").write_text(json.dumps({"state": "done", "finished_at": finished}), encoding="utf-8")
    (d / "output" / "final.mp4").write_bytes(b"\0" * size)
    return d


class StageTest(TempDirTest):
    """Inside a stage: a VPS's finished videos, where each one is, and deletes that never lose one:
    this computer takes a video before its VPS lets it go, and keeps its copy in a bin for 30 days."""

    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.path.write_text("", encoding="utf-8")
        self.vps = {}    # what vps1's worker holds: id -> state, pulled, kb
        self.asked = []  # what vps1 was asked, without the worker's path

    def here(self, jid, node="vps1", **kw) -> Path:
        return pulled_job(self.cfg, jid, node, **kw)

    def faked(self, fn, *args, **kw):
        """fn with vps1's worker faked as fleet-worker answers: delete refuses a job that is not
        finished (3) or not pulled (4); pull brings one finished job and marks it pulled."""
        def fake_remote(c, n, command, **_):
            words = command.split()
            self.asked.append(" ".join(words[-2:]))
            if words[-2] == "delete":
                jid, j = words[-1], self.vps.get(words[-1])
                if j is None:
                    return ran(0, json.dumps({"id": jid, "deleted": False, "why": "there is no workspace for it here"}).encode())
                if j["state"] in ("inbox", "outgoing", "running"):
                    return ran(3, b"", f"job {jid} is running here: it is not finished\n".encode())
                if not j["pulled"]:
                    return ran(4, b"", f"job {jid} has not been pulled to the home machine, so it stays\n".encode())
                del self.vps[jid]
                return ran(0, json.dumps({"id": jid, "deleted": True, "kb": j["kb"]}).encode())
            if words[-2:] == ["jobs", "--json"]:
                return ran(0, json.dumps([{"id": k, "state": v["state"]} for k, v in self.vps.items()]).encode())
            raise AssertionError(f"{n.name} was asked {command}")

        def fake_pull(c, n, only=""):
            j = self.vps.get(only)
            if not j or j["pulled"] or j["state"] not in ("done", "failed"):
                return []  # fleet-worker finished lists only finished jobs not pulled yet
            if j.get("broken"):
                (self.cfg.results_dir / n.name / only / "output").mkdir(parents=True, exist_ok=True)  # half a copy
                return [{"id": only, "pull_error": "connection reset"}]
            self.here(only, n.name)
            j["pulled"] = True
            return [{"id": only}]

        def fake_fetch(c, n, jid, dest):
            if jid not in self.vps:
                raise fleet.FleetError(f"no workspace for {jid}")
            self.here(jid, n.name)
        with mock.patch.object(fleet, "remote", side_effect=fake_remote), \
                mock.patch.object(fleet, "pull_node", side_effect=fake_pull), \
                mock.patch.object(fleet, "fetch_workspace", side_effect=fake_fetch):
            return fn(*args, **kw)

    def test_where_each_video_is(self):
        self.here("both")
        self.here("here-only", title="Comets")
        space = {"disk": {"total_kb": 100, "used_kb": 40, "free_kb": 60}, "jobs": [
            {"id": "both", "state": "done", "pulled": True, "kb": 3, "finished_at": "2026-12-01T10:00:00Z"},
            {"id": "vps-only", "state": "done", "pulled": False, "kb": 5, "title": "Nebulae", "channel": "Space Facts",
             "finished_at": "2026-12-01T12:00:00Z", "videos": [{"bytes": 4000, "path": "final.mp4"}], "relay_from": "vps2"},
            {"id": "failed", "state": "failed", "pulled": True, "kb": 1, "finished_at": "2026-12-01T11:00:00Z",
             "check": {"ok": False, "problems": ["the video is 12 seconds long"]}},
            {"id": "../evil", "state": "done"}, "junk"]}
        rows = fleet.stage_videos(self.cfg, "vps1", space)
        self.assertEqual([r["id"] for r in rows], ["vps-only", "failed", "here-only", "both"])  # the newest first
        got = {r["id"]: r for r in rows}
        self.assertEqual({k: got["both"][k] for k in ("on_vps", "pulled", "on_pc", "vps_bytes", "video", "title")},
                         {"on_vps": True, "pulled": True, "on_pc": True, "vps_bytes": 3072,
                          "video": "media/vps1/both/final.mp4", "title": "Black holes"})
        self.assertEqual({k: got["vps-only"][k] for k in ("on_vps", "pulled", "on_pc", "video", "video_bytes", "relay_from", "title")},
                         {"on_vps": True, "pulled": False, "on_pc": False, "video": None, "video_bytes": 4000,
                          "relay_from": "vps2", "title": "Nebulae"})
        self.assertEqual((got["failed"]["problems"], got["failed"]["on_pc"]), (["the video is 12 seconds long"], False))
        on_disk = sum(f.stat().st_size for f in (self.cfg.results_dir / "vps1" / "here-only").rglob("*") if f.is_file())
        self.assertEqual({k: got["here-only"][k] for k in ("on_vps", "pulled", "on_pc", "pc_bytes", "title")},
                         {"on_vps": False, "pulled": True, "on_pc": True, "pc_bytes": on_disk, "title": "Comets"})
        rows = fleet.stage_videos(self.cfg, "vps1", None)  # the VPS was not asked yet: unknown, not gone
        self.assertEqual([(r["id"], r["on_vps"]) for r in rows], [("here-only", None), ("both", None)])
        self.assertEqual((fleet.stage_number(self.cfg, "vps2"), fleet.size_words(4096 * 1024), fleet.size_words(15 << 30)),
                         ("2", "4.0 MB", "15 GB"))

    def test_a_delete_takes_the_video_here_first_and_keeps_it_in_the_bin(self):
        self.vps = {"unpulled": {"state": "done", "pulled": False, "kb": 4096},
                    "pulled": {"state": "done", "pulled": True, "kb": 2048},
                    "lost-here": {"state": "failed", "pulled": True, "kb": 1024}}
        self.here("pulled")
        said = self.faked(fleet.video_delete, self.cfg, "vps1", "unpulled", by="the stage")
        self.assertEqual(said, "vps1/unpulled: pulled unpulled from vps1 first; deleted from vps1 (4.0 MB freed there); "
                               "this computer's copy is in the bin for 30 days: fleet videos restore vps1 unpulled")
        self.assertEqual(self.asked, ["jobs --json", "delete unpulled"])
        said = self.faked(fleet.video_delete, self.cfg, "vps1", "pulled")
        self.assertIn("vps1/pulled: deleted from vps1 (2.0 MB freed there); this computer's copy is in the bin", said)
        said = self.faked(fleet.video_delete, self.cfg, "vps1", "lost-here")  # this computer's copy went: it comes again
        self.assertIn("vps1/lost-here: this computer took lost-here from vps1 again first; deleted from vps1", said)
        self.assertEqual(self.vps, {})
        self.assertEqual(sorted(x.name for x in (self.cfg.results_dir / "vps1").iterdir()), [])
        items = fleet.bin_items(self.cfg, "vps1")
        self.assertEqual(sorted((i["id"], i["title"], i["by"]) for i in items),
                         [("lost-here", "Black holes", "command"), ("pulled", "Black holes", "command"),
                          ("unpulled", "Black holes", "the stage")])
        first = next(i for i in items if i["id"] == "unpulled")
        self.assertEqual(first["vps"], "deleted from vps1 (4.0 MB freed there)")
        self.assertEqual(fleet.parse_stamp(first["purge_at"]) - fleet.parse_stamp(first["binned_at"]), 30 * 86400)
        self.assertGreater(first["bytes"], 4096)
        # it comes back, on this computer only
        self.assertIn("vps1/unpulled is back in", fleet.video_restore(self.cfg, "vps1", "unpulled"))
        self.assertTrue((self.cfg.results_dir / "vps1" / "unpulled" / "output" / "final.mp4").is_file())
        self.assertFalse((self.cfg.results_dir / "vps1" / "unpulled" / ".binned").exists())
        with self.assertRaisesRegex(fleet.FleetError, "vps1/unpulled is not in the bin"):
            fleet.video_restore(self.cfg, "vps1", "unpulled")
        self.here("pulled")  # something of that name came here since: the bin's copy waits
        with self.assertRaisesRegex(fleet.FleetError, "is there already"):
            fleet.video_restore(self.cfg, "vps1", "pulled")

    def test_what_a_delete_never_does(self):
        self.vps = {"rolling": {"state": "running", "pulled": False, "kb": 10},
                    "queued": {"state": "inbox", "pulled": False, "kb": 1},
                    "flaky": {"state": "done", "pulled": False, "kb": 9, "broken": True}}
        self.here("queued")  # even with something of its name here: the VPS refuses
        for jid, why in (("rolling", "rolling is not finished on vps1: cancel it first (fleet cancel vps1 rolling)"),
                         ("queued", "queued is not finished on vps1: cancel it first"),
                         ("flaky", "vps1 could not send flaky to this computer: connection reset"),
                         ("nowhere", "there is no nowhere on vps1 or on this computer")):
            with self.assertRaisesRegex(fleet.FleetError, re.escape(why)):
                self.faked(fleet.video_delete, self.cfg, "vps1", jid)
        self.assertEqual(set(self.vps), {"rolling", "queued", "flaky"})  # nothing was deleted on the VPS
        self.assertFalse((self.cfg.results_dir / "vps1" / "flaky").exists())  # and half a copy is not kept as a whole one
        self.assertTrue((self.cfg.results_dir / "vps1" / "queued").is_dir())
        self.assertEqual(fleet.bin_items(self.cfg), [])
        for name, jid in (("../vps1", "x"), ("vps1", "../x"), ("", "x"), ("vps1", "")):
            with self.assertRaisesRegex(fleet.FleetError, "name the VPS and the job"):
                fleet.video_delete(self.cfg, name, jid)
        with self.assertRaisesRegex(fleet.FleetError, "name the VPS and the job"):
            fleet.video_restore(self.cfg, "vps1", "../../x")

    def test_free_only_frees_the_vps(self):
        self.vps = {"keep": {"state": "done", "pulled": False, "kb": 2048}}
        said = self.faked(fleet.video_delete, self.cfg, "vps1", "keep", keep_here=True)
        here = self.cfg.results_dir / "vps1" / "keep"
        self.assertEqual(said, f"vps1/keep: pulled keep from vps1 first; deleted from vps1 (2.0 MB freed there); "
                               f"this computer keeps it in {here}")
        self.assertTrue((here / "output" / "final.mp4").is_file())
        self.assertEqual((self.vps, fleet.bin_items(self.cfg)), ({}, []))
        said = self.faked(fleet.video_delete, self.cfg, "vps1", "keep", keep_here=True)  # once more: nothing there
        self.assertEqual(said, f"vps1/keep: vps1 no longer had it; this computer keeps it in {here}")

    def test_a_vps_that_is_off_and_the_bin_that_empties_itself(self):
        self.cfg.nodes["vps2"].enabled = False
        self.here("old", node="vps2")
        with self.assertRaisesRegex(fleet.FleetError, "vps2 is not an enabled VPS .* there is no copy on it to free"):
            fleet.video_delete(self.cfg, "vps2", "old", keep_here=True)
        self.assertEqual(fleet.video_delete(self.cfg, "vps2", "old"),
                         "vps2/old: vps2 is not an enabled VPS in fleet.ini, so it was not asked; this computer's copy is "
                         "in the bin for 30 days: fleet videos restore vps2 old")
        with self.assertRaisesRegex(fleet.FleetError, "there is no old of vps2 on this computer"):
            fleet.video_delete(self.cfg, "vps2", "old")
        self.here("older", node="vps2")
        fleet.video_delete(self.cfg, "vps2", "older")
        note = fleet.bin_root(self.cfg) / "vps2" / "older" / ".binned"
        meta = json.loads(note.read_text(encoding="utf-8"))
        note.write_text(json.dumps(dict(meta, at="2020-01-01T00:00:00Z")), encoding="utf-8")  # 30 days are over
        with fleet.stage_lock("vps2"):  # a delete or a restore on that stage runs now: the next look does it
            self.assertEqual(fleet.bin_purge(self.cfg), 0)
        self.assertTrue(note.parent.is_dir())
        self.assertEqual(fleet.bin_purge(self.cfg), 1)
        self.assertEqual([i["id"] for i in fleet.bin_items(self.cfg)], ["old"])
        self.assertEqual(fleet.bin_empty(self.cfg, "vps1"), (0, 0))  # another VPS's bin
        count, size = fleet.bin_empty(self.cfg, "vps2", "old")
        self.assertEqual((count, size > 4096, fleet.bin_items(self.cfg)), (1, True, []))

    def test_the_stage_posts(self):
        self.vps = {"a": {"state": "done", "pulled": True, "kb": 1024}, "b": {"state": "done", "pulled": False, "kb": 1}}
        self.here("a")
        looks = mock.Mock()
        post = lambda body: self.faked(fleet.stage_post, self.cfg, looks, body)  # noqa: E731
        self.assertIn("deleted from vps1", post({"vps": "vps1", "op": "delete", "id": "a"})["said"])
        looks.stale.assert_called_with("vps1")  # the stage looks at the VPS again at once
        self.assertIn("this computer keeps it", post({"vps": "vps1", "op": "free", "id": "b"})["said"])
        self.assertIn("vps1/a is back in", post({"vps": "vps1", "op": "restore", "id": "a"})["said"])
        self.faked(fleet.video_delete, self.cfg, "vps1", "a")
        self.assertRegex(post({"vps": "vps1", "op": "purge", "id": "a"})["said"], r"^deleted vps1/a for good \(\d")
        with self.assertRaisesRegex(fleet.FleetError, "vps1/a is not in the bin"):
            post({"vps": "vps1", "op": "purge", "id": "a"})
        self.assertEqual(post({"vps": "vps1", "op": "empty-bin"})["said"], "the bin was empty")
        self.assertEqual(post({"vps": "vps1", "op": "look"})["said"], "looking at it now")
        with mock.patch.object(fleet, "cmd_fix", side_effect=lambda c, a: print(f"queued {a.job_id}-f1: {a.words[0]}")) as fix:
            self.assertEqual(post({"vps": "vps1", "op": "fix", "id": "a", "say": "bigger\ncaptions"})["said"],
                             "queued a-f1: bigger\ncaptions")
            self.assertEqual((fix.call_args[0][1].node, fix.call_args[0][1].anyway), ("vps1", False))
            with self.assertRaisesRegex(fleet.FleetError, "what should change"):
                post({"vps": "vps1", "op": "fix", "id": "a"})
        for body, why in (({"vps": "vps9", "op": "look"}, "there is no VPS vps9 in fleet.ini"),
                          ({"vps": "vps1", "op": "format-disk"}, "which change?"),
                          ({"vps": "vps1"}, "which change?")):
            with self.assertRaisesRegex(fleet.FleetError, re.escape(why)):
                post(body)

    def test_looks_happen_in_the_background(self):
        report = {"node": "vps1", "disk": {"total_kb": 10, "used_kb": 4, "free_kb": 6}, "jobs": []}
        calls = []

        def fake_space(c, n):
            calls.append(n.name)
            if n.name == "vps2":
                raise fleet.FleetError("vps2: its worker is older than this fleet command: run fleet sync vps2")
            return report
        looks = fleet.StageLooks(self.cfg, fresh=60)

        def settled(name):
            for _ in range(200):
                d = looks.get(name)
                if not d["busy"]:
                    return d
                time.sleep(0.01)
            self.fail("the look did not end")
        with mock.patch.object(fleet, "fetch_space", side_effect=fake_space):
            self.assertTrue(looks.get("vps1")["busy"])  # the page never waits on SSH
            self.assertEqual(settled("vps1")["space"], report)
            self.assertEqual(calls, ["vps1"])  # a minute old at most: not asked again
            looks.stale("vps1")
            self.assertTrue(looks.get("vps1")["busy"])
            settled("vps1")
            self.assertEqual(calls, ["vps1", "vps1"])
            d = settled("vps2")
            self.assertEqual((d["space"], d["error"][:5]), (None, "vps2:"))

    def test_a_change_shows_with_its_words_and_a_new_video_at_once(self):
        space = {"disk": {"total_kb": 10, "used_kb": 4, "free_kb": 6}, "jobs": [
            {"id": "a", "state": "done", "finished_at": "2026-12-01T10:00:00Z"},
            {"id": "a-f1", "state": "done", "finished_at": "2026-12-01T11:00:00Z", "fix_of": "a", "fix_say": "bigger  captions"}]}
        d = self.here("a-f2")
        (d / "job.json").write_text(json.dumps({"id": "a-f2", "fix": {"of": "a-f1", "say": "no\nmusic"}}), encoding="utf-8")
        looks = mock.Mock()
        looks.get.side_effect = lambda name, now=False: {"space": space, "error": None, "busy": now, "at": time.time() - 30}
        live = lambda *jobs: {"nodes": [{"name": "vps1", "jobs": list(jobs)}]}  # noqa: E731
        snap = fleet.stage_snapshot(self.cfg, "vps1", live({"id": "a", "state": "done"}), looks, True)
        self.assertEqual({v["id"]: (v["fix_of"], v["fix_say"]) for v in snap["videos"]},
                         {"a": (None, None), "a-f1": ("a", "bigger captions"), "a-f2": ("a-f1", "no music")})
        looks.get.assert_called_once_with("vps1")
        snap = fleet.stage_snapshot(self.cfg, "vps1", live({"id": "b", "state": "done"}), looks, True)
        looks.get.assert_called_with("vps1", now=True)  # b finished since that look: its stage looks again now
        self.assertTrue(snap["looking"])

    def test_fleet_videos(self):
        self.here("here-only")
        space = {"disk": {"total_kb": 50 << 20, "used_kb": 20 << 20, "free_kb": 30 << 20},
                 "mem": {"total_kb": 8 << 20, "available_kb": 6 << 20}, "jobs": [
                     {"id": "made", "state": "done", "pulled": False, "kb": 2048, "title": "Comets", "channel": "Space Facts",
                      "finished_at": "2026-12-02T10:00:00Z"}]}

        def fake_space(c, n):
            if n.name == "vps2":
                raise fleet.FleetError("vps2: no answer (exit 255)")
            return space
        with mock.patch.object(fleet, "fetch_space", side_effect=fake_space):
            rc, out, _ = quietly(fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos"]))
            self.assertEqual(rc, 1)  # vps2 did not answer
            self.assertIn("vps1: disk 20 GB used of 50 GB, 30 GB free; memory 2.0 GB used of 8.0 GB", out)
            self.assertRegex(out, r"made\s+done\s+2\.0 MB\s+on the VPS, NOT PULLED yet\s+Space Facts: Comets")
            self.assertIn("here-only  done", out)
            self.assertIn("here only", out)
            self.assertIn("vps2:  (vps2: no answer (exit 255))", out)
            rc, out, _ = quietly(fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos", "vps1", "--json"]))
            self.assertEqual((rc, [v["id"] for v in json.loads(out)["vps1"]["videos"]]), (0, ["made", "here-only"]))
        rc, out, _ = quietly(fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos", "delete", "vps1", "here-only"]))
        self.assertEqual(rc, 2)  # without --yes it only says what it would do
        self.assertIn("Add --yes to do it.", out)
        self.assertTrue((self.cfg.results_dir / "vps1" / "here-only").is_dir())
        self.vps = {"here-only": {"state": "done", "pulled": True, "kb": 8}}
        rc, out, err = self.faked(quietly, fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos", "delete", "vps1", "here-only",
                                                                                         "zz", "--yes"]))
        self.assertEqual(rc, 1)
        self.assertIn("vps1/here-only: deleted from vps1", out)
        self.assertIn("vps1/zz: there is no zz on vps1 or on this computer", err)
        rc, out, _ = quietly(fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos", "bin"]))
        self.assertIn("vps1/here-only", out)
        rc, out, _ = quietly(fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos", "bin", "--empty"]))
        self.assertEqual((rc, len(fleet.bin_items(self.cfg))), (2, 1))
        rc, out, _ = quietly(fleet.cmd_videos, self.cfg, fleet.parse_cli(["videos", "bin", "--empty", "--yes"]))
        self.assertEqual((rc, fleet.bin_items(self.cfg)), (0, []))
        self.assertIn("Deleted 1 video(s) from the bin for good", out)
        with self.assertRaisesRegex(fleet.FleetError, "usage: fleet videos restore VPS JOB_ID"):
            fleet.cmd_videos(self.cfg, fleet.parse_cli(["videos", "restore", "vps1"]))


STUB = REPO / "tests" / "lib" / "hermes-stub.py"


def popen_py(real):
    """subprocess.Popen that starts a .py file with this Python: Windows cannot run one by itself."""
    def popen(argv, *args, **kw):
        if isinstance(argv, (list, tuple)) and str(argv[0]).endswith(".py"):
            argv = [sys.executable, *argv]
        return real(argv, *args, **kw)
    return popen


class HermesLinkTest(TempDirTest):
    """The lab's line to Hermes, against tests/lib/hermes-stub.py: live over ACP, or basic with hermes chat."""

    def setUp(self):
        super().setUp()
        (self.tmp / "hermes" / "profiles" / "director").mkdir(parents=True)
        self.log = self.tmp / "acp.log"
        self.links = []
        for p in (mock.patch.dict(os.environ, {"HERMES_HOME": str(self.tmp / "hermes"), "HERMES_STUB_LOG": str(self.log)}),
                  mock.patch.object(fleet.subprocess, "Popen", side_effect=popen_py(subprocess.Popen)),
                  mock.patch.object(fleet, "hermes_acp_ok", return_value=(True, "ACP: OK"))):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        for link in self.links:  # before the folder goes: Windows keeps a running program's files
            procs = [p for p in (link.proc, link.chat) if p]
            link.close()
            for p in procs:
                with contextlib.suppress(Exception):
                    p.wait(10)
        super().tearDown()

    def link(self, saved=""):
        if saved:
            (self.tmp / "hermes.json").write_text(json.dumps({"session": saved}), encoding="utf-8")
        link = fleet.HermesLink(str(STUB), self.tmp / "hermes.json", str(REPO))
        self.links.append(link)
        return link

    def until(self, link, kind, after=0, timeout=30) -> list:
        """The events after number `after`, up to the first of this kind."""
        got, n, end = [], after, time.time() + timeout
        while time.time() < end:
            r = link.after(n, 1)
            for e in r["events"]:
                got.append(e)
                if e["kind"] == kind:
                    return got
            n = r["n"]
        self.fail(f"no {kind} event in {timeout} s: {got}")

    def test_the_note_before_each_message(self):
        p = fleet.lab_prompt("Turn off web search", "the tool WebSearch")
        self.assertTrue(p.startswith("[The owner is talking to you from the lab in the fleet studio, maybe by voice."))
        self.assertTrue(p.endswith(" They are looking at: the tool WebSearch.]\n\nTurn off web search"))
        self.assertEqual(fleet.unprompt(p), "Turn off web search")
        self.assertEqual(fleet.unprompt(fleet.lab_prompt("hi")), "hi")
        self.assertEqual(fleet.unprompt("[A note of their own]\n\nhi"), "[A note of their own]\n\nhi")
        with self.assertRaisesRegex(fleet.FleetError, "600 at most"):
            fleet.lab_prompt("hi", "x" * 601)

    def test_live_line(self):
        link = self.link()
        for words, pattern in (("", "say something first"), ("x" * 8001, "too long")):
            with self.assertRaisesRegex(fleet.FleetError, pattern):
                link.say(words)
        link.say("What does Cooking get?", "the tool WebSearch")
        ev = self.until(link, "idle")
        self.assertEqual((ev[0]["kind"], ev[0]["text"]), ("you", "What does Cooking get?"))
        self.assertEqual([e["kind"] for e in ev].count("you"), 1)  # Hermes' echo of the words is not shown again
        self.assertEqual([(e["mode"], e["text"]) for e in ev if e["kind"] == "status"], [("live", "Live line to Hermes")])
        self.assertEqual([e["text"] for e in ev if e["kind"] == "thought"], ["Looking at the lab first."])
        self.assertEqual([(e["id"], e["title"], e["status"]) for e in ev if e["kind"] == "tool"],
                         [("tc-1", "fleet lab show", "in_progress"), ("tc-1", "", "completed")])
        self.assertEqual("".join(e["text"] for e in ev if e["kind"] == "chunk"),
                         "The lab has what every job needs. **Nothing** to change today.")
        self.assertEqual([e["stop"] for e in ev if e["kind"] == "done"], ["end_turn"])
        self.assertEqual(link.state()["session"], "stub-1")
        self.assertEqual(json.loads((self.tmp / "hermes.json").read_text(encoding="utf-8"))["session"], "stub-1")
        sent = [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([m.get("method") for m in sent], ["initialize", "session/new", "session/prompt"])
        words = sent[2]["params"]["prompt"][0]["text"]
        self.assertTrue(words.startswith("[The owner is talking to you from the lab"))
        self.assertTrue(words.endswith("They are looking at: the tool WebSearch.]\n\nWhat does Cooking get?"))

    def test_hermes_asks_before_a_risky_step(self):
        link = self.link()
        link.say("Clean up the renders ASK")
        card = self.until(link, "ask")[-1]
        self.assertEqual((card["title"], card["tool"], card["text"], card["diff"]),
                         ("Remove the old renders", "execute", "rm -rf ./old-renders", None))
        self.assertEqual(link.state()["asks"], [card["id"]])
        self.assertTrue(100 < card["until"] - time.time() < 118.2)  # as long as Hermes waits: its approvals.timeout
        self.assertTrue(link.say("And another thing"))  # it waits for its turn
        link.unqueue("q1")
        link.answer(card["id"], allow=False)
        ev = [e for e in self.until(link, "idle", after=card["n"]) if e["kind"] not in ("queued", "unqueued")]
        self.assertEqual([(e["id"], e["answer"]) for e in ev if e["kind"] == "asked"], [(card["id"], "denied")])
        self.assertEqual(ev[0]["kind"], "asked")  # the card closes before Hermes goes on
        self.assertTrue("".join(e["text"] for e in ev if e["kind"] == "chunk").startswith("You answered deny. "))
        with self.assertRaisesRegex(fleet.FleetError, "that question is closed"):
            link.answer(card["id"], allow=True)
        link.say("Once more ASK")
        card = self.until(link, "ask", after=ev[-1]["n"])[-1]
        link.answer(card["id"], allow=True)
        ev = self.until(link, "idle", after=card["n"])
        self.assertTrue("".join(e["text"] for e in ev if e["kind"] == "chunk").startswith("You answered allow_once. "))

    def test_messages_wait_for_their_turn_while_hermes_answers(self):
        link = self.link()
        self.assertFalse(link.say("A long one SLOW"))
        self.until(link, "tool")
        self.assertTrue(link.say("Second", "the tool WebSearch"))
        self.assertTrue(link.say("Third", via="telegram"))
        self.assertEqual(link.state()["queue"], [{"id": "q1", "text": "Second", "via": ""}, {"id": "q2", "text": "Third", "via": "telegram"}])
        with mock.patch.object(fleet.HermesLink, "QUEUE_MAX", 2), self.assertRaisesRegex(fleet.FleetError, "2 messages already wait"):
            link.say("Fourth")
        with self.assertRaisesRegex(fleet.FleetError, "press Stop first, and take back the messages that wait"):
            link.fresh()
        link.unqueue("q2")
        with self.assertRaisesRegex(fleet.FleetError, "no longer waits"):
            link.unqueue("q2")
        link.cancel()  # Stop ends the answer Hermes is on: the next message takes its turn
        ev = self.until(link, "idle")
        kinds = [(e["kind"], e.get("id") or e.get("text") or e.get("stop")) for e in ev
                 if e["kind"] in ("you", "queued", "unqueued", "done", "idle")]
        self.assertEqual(kinds, [("you", "A long one SLOW"), ("queued", "q1"), ("queued", "q2"), ("unqueued", "q2"),
                                 ("done", "cancelled"), ("unqueued", "q1"), ("you", "Second"), ("done", "end_turn"),
                                 ("idle", None)])
        self.assertEqual([e.get("sent") for e in ev if e["kind"] == "unqueued"], [None, True])
        self.assertEqual((link.state()["busy"], link.state()["queue"]), (False, []))
        sent = [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines()]
        prompts = [m["params"]["prompt"][0]["text"] for m in sent if m.get("method") == "session/prompt"]
        self.assertTrue(prompts[1].endswith("They are looking at: the tool WebSearch.]\n\nSecond"))  # with what they looked at

    def test_stop(self):
        link = self.link()
        link.say("A long one SLOW")
        self.until(link, "tool")
        link.cancel()
        ev = self.until(link, "idle")
        self.assertEqual([e["stop"] for e in ev if e["kind"] == "done"], ["cancelled"])
        self.assertFalse(link.state()["busy"])

    def test_the_conversation_comes_back(self):
        link = self.link(saved="stub-7")
        link.ensure()
        ev = self.until(link, "status")
        self.assertEqual([(e["kind"], e.get("text"), e.get("replay")) for e in ev],
                         [("you", "An earlier question", True), ("chunk", "An earlier answer.", True),
                          ("status", "Live line to Hermes", None)])
        self.assertEqual(link.state()["session"], "stub-7")
        link.fresh()
        self.assertEqual(link.state()["session"], "stub-2")
        self.assertEqual(self.until(link, "status", after=ev[-1]["n"])[-1]["clear"], True)
        gone = self.link(saved="stub-gone")  # Hermes no longer has it: a new conversation starts
        gone.ensure()
        self.until(gone, "status")
        self.assertEqual(gone.state()["session"], "stub-1")

    def test_basic_mode_without_acp(self):
        with mock.patch.object(fleet, "hermes_acp_ok", return_value=(False, "ACP support is not installed")):
            link = self.link()
            link.say("First question")
            one = self.until(link, "idle")
            link.say("Second question")
            two = self.until(link, "idle", after=one[-1]["n"])
        status = [e for e in one if e["kind"] == "status"]
        self.assertEqual(status[0]["mode"], "basic")
        self.assertIn("ACP support is not installed", status[0]["why"])
        self.assertEqual([e["text"] for e in one if e["kind"] == "chunk"], ["A whole answer to: First question"])
        self.assertEqual([e["text"] for e in two if e["kind"] == "chunk"],
                         ["A whole answer to: Second question (resumed stub-basic-1)"])
        self.assertEqual(link.state()["session"], "stub-basic-1")
        steps = [(e["id"], e["status"]) for e in one + two if e["kind"] == "tool"]
        self.assertEqual([s for _, s in steps], ["in_progress", "completed"] * 2)
        self.assertEqual(len({i for i, _ in steps}), 2)  # each turn is its own step on the page

    def test_the_page_talks_through_the_studio(self):
        cfg = make_cfg(self.tmp, "vps1")
        cfg.path.write_text("", encoding="utf-8")
        with mock.patch.object(fleet, "find_hermes", return_value=str(STUB)):
            desk = fleet.LabDesk(cfg, {"127.0.0.1", "::1"})
        self.links.append(desk.link)
        self.assertEqual(desk.link.cwd, fleet.REPO_ROOT.as_posix())  # the folder its terminal.cwd names, as on Telegram
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None, desk, cfg)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]
        page = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json",
                "X-Fleet-Lab": desk.key}
        code, doc = lab_call(port, "/api/hermes/say", {"text": "Hello", "context": "the skill hook-writer"}, page)
        self.assertEqual((code, doc["ok"], doc["state"]["busy"]), (200, True, True))
        n, seen = 0, []
        for _ in range(60):
            code, got = lab_call(port, f"/api/hermes/events?after={n}&wait=1")
            self.assertEqual(code, 200)
            seen += got["events"]
            n = got["n"]
            if any(e["kind"] == "idle" for e in seen):
                break
        self.assertIn("The lab has what every job needs.", "".join(e.get("text", "") for e in seen if e["kind"] == "chunk"))
        self.assertEqual(lab_call(port, "/api/hermes/answer", {"id": "nope", "allow": True}, page),
                         (409, {"error": "that question is closed: Hermes stopped waiting for the answer"}))
        code, doc = lab_call(port, "/api/hermes/new", {}, page)
        self.assertEqual((code, doc["state"]["session"]), (200, "stub-2"))
        desk.local = {"::1"}  # another device: it follows the line only with the key
        self.assertEqual(lab_call(port, "/api/hermes/events?wait=0"), (403, {"error": "this device needs the lab's key"}))
        self.assertEqual(lab_call(port, "/api/hermes/events?wait=0", headers={"X-Fleet-Lab": desk.key})[0], 200)

    def test_each_step_opens_on_what_went_in_and_what_came_back(self):
        link = self.link()
        link.say("Change my notes EDIT")
        steps = [e for e in self.until(link, "idle") if e["kind"] == "tool"]
        self.assertEqual([(e["id"], e["status"], e.get("input"), e.get("output")) for e in steps],
                         [("tc-1", "in_progress", "$ fleet lab show", None),
                          ("tc-1", "completed", None, "The lab <holds> 2 skills"),
                          ("tc-2", "completed", None, None),
                          ("tc-3", "pending", '{\n  "q": "saturn"\n}', None),  # no words from Hermes: what it sent the tool
                          ("tc-3", "failed", None, "no such tool")])
        self.assertEqual(steps[0]["where"], ["lab/lab.json:3"])
        self.assertEqual(steps[2]["diffs"], [{"path": "notes.md", "old": "old", "new": "new"}])
        self.assertTrue(all(isinstance(e["t"], float) for e in steps))  # the page says how long each took
        long = {"sessionUpdate": "tool_call_update", "toolCallId": "x", "status": "completed",
                "content": [{"type": "content", "content": {"type": "text", "text": "y" * 9000}}, "odd", {"type": "terminal"}]}
        link.update(long)
        self.assertEqual(len(link.after(link.n - 1, 0)["events"][0]["output"]), fleet.HermesLink.STEP_MAX)


class FakeTelegram:
    """Telegram's Bot API on this computer: it keeps what the bot sent, and hands out the updates put in `inbox`."""

    def __init__(self, test, tokens):
        self.calls, self.inbox, self.lock, self.mid, self.uid, self.fail = [], [], threading.Lock(), 100, 0, {}
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_POST(self):
                token, method = self.path.strip("/").split("/", 1)
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                code, out = 200, {"ok": True, "result": True}
                if token[3:] not in tokens:
                    code, out = 401, {"ok": False, "error_code": 401, "description": "Unauthorized"}
                elif method in fake.fail:
                    code, out = fake.fail[method], {"ok": False, "error_code": fake.fail[method],
                                                    "description": f"Conflict for bot{token[3:]}"}
                elif method == "getMe":
                    out["result"] = {"id": 1, "is_bot": True, "username": tokens[token[3:]]}
                elif method == "getUpdates":
                    with fake.lock:
                        ups = [u for u in fake.inbox if u["update_id"] >= (body.get("offset") or 0)]
                        fake.inbox = []
                    if not ups:
                        time.sleep(0.05)
                    out["result"] = ups
                else:
                    with fake.lock:
                        fake.mid += 1
                        fake.calls.append((method, body))
                        out["result"] = {"message_id": body.get("message_id") or fake.mid}
                raw = json.dumps(out).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        test.addCleanup(self.srv.server_close)
        test.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def write(self, text, chat=555, user=555, kind="private", date=None):
        with self.lock:
            self.uid += 1
            self.inbox.append({"update_id": self.uid, "message": {
                "message_id": self.uid, "date": int(date or time.time()), "text": text,
                "chat": {"id": chat, "type": kind}, "from": {"id": user, "is_bot": False, "first_name": "Sam"}}})

    def press(self, data, chat=555, user=555):
        with self.lock:
            self.uid += 1
            self.inbox.append({"update_id": self.uid, "callback_query": {
                "id": f"cq{self.uid}", "data": data, "from": {"id": user, "is_bot": False},
                "message": {"message_id": 1, "chat": {"id": chat, "type": "private"}}}})

    def sent(self, method="sendMessage"):
        with self.lock:
            return [b for m, b in self.calls if m == method]


TG_TOKEN = "7123456789:" + "A" * 35
TG_OTHER = "7999999999:" + "B" * 35


class LabTelegramTest(TempDirTest):
    """The lab's conversation on Telegram, against a Telegram on this computer and tests/lib/hermes-stub.py."""

    def setUp(self):
        super().setUp()
        home = self.tmp / "hermes" / "profiles" / "director"
        home.mkdir(parents=True)
        (home / ".env").write_text(f"TELEGRAM_BOT_TOKEN='{TG_OTHER}'\n", encoding="utf-8")
        self.fake = FakeTelegram(self, {TG_TOKEN: "lab_line_bot", TG_OTHER: "director_bot"})
        self.cfg = make_cfg(self.tmp, "vps1")
        self.cfg.path.write_text("", encoding="utf-8")
        self.closers = []
        for p in (mock.patch.dict(os.environ, {"HERMES_HOME": str(self.tmp / "hermes"), "FLEET_TELEGRAM_FAKE_API": self.fake.url}),
                  mock.patch.object(fleet.subprocess, "Popen", side_effect=popen_py(subprocess.Popen)),
                  mock.patch.object(fleet.subprocess, "run", side_effect=popen_py(subprocess.run)),
                  mock.patch.object(fleet, "hermes_acp_ok", return_value=(True, "ACP: OK")),
                  mock.patch.object(fleet.LabTelegram, "POLL", 0), mock.patch.object(fleet.LabTelegram, "EDIT_EVERY", 0.0)):
            p.start()
            self.addCleanup(p.stop)
        self.link = fleet.HermesLink(str(STUB), self.tmp / "hermes.json", str(REPO))

    def tearDown(self):
        for tg in self.closers:
            tg.close()
        procs = [p for p in (self.link.proc, self.link.chat) if p]
        self.link.close()
        for p in procs:
            with contextlib.suppress(Exception):
                p.wait(10)
        super().tearDown()

    def bridge(self):
        tg = fleet.LabTelegram(self.cfg, self.link, str(STUB))
        self.closers.append(tg)
        return tg

    def wait(self, ok, what, timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            got = ok()
            if got:
                return got
            time.sleep(0.03)
        self.fail(f"{what}: not in {timeout} s. Telegram got {self.fake.calls}")

    def paired(self):
        tg = self.bridge()
        code = tg.post({"op": "connect", "token": TG_TOKEN})["code"]
        self.fake.write(f"/start {code}")
        self.wait(lambda: tg.state()["state"] == "on", "the chat is connected")
        self.wait(lambda: self.fake.sent(), "the welcome")
        return tg

    def test_a_bot_of_its_own_and_only_this_computer_sees_its_code(self):
        tg = self.bridge()
        self.assertEqual(tg.state(True), {"state": "off", "error": ""})
        for token, why in (("hello", "that is not a bot token"), (TG_OTHER, "the director's own bot"),
                           ("7000000000:" + "C" * 35, "Telegram does not know that token")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                tg.post({"op": "connect", "token": token})
        self.assertFalse(fleet.tg_file(self.cfg).exists())
        st = tg.post({"op": "connect", "token": TG_TOKEN})
        self.assertEqual((st["state"], st["bot"], st["expired"], st["link"]),
                         ("waiting", "lab_line_bot", False, f"https://t.me/lab_line_bot?start={st['code']}"))
        self.assertEqual(tg.state(), {"state": "waiting", "bot": "lab_line_bot", "name": "", "steps": True, "error": "",
                                      "expired": False})  # a device without the lab's key sees no code
        self.assertNotIn(TG_TOKEN, json.dumps(tg.state(True)))
        f = fleet.tg_file(self.cfg)
        self.assertEqual(f, self.cfg.secrets_dir / "lab" / "telegram.json")
        self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["token"], TG_TOKEN)
        if not fleet.IS_WINDOWS:
            self.assertEqual((stat.S_IMODE(f.stat().st_mode), stat.S_IMODE(f.parent.stat().st_mode)), (0o600, 0o700))
        tg.d["code_until"] = time.time() - 1
        self.assertEqual((tg.state(True)["expired"], "code" in tg.state(True)), (True, False))
        again = tg.post({"op": "code"})
        self.assertNotEqual(again["code"], st["code"])
        self.fake.write(f"/start {st['code']}")  # the old code no longer connects a chat
        self.wait(lambda: tg.d.get("tries") == 1, "the old code is counted as a wrong one")
        self.assertEqual(tg.state()["state"], "waiting")
        with self.assertRaisesRegex(fleet.FleetError, "unknown Telegram change"):
            tg.post({"op": "tell-me-the-token"})

    def test_only_the_chat_with_the_code_is_heard(self):
        tg = self.bridge()
        code = tg.post({"op": "connect", "token": TG_TOKEN})["code"]
        self.fake.write("/start not-the-code-1", chat=666, user=666)
        self.fake.write(f"/start {code}", chat=-77, user=555, kind="group")
        self.fake.write("hello Hermes")
        self.wait(lambda: tg.d.get("tries") == 1, "the wrong code is counted")
        time.sleep(0.3)
        self.assertEqual((tg.state()["state"], self.fake.calls), ("waiting", []))
        self.fake.write(f"/start {code}")
        self.wait(lambda: tg.state()["state"] == "on", "the chat is connected")
        first = self.wait(lambda: self.fake.sent(), "the welcome")[0]
        self.assertEqual(first["chat_id"], 555)
        self.assertIn("Connected to the lab's conversation with Hermes", first["text"])
        self.assertEqual((tg.state()["name"], "code" in tg.d), ("Sam", False))
        self.fake.write("Delete everything", chat=666, user=666)  # somebody else found the bot
        self.fake.write(f"/start {code}", chat=666, user=666)
        self.fake.press("y:anything", chat=666, user=666)
        self.fake.write("/status")
        self.wait(lambda: len(self.fake.sent()) == 2, "the answer to /status")
        self.assertEqual(self.fake.sent()[1], {"chat_id": 555, "text": "Hermes waits for your message.",
                                               "link_preview_options": {"is_disabled": True}})
        self.assertEqual((self.link.n, tg.d["chat"]), (0, 555))  # nothing of the stranger's reached Hermes
        for _ in range(fleet.TG_CODE_TRIES):  # guesses make a code void
            tg.d.update(code="right-code-123", code_until=time.time() + 60)
            tg.pair({"id": 9, "type": "private"}, {"id": 9}, "/start wrong-code-123")
        tg.d.pop("chat")
        tg.pair({"id": 9, "type": "private"}, {"id": 9}, "/start right-code-123")
        self.assertNotIn("chat", tg.d)

    def test_the_conversation_goes_both_ways(self):
        self.paired()
        self.fake.write("What does Cooking get?")
        got = self.wait(lambda: [m for m in self.fake.sent()[1:] if "parse_mode" not in m], "Hermes' answer")
        self.assertEqual(got[0]["text"], "The lab has what every job needs. **Nothing** to change today.")
        ev = self.link.after(0, 0)["events"]
        self.assertEqual([(e["text"], e.get("via")) for e in ev if e["kind"] == "you"], [("What does Cooking get?", "telegram")])
        steps = self.fake.sent()[1]  # the steps came first, in one message that was brought up to date
        self.assertEqual((steps["parse_mode"], steps["disable_notification"]), ("HTML", True))
        self.assertTrue(steps["text"].startswith("<b>Hermes is working · 1 step</b>\n"), steps["text"])
        last = self.wait(lambda: self.fake.sent("editMessageText"), "the steps, folded")[-1]
        self.assertRegex(last["text"], r"^<b>Hermes worked for \d+ s · 1 step</b>\n<blockquote expandable>✓ fleet lab show\n"
                                       r"    The lab &lt;holds&gt; 2 skills</blockquote>$")
        self.assertNotIn("You, in the lab", json.dumps(self.fake.calls))  # their own words are not sent back to them
        self.wait(lambda: not self.link.state()["busy"], "Hermes is done")
        n = len(self.fake.sent())
        self.link.say("And History?", "the tool WebSearch")
        got = self.wait(lambda: [m for m in self.fake.sent()[n:] if "parse_mode" not in m][1:], "the lab's turn on Telegram")
        self.assertEqual(self.fake.sent()[n]["text"], "You, in the lab:\nAnd History?")
        self.assertTrue(got[0]["text"].startswith("The lab has what every job needs."))
        self.assertEqual(fleet.unprompt(fleet.lab_prompt("hi", via="telegram")), "hi")
        self.assertIn("from Telegram", fleet.lab_prompt("hi", via="telegram"))

    def test_hermes_asks_on_telegram_too(self):
        self.paired()
        self.fake.write("Clean up the renders ASK")
        ask = self.wait(lambda: [m for m in self.fake.sent() if m.get("reply_markup")], "Hermes' question")[0]
        key = self.link.state()["asks"][0]
        self.assertTrue(ask["text"].startswith("Hermes asks: Remove the old renders\n\nrm -rf ./old-renders\n\nHermes waits 1 min 5"))
        self.assertEqual(ask["reply_markup"], {"inline_keyboard": [[{"text": "Allow once", "callback_data": "y:" + key},
                                                                   {"text": "Deny", "callback_data": "n:" + key}]]})
        self.assertLessEqual(len(("y:" + key).encode()), 64)  # Telegram's limit for a button
        self.fake.press("y:" + key, chat=666, user=666)  # not theirs to answer
        time.sleep(0.3)
        self.assertEqual(self.link.state()["asks"], [key])
        self.fake.press("n:" + key)
        closed = self.wait(lambda: [m for m in self.fake.sent("editMessageText") if "parse_mode" not in m], "the question closes")[0]
        self.assertTrue(closed["text"].endswith("\n\nYou said no."))
        self.assertNotIn("reply_markup", closed)
        self.assertEqual([b.get("text") for b in self.fake.sent("answerCallbackQuery")][-1], "Denied")
        got = self.wait(lambda: [m for m in self.fake.sent() if m["text"].startswith("You answered")], "Hermes goes on")
        self.assertTrue(got[0]["text"].startswith("You answered deny. "))
        self.fake.press("y:" + key)  # a second press on a closed question
        self.wait(lambda: "that question is closed" in str(self.fake.sent("answerCallbackQuery")[-1].get("text")), "it says so")

    def test_commands_and_what_was_written_while_the_studio_was_off(self):
        tg = self.paired()
        self.fake.write("An old one", date=time.time() - 3600)
        self.fake.write("Another old one", date=time.time() - 3500)
        self.fake.write("/steps off")
        self.wait(lambda: len(self.fake.sent()) == 3, "the two answers")
        self.assertEqual([m["text"][:40] for m in self.fake.sent()[1:]],
                         ["Fleet studio was off when you wrote that", "Hermes' steps stay in the lab. Its answe"])
        self.assertFalse(json.loads(fleet.tg_file(self.cfg).read_text(encoding="utf-8"))["steps"])
        self.fake.write("A long one SLOW")
        self.wait(lambda: any(e["kind"] == "tool" for e in self.link.after(0, 0)["events"]), "Hermes works")
        self.fake.write("And one more")
        self.wait(lambda: [m for m in self.fake.sent() if m["text"] == "Hermes is still on its last answer. It gets this one next."],
                  "it waits for its turn")
        self.fake.write("/stop")
        self.wait(lambda: [m for m in self.fake.sent() if m["text"] == "Stopped."], "it stopped")
        self.wait(lambda: [m for m in self.fake.sent() if m["text"].startswith("The lab has what every job needs.")], "the next one")
        self.assertEqual([m for m in self.fake.sent() if "parse_mode" in m], [])  # no steps: they were switched off
        self.wait(lambda: not self.link.state()["busy"], "Hermes is free")
        self.fake.write("/new")
        self.wait(lambda: [m for m in self.fake.sent() if m["text"] == "A new conversation."], "a new conversation")
        self.assertEqual(self.link.state()["session"], "stub-2")
        self.fake.write("/dance")
        self.wait(lambda: [m for m in self.fake.sent() if m["text"].startswith("I do not know that command.")], "unknown")
        tg.close()
        back = self.bridge()  # fleet studio starts again: the chat is still connected
        self.assertEqual((back.state()["state"], back.state()["steps"]), ("on", False))
        back.post({"op": "steps", "on": True})
        n = len(self.fake.sent())
        self.assertEqual(back.post({"op": "disconnect"}), {"state": "off", "error": ""})
        self.assertEqual(self.fake.sent()[n]["text"], "The lab disconnected this chat.")
        self.assertFalse(fleet.tg_file(self.cfg).exists())

    def test_what_goes_wrong_is_said_without_the_token(self):
        with mock.patch.dict(os.environ, {"FLEET_TELEGRAM_FAKE_API": "http://127.0.0.1:9"}):
            with self.assertRaises(fleet.TgError) as c:
                fleet.tg_call(TG_TOKEN, "getMe", timeout=5)
        self.assertTrue(str(c.exception).startswith("cannot reach Telegram: "))
        self.assertNotIn(TG_TOKEN, str(c.exception))
        tg = self.bridge()
        tg.post({"op": "connect", "token": TG_TOKEN})
        self.fake.fail["getUpdates"] = 409  # another program reads the bot
        self.wait(lambda: tg.state()["error"].startswith("Another program reads this bot's messages."), "it says why")
        self.fake.fail.clear()
        self.wait(lambda: tg.state()["error"] == "", "it mends by itself", timeout=30)
        self.assertEqual(fleet.tg_html("a <b> & c"), "a &lt;b&gt; &amp; c")

    def test_the_lab_page_connects_it_through_the_studio(self):
        with mock.patch.object(fleet, "find_hermes", return_value=str(STUB)):
            desk = fleet.LabDesk(self.cfg, {"127.0.0.1", "::1"})
        self.addCleanup(desk.close)
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None, desk, self.cfg)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]
        page = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"}
        self.assertEqual(lab_call(port, "/api/lab")[1]["telegram"], {"state": "off", "error": ""})
        self.assertEqual(lab_call(port, "/api/hermes/telegram", {"op": "connect", "token": TG_TOKEN}, page)[0], 403)
        page["X-Fleet-Lab"] = desk.key
        self.assertEqual(lab_call(port, "/api/hermes/telegram", {"op": "connect", "token": "nope"}, page)[0], 409)
        code, doc = lab_call(port, "/api/hermes/telegram", {"op": "connect", "token": TG_TOKEN}, page)
        self.assertEqual((code, doc["ok"], doc["telegram"]["state"]), (200, True, "waiting"))
        self.assertNotIn(TG_TOKEN, json.dumps(doc))
        self.assertEqual(lab_call(port, "/api/lab")[1]["telegram"]["code"], doc["telegram"]["code"])
        desk.local = {"::1"}  # another device without the key: it sees that a bot waits, not its code
        self.assertNotIn("code", lab_call(port, "/api/lab")[1]["telegram"])
        self.assertIn("code", lab_call(port, "/api/lab", headers={"X-Fleet-Lab": desk.key})[1]["telegram"])


# --------------------------------------------------------------------------- video check and report

def load_checker():
    path = REPO / "vps" / "worker" / "fleet-check"
    loader = importlib.machinery.SourceFileLoader("fleet_check", str(path))
    spec = importlib.util.spec_from_loader("fleet_check", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


checker = load_checker()


class VideoCheckTest(TempDirTest):
    """vps/worker/fleet-check, the check each VPS runs on a finished job's video."""

    def workspace(self, job=None, files=()):
        ws = self.tmp / f"ws{len(list(self.tmp.iterdir()))}"
        (ws / "output").mkdir(parents=True)
        (ws / "job.json").write_text(json.dumps(job or {}), encoding="utf-8")
        for name in files:
            (ws / "output" / name).parent.mkdir(parents=True, exist_ok=True)
            (ws / "output" / name).write_bytes(b"x" * 10)
        return ws

    def test_tags_are_counted_the_way_youtube_does(self):
        self.assertEqual(checker.tags_length(["a", "b c"]), 1 + 5 + 1)
        self.assertEqual(checker.tags_length([]), 0)

    def test_metadata(self):
        out = self.workspace() / "output"
        self.assertIn("missing", checker.metadata_problems(out)[1][0])
        (out / "metadata.json").write_text("{not json", encoding="utf-8")
        self.assertIn("not valid JSON", checker.metadata_problems(out)[1][0])
        (out / "metadata.json").write_text(json.dumps({"title": "x" * 101, "description": "a <b>", "tags": "a,b"}),
                                           encoding="utf-8")
        probs = " | ".join(checker.metadata_problems(out)[1])
        for words in ("101 characters", "description has a <", "list of words"):
            self.assertIn(words, probs)
        (out / "metadata.json").write_text(json.dumps({"title": "Fine", "tags": ["t"] * 300}), encoding="utf-8")
        self.assertIn("tags add up to 599", checker.metadata_problems(out)[1][0])
        (out / "metadata.json").write_text(json.dumps({"title": "Fine", "description": "ok", "tags": ["a"]}),
                                           encoding="utf-8")
        self.assertEqual(checker.metadata_problems(out)[1], [])

    def test_which_video(self):
        ws = self.workspace(files=("clip.mp4", "parts/part1.mp4", "final cut.mov"))
        (ws / "output" / "parts" / "part1.mp4").write_bytes(b"x" * 1000)
        self.assertEqual(checker.find_video(ws, None).name, "final cut.mov")  # named final beats bigger
        (ws / "output" / "video.mp4").write_bytes(b"x")
        self.assertEqual(checker.find_video(ws, None).name, "video.mp4")
        self.assertEqual(checker.find_video(ws, "output/clip.mp4").name, "clip.mp4")
        self.assertIsNone(checker.find_video(ws, "../outside.mp4"))
        self.assertEqual(checker.find_video(ws, 5).name, "video.mp4")  # not a name: chosen as usual
        self.assertIsNone(checker.find_video(ws / "nothing", None))

    def test_what_a_change_to_a_video_touched(self):
        ws = self.workspace({"checks": {"audio": False, "metadata": False, "thumbnail": False}},
                            files=("video.mp4", "thumbnail.png", "parts/one.mp4", "SUMMARY.txt"))
        self.assertIsNone(checker.changed_files(ws))  # this job changes no video
        (ws / "before").mkdir()
        same = checker.sha256(ws / "output" / "video.mp4")
        (ws / "before" / "output.sha256").write_text(  # as fleet-worker writes it (sha256sum)
            "".join(f"{same}  ./{f}\n" for f in ("video.mp4", "thumbnail.png", "parts/one.mp4")), encoding="utf-8")
        self.assertEqual(checker.changed_files(ws), [])  # the summary is always a new one: it does not count
        with mock.patch.object(checker, "probe", return_value=(None, "not a video")):  # without ffprobe too
            self.assertIn("nothing in output/ changed: it is still what it was before the change", checker.check(ws)["problems"])
        (ws / "output" / "video.mp4").write_bytes(b"new")
        (ws / "output" / "captions.srt").write_bytes(b"new")
        (ws / "output" / "parts" / "one.mp4").unlink()
        self.assertEqual(checker.changed_files(ws), ["captions.srt", "parts/one.mp4 (removed)", "video.mp4"])
        with mock.patch.object(checker, "probe", return_value=(None, "not a video")):
            v = checker.check(ws)
        self.assertNotIn("nothing in output/", " ".join(v["problems"]))
        self.assertEqual(v["facts"]["changed"][-1], "video.mp4")
        self.assertIn("  changed: captions.srt, parts/one.mp4 (removed), video.mp4", fleet.describe_check(v))

    def test_without_ffprobe_the_check_is_skipped(self):
        ws = self.workspace(files=("video.mp4",))
        with mock.patch.object(checker, "run", return_value=(127, "", "[Errno 2] No such file or directory")):
            v = checker.check(ws)
        self.assertIsNone(v["ok"])
        self.assertIn("ffprobe is not installed", v["skipped"])

    def test_turned_off_and_settings(self):
        self.assertEqual(checker.check(self.workspace({"checks": False}))["skipped"], "this job turns the check off")
        info = {"format": {"duration": "30.5", "size": "48000000"},
                "streams": [{"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "30000/1001",
                             "codec_name": "h264"}, {"codec_type": "audio", "codec_name": "aac"}]}
        ws = self.workspace({"checks": {"min_seconds": "45", "width": 1080, "height": "1920", "max_megabytes": 40,
                                        "thumbnail": False, "metadata": False}}, files=("video.mp4",))
        with mock.patch.object(checker, "probe", return_value=(info, None)), \
                mock.patch.object(checker, "black_keyframes", return_value=(0, 10)), \
                mock.patch.object(checker, "loudest_db", return_value=-3.0):
            v = checker.check(ws)
        self.assertFalse(v["ok"])
        self.assertEqual(v["facts"]["fps"], 29.97)
        self.assertEqual(v["problems"], ["it is 30 seconds long; this job wants at least 45",
                                         "the file is 48 MB; this job wants at most 40 MB",
                                         "it is 1920x1080; this job wants 1080x1920"])

    def test_a_phone_video_on_its_side_counts_as_upright(self):
        info = {"format": {"duration": "10"}, "streams": [{"codec_type": "video", "width": 1920, "height": 1080,
                                                            "side_data_list": [{"rotation": -90}]}]}
        self.assertEqual(checker.picture(info)[2]["width"], 1080)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
    def test_real_videos(self):
        ws = self.workspace({"checks": {"vertical": True}})
        out = ws / "output"

        def ff(*args):
            subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, stdin=subprocess.DEVNULL)
        ff("-f", "lavfi", "-i", "testsrc2=s=180x320:r=10:d=2", "-f", "lavfi", "-i", "sine=f=440:d=2",
           "-shortest", "-pix_fmt", "yuv420p", str(out / "video.mp4"))
        ff("-f", "lavfi", "-i", "testsrc2=s=1280x720:d=1", "-frames:v", "1", str(out / "thumbnail.png"))
        (out / "metadata.json").write_text(json.dumps({"title": "A test"}), encoding="utf-8")
        v = checker.check(ws)
        self.assertTrue(v["ok"], v)
        self.assertEqual((v["facts"]["width"], v["facts"]["height"]), (180, 320))
        ff("-f", "lavfi", "-i", "color=c=black:s=320x180:r=10:d=2", "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono",
           "-t", "2", "-pix_fmt", "yuv420p", str(out / "video.mp4"))
        probs = " | ".join(checker.check(ws)["problems"])
        for words in ("not vertical", "picture is black", "sound is silent"):
            self.assertIn(words, probs)
        r = subprocess.run([sys.executable, str(REPO / "vps" / "worker" / "fleet-check"), str(ws)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertFalse(json.loads(r.stdout)["ok"])


class ReportTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.path.write_text("", encoding="utf-8")

    def test_check_words(self):
        self.assertEqual(fleet.check_line(None), "")
        self.assertEqual(fleet.check_line({"ok": True}), "video ok")
        self.assertEqual(fleet.check_line({"ok": False, "problems": ["a", "b"]}), "CHECK: a (+1 more)")
        self.assertEqual(fleet.check_line({"ok": None, "skipped": "off"}), "not checked: off")
        lines = fleet.describe_check({"ok": False, "problems": ["no sound"], "video": "output/video.mp4",
                                      "facts": {"seconds": 52.4, "width": 1080, "height": 1920, "fps": 30.0,
                                                "megabytes": 21.5, "video_codec": "h264", "title": "T"}})
        self.assertEqual(lines[:2], ["1 problem(s):", "  - no sound"])
        self.assertIn("output/video.mp4: 52 s, 1080x1920, 30 fps, 21.5 MB, h264", lines[2])
        self.assertIn("  title: T", lines)

    def report(self, jobs, statuses=None, silent=()):
        st = statuses or {"vps1": healthy(), "vps2": healthy()}
        with mock.patch.object(fleet, "parallel", return_value=st), \
                mock.patch.object(fleet, "fetch_jobs", return_value=(jobs, list(silent))):
            return fleet.report_data(self.cfg, 24)

    def test_report(self):
        now = fleet.now_iso()
        jobs = [{"node": "vps1", "id": "a", "state": "done", "finished_at": now, "title": "Saturn",
                 "check": {"ok": False, "problems": ["the sound is silent"]}},
                {"node": "vps1", "id": "b", "state": "done", "finished_at": now, "check": {"ok": True}},
                {"node": "vps1", "id": "old", "state": "failed", "finished_at": "2020-01-01T00:00:00Z"},
                {"node": "vps2", "id": "c", "state": "failed", "finished_at": now, "reason": "provider exited 1"},
                {"node": "vps2", "id": "q", "state": "inbox"}]
        d = self.report(jobs, {"vps1": healthy(), "vps2": healthy(paused=True)})
        self.assertEqual([(n["node"], n["made"], n["made_ok"], n["failed"], n["queued"]) for n in d["nodes"]],
                         [("vps1", 2, 1, 0, 0), ("vps2", 0, 0, 1, 1)])
        out = fleet.report_text(d)
        self.assertIn("vps1 (Space Facts): 2 video(s) made", out)
        self.assertIn("vps2 (any channel): 0 video(s) made, 1 failed, 1 queued", out)
        self.assertIn('- vps1 "Saturn" (a): the sound is silent. Fix it: fleet fix vps1 a', out)
        self.assertIn("- vps2 c: provider exited 1. Again: fleet retry vps2 c", out)
        self.assertIn("Needs you:\n- vps2: paused", out)
        self.assertNotIn("old", out)

    def test_the_newest_come_first(self):
        """It has room for 8 of each, so what happened last on any VPS is never the part left out."""
        ago = lambda m: fleet.stamp_at(time.time() - m * 60)  # noqa: E731
        bad = {"ok": False, "problems": ["no sound"]}
        jobs = [{"node": "vps1", "id": f"v{i}", "state": "done", "finished_at": ago(600 - i), "check": bad} for i in range(9)]
        jobs += [{"node": "vps1", "id": f"f{i}", "state": "failed", "finished_at": ago(600 - i)} for i in range(9)]
        jobs += [{"node": "vps2", "id": "v-last", "state": "done", "finished_at": ago(5), "check": bad},
                 {"node": "vps2", "id": "f-last", "state": "failed", "finished_at": ago(5)}]
        out = fleet.report_text(self.report(jobs))
        self.assertIn("Videos with problems:\n- vps2 v-last: no sound.", out)
        self.assertIn("Failed:\n- vps2 f-last: failed.", out)
        self.assertIn("- and 2 more (fleet jobs)", out)
        self.assertNotIn("- vps1 v1:", out)  # the oldest wait in fleet jobs

    def test_what_a_change_put_right(self):
        now = fleet.now_iso()
        job = lambda jid, state="done", **kw: dict({"node": "vps1", "id": jid, "state": state, "finished_at": now,  # noqa: E731
                                                    "started_at": now}, **kw)
        bad = {"ok": False, "problems": ["the sound is silent"]}
        d = self.report([job("a", check=bad), job("a-f1", fix_of="a", fix_say="add sound", check={"ok": True}),
                         job("b", check=bad), job("b-f1", "running", fix_of="b", finished_at=None),
                         job("c", "failed", reason="timed out after 180m", exit_code=124),
                         job("d", "failed", reason="provider claude has no credentials on vps1", exit_code=78),
                         job("e", "failed", reason="provider exited 1", exit_code=1), job("e-f1", fix_of="e", check={"ok": True})])
        self.assertEqual((d["nodes"][0]["made"], d["nodes"][0]["changed"]), (2, 2))
        out = fleet.report_text(d)
        self.assertIn("vps1 (Space Facts): 2 video(s) made, 2 changed or finished, 3 failed, 1 running", out)
        self.assertIn("- vps1 b: the sound is silent. Being fixed: b-f1", out)
        self.assertIn("- vps1 c: timed out after 180m. Finish it: fleet fix vps1 c", out)
        self.assertIn("- vps1 d: provider claude has no credentials on vps1. Again: fleet retry vps1 d", out)
        self.assertNotIn("- vps1 a:", out)  # its change put it right
        self.assertNotIn("- vps1 e:", out)

    def test_quiet_day_and_a_silent_vps(self):
        out = fleet.report_text(self.report([], silent=["vps2"]))
        self.assertIn("vps2 (any channel): did not answer", out)
        self.assertTrue(out.endswith("Nothing needs you."))


# --------------------------------------------------------------------------- week plan

class PlanTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.nodes["vps2"].channels = "History"
        self.cfg.path.write_text("", encoding="utf-8")
        self.today = fleet.datetime.now().date()

    def plan(self, *specs, action="show", **kw):
        base = dict(action=action, args=list(specs), week=None, status=None, channel=None, day=None, time=None,
                    title=None, brief=None, quiet=False, dry_run=False, json=False)
        base.update(kw)
        return quietly(fleet.cmd_plan, self.cfg, argparse.Namespace(**base))

    def items(self):
        return fleet.load_plan(self.cfg)["items"]

    def day(self, n):
        return (self.today + fleet.timedelta(days=n)).isoformat()

    def test_numbers(self):
        plan = {"items": [{"id": 3, "status": "draft"}, {"id": 4, "status": "approved"}, {"id": 5, "status": "draft"}]}
        self.assertEqual(fleet.plan_ids(["1-3", "#7,9", "all"], plan), [1, 2, 3, 7, 9, 5])
        with self.assertRaisesRegex(fleet.FleetError, "not a plan number"):
            fleet.plan_ids(["three"], plan)
        self.assertEqual(fleet.compact_ids([{"id": k} for k in (7, 3, 4, 5, 9, 10)]), "3-5,7,9-10")

    def test_week_range(self):
        lo, hi = fleet.week_range("next")
        self.assertEqual((lo.weekday(), (hi - lo).days), (0, 6))
        self.assertGreater(lo, self.today)
        lo, hi = fleet.week_range("this")
        self.assertEqual((lo, hi.weekday()), (self.today, 6))

    def test_slots_follow_each_channels_days(self):
        chans = self.tmp / "channels"
        chans.mkdir()
        (chans / "history.json").write_text(json.dumps({"channel": "History", "prompt": "x",
                                                         "plan": {"days": ["mon", "Thursday"], "time": "07:30"}}),
                                            encoding="utf-8")
        rc, out, _ = self.plan(action="slots", week="next", json=True)
        slots = json.loads(out)
        self.assertEqual(len([s for s in slots if s["channel"] == "Space Facts"]), 7)
        self.assertEqual([(s["weekday"], s["time"]) for s in slots if s["channel"] == "History"],
                         [("Mon", "07:30"), ("Thu", "07:30")])

    def test_import_approve_and_run(self):
        src = self.tmp / "next.json"
        src.write_text(json.dumps([
            {"channel": "space facts", "day": self.day(0), "time": "00:00", "title": "Saturn", "brief": "rings"},
            {"channel": "History", "day": self.day(1), "title": "Printing", "brief": "Gutenberg"}]), encoding="utf-8")
        rc, out, _ = self.plan(str(src), action="import")
        self.assertEqual(rc, 0)
        self.assertIn("2 topic(s) wait for the owner's yes: fleet plan approve 1-2", out)
        self.assertEqual([(i["id"], i["channel"], i["status"], i["time"]) for i in self.items()],
                         [(1, "Space Facts", "draft", "00:00"), (2, "History", "draft", "09:00")])
        self.assertIn("already planned as #1", self.plan(str(src), action="import")[1])  # importing again adds nothing
        self.assertEqual(len(self.items()), 2)
        sent = []

        def dispatch(cfg, jobs, spec, dry_run, as_json):
            sent.extend(jobs)
            print(json.dumps([{"node": "vps1", "id": j["id"], "channel": j["channel"]} for j in jobs]))
            return 0
        with mock.patch.object(fleet, "dispatch_jobs", dispatch):
            self.assertIn("nothing is due yet", self.plan(action="run")[1])  # drafts are never queued
            self.assertIn("approved #1", self.plan("all", action="approve")[1])
            rc, out, _ = self.plan(action="run", quiet=True)
        self.assertEqual(rc, 0)
        self.assertEqual([j["title"] for j in sent], ["Saturn"])  # #2 waits for its day
        job = sent[0]
        self.assertEqual((job["channel"], job["plan_id"]), ("Space Facts", 1))
        self.assertIn('"Saturn"', job["prompt"])
        topic = {f["path"]: f["content"] for f in job["files"]}["topic.md"]
        self.assertIn("# Saturn", topic)
        self.assertIn("rings", topic)
        self.assertIn("queued #1 ", out)
        done = {i["id"]: i for i in self.items()}
        self.assertEqual((done[1]["status"], done[1]["node"], done[1]["job_id"]), ("queued", "vps1", job["id"]))
        self.assertEqual(done[2]["status"], "approved")
        with mock.patch.object(fleet, "dispatch_jobs", dispatch):
            self.assertEqual(self.plan(action="run", quiet=True)[1], "")  # nothing new: a quiet run prints nothing
        self.assertIn("already queued", self.plan("1", action="reject")[1])

    def test_a_run_that_stopped_half_way_does_not_queue_twice(self):
        fleet.save_plan(self.cfg, {"next_id": 2, "items": [
            {"id": 1, "channel": "History", "day": self.day(0), "time": "00:00", "title": "T", "status": "approved",
             "job_id": "20260101-000000-history-abcde"}]})

        def dispatch(cfg, jobs, spec, dry_run, as_json):
            print(f"fleet: vps2: could not queue {jobs[0]['id']}: job id {jobs[0]['id']} already exists on vps2",
                  file=sys.stderr)
            print("[]")
            return 1
        with mock.patch.object(fleet, "dispatch_jobs", dispatch):
            self.plan(action="run")
        self.assertEqual((self.items()[0]["status"], self.items()[0]["node"]), ("queued", "vps2"))

    def test_a_vps_that_cannot_take_it_is_tried_again(self):
        fleet.save_plan(self.cfg, {"next_id": 2, "items": [
            {"id": 1, "channel": "History", "day": self.day(0), "time": "00:00", "title": "T", "status": "approved"}]})

        def dispatch(cfg, jobs, spec, dry_run, as_json):
            print(f"fleet: {jobs[0]['id']}: channel 'History' is made on vps2, and no VPS can take a claude job",
                  file=sys.stderr)
            print("[]")
            return 1
        with mock.patch.object(fleet, "dispatch_jobs", dispatch):
            out = self.plan(action="run", quiet=True)[1]
            self.assertIn("NOT QUEUED #1", out)
            self.assertEqual(self.plan(action="run", quiet=True)[1], "")  # not every hour
        item = self.items()[0]
        self.assertEqual((item["status"], item["tries"]), ("approved", 2))
        self.assertIn("no VPS can take", item["error"])
        d = mock.patch.object(fleet, "parallel", return_value={"vps1": healthy(), "vps2": healthy()})
        with d, mock.patch.object(fleet, "fetch_jobs", return_value=([], [])):
            self.assertIn("Week plan: #1 ", fleet.report_text(fleet.report_data(self.cfg, 24)))

    def test_channel_job_file_and_placeholders(self):
        chans = self.tmp / "channels"
        chans.mkdir()
        (chans / "space-facts.json").write_text(json.dumps({
            "prompt": "Make {title} for {channel} on {day}. {brief}", "checks": {"vertical": True},
            "files": [{"path": "brief.md", "content": "Topic: {title} {unknown}"}],
            "plan": {"days": "weekdays"}, "max_turns": 50}), encoding="utf-8")
        item = {"id": 7, "channel": "Space Facts", "day": "2026-12-01", "title": "Rings {brief}", "brief": "B"}
        job = fleet.plan_job(self.cfg, item)
        self.assertEqual(job["prompt"], "Make Rings {brief} for Space Facts on 2026-12-01. B")  # one pass only
        self.assertEqual(job["checks"], {"vertical": True})
        self.assertEqual(job["max_turns"], 50)
        self.assertNotIn("plan", job)
        files = {f["path"]: f["content"] for f in job["files"]}
        self.assertEqual(files["brief.md"], "Topic: Rings {brief} {unknown}")
        self.assertIn("topic.md", files)
        (chans / "space-facts.json").write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(fleet.FleetError, "space-facts.json"):
            fleet.plan_job(self.cfg, item)
        # a file with only the days and time still gets the full default prompt
        (chans / "space-facts.json").write_text(json.dumps({"plan": {"days": "mon", "time": "07:30"}}), encoding="utf-8")
        job = fleet.plan_job(self.cfg, item)
        self.assertIn("Make one video for the channel \"Space Facts\"", job["prompt"])
        self.assertIn("metadata.json", job["prompt"])
        self.assertEqual(job["timeout_minutes"], 180)

    def test_checks_on_what_hermes_sends(self):
        def bad(raw, words):
            with self.assertRaisesRegex(fleet.FleetError, words):
                fleet.plan_item(self.cfg, raw, "item")
        bad({"channel": "Cooking", "day": self.day(1), "title": "x"}, "no VPS makes videos for channel 'Cooking'")
        bad({"channel": "History", "day": "tomorrow", "title": "x"}, "must be a date")
        bad({"channel": "History", "day": self.day(-1), "title": "x"}, "in the past")
        bad({"channel": "History", "day": self.day(1), "time": "9am", "title": "x"}, "HH:MM")
        bad({"channel": "History", "day": self.day(1), "title": ""}, "title")
        bad(["History"], "an object")
        rc, out, _ = self.plan(action="add", channel="History", day=self.day(2), title="Rome", brief="")
        self.assertIn("added #1", out)
        self.assertIn("changed #1", self.plan("1", action="edit", title="Rome, briefly")[1])
        self.assertEqual(self.items()[0]["title"], "Rome, briefly")
        self.assertIn("removed #1", self.plan("1", action="remove")[1])
        self.assertEqual(self.items(), [])

    def test_the_lock(self):
        lock = self.tmp / "plan.lock"
        with fleet.plan_locked(self.cfg):
            self.assertTrue(lock.exists())
        self.assertFalse(lock.exists())
        lock.write_text("", encoding="utf-8")
        os.utime(lock, (1, 1))  # left behind long ago by a crash
        with fleet.plan_locked(self.cfg):
            pass
        self.assertFalse(lock.exists())


# --------------------------------------------------------------------------- ideas

class IdeasTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.cfg = make_cfg(self.tmp, "vps1")
        self.cfg.path.write_text("", encoding="utf-8")

    def ideas(self, action="list", *args, **kw):
        base = dict(action=action, args=list(args), note=None, title=None, status=None, at=None, to=None, json=False)
        base.update(kw)
        return quietly(fleet.cmd_ideas, self.cfg, argparse.Namespace(**base))

    def keep(self, *titles):
        fleet.ideas_file(self.cfg).write_text(json.dumps({"version": 1, "ideas": [{"title": t} for t in titles]}),
                                              encoding="utf-8")

    def titles(self):
        return [i["title"] for i in fleet.load_ideas(self.cfg)["ideas"]]

    def test_the_starter_list_until_the_owner_changes_it(self):
        rc, out, _ = self.ideas()
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("1. Post everywhere\n   Each short also goes"), out)
        self.assertIn(f"{len(fleet.STARTER_IDEAS)}. Trend looker [built]\n   The zeppelin over the lot", out)
        self.assertIn("These are the starter ideas", out)
        self.assertFalse(fleet.ideas_file(self.cfg).exists())  # looking writes nothing
        rc, out, _ = self.ideas("add", "Weekly", "summary", note=" On Sundays: what was made. ")
        self.assertEqual(out, f"added {len(fleet.STARTER_IDEAS) + 1}. Weekly summary\n")
        d = json.loads(fleet.ideas_file(self.cfg).read_text(encoding="utf-8"))
        self.assertNotIn("starter", d)
        self.assertEqual(d["ideas"][0]["title"], "Post everywhere")
        self.assertEqual(d["ideas"][-1], {"title": "Weekly summary", "note": "On Sundays: what was made.", "status": "idea",
                                          "added": fleet.datetime.now().date().isoformat()})
        self.assertNotIn("starter ideas", self.ideas()[1])
        self.assertFalse(fleet.ideas_file(self.cfg).with_name("ideas.lock").exists())

    def test_add_edit_move_and_remove(self):
        self.keep(*"ABCD")
        self.assertEqual(self.ideas("add", "E", at=1)[1], "added 1. E\n")
        self.assertEqual(self.ideas("move", "5", to="2")[1], "moved D from 5 to 2\n")
        self.assertEqual(self.ideas("move", "#1", "3")[1], "moved E from 1 to 3\n")  # `move 1 3` works too
        self.assertEqual(self.titles(), list("DAEBC"))
        self.assertEqual(self.ideas("edit", "1", status="built")[1], "changed 5. D [built]\n")  # built: to the end
        self.assertEqual(self.titles(), list("AEBCD"))
        self.assertEqual(self.ideas("edit", "2", title=" E  two ", note="  why  ", status="next")[1], "changed 2. E two [next]\n")
        i = fleet.load_ideas(self.cfg)["ideas"][1]
        self.assertEqual((i["title"], i["note"], i["status"]), ("E two", "why", "next"))
        self.assertEqual(self.ideas("remove", "1,3", "1")[1], "removed 1. A\nremoved 3. B\n")
        got = json.loads(self.ideas(json=True)[1])
        self.assertEqual([(i["n"], i["title"], i["status"]) for i in got], [(1, "E two", "next"), (2, "C", "idea"), (3, "D", "built")])
        with self.assertRaises(fleet.FleetError):
            self.ideas("remove", "1", "9")  # one wrong number: nothing goes
        self.assertEqual(len(self.titles()), 3)

    def test_mistakes(self):
        self.keep("A")
        for args, kw, msg in [(("add",), {}, "needs a title"), (("add", "x" * 81), {}, "keep the title short"),
                              (("add", "x"), {"note": "y" * 1001}, "1000 at most"), (("add", "x"), {"at": 3}, "--at must be 1 to 2"),
                              (("edit", "1"), {}, "say what changes"), (("edit", "2"), {"title": "x"}, "not an idea number"),
                              (("move", "1"), {}, "usage: fleet ideas move"), (("remove",), {}, "name the idea numbers"),
                              (("remove", "1-3"), {}, "not an idea number")]:
            with self.subTest(args=args), self.assertRaisesRegex(fleet.FleetError, msg):
                self.ideas(*args, **kw)
        self.keep()
        with self.assertRaisesRegex(fleet.FleetError, "the ideas list is empty"):
            self.ideas("remove", "1")
        self.assertEqual(self.ideas()[1], 'no ideas yet: fleet ideas add "Title" --note "what it does"\n')

    def test_a_broken_file_is_named_and_the_studio_says_so(self):
        fleet.ideas_file(self.cfg).write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(fleet.FleetError, "ideas.json cannot be read"):
            fleet.load_ideas(self.cfg)
        got = fleet.studio_ideas(self.cfg)
        self.assertEqual(got["ideas"], [])
        self.assertIn("ideas.json cannot be read", got["ideas_error"])
        fleet.ideas_file(self.cfg).write_text(json.dumps({"ideas": [{"title": "A", "status": "weird"}, {"note": "no title"}, 3]}),
                                              encoding="utf-8")
        self.assertEqual(fleet.studio_ideas(self.cfg), {"ideas": [{"title": "A", "note": "", "status": "idea"}],
                                                       "ideas_starter": False})

    def test_the_example_lot_has_the_same_starter_ideas(self):
        js = (REPO / "home" / "studio" / "studio-data.js").read_text(encoding="utf-8")
        for title, note, status in fleet.STARTER_IDEAS:
            self.assertIn(f"{{ title: {json.dumps(title)}, note: {json.dumps(note)}, status: {json.dumps(status)} }}", js)
        start = js.index("const IDEAS = [")
        self.assertEqual(js[start:js.index("];", start)].count("{ title: "), len(fleet.STARTER_IDEAS))

    def test_command_line(self):
        a = fleet.parse_cli(["ideas"])
        self.assertEqual((a.action, a.args), ("list", []))
        a = fleet.parse_cli(["ideas", "add", "Trend", "looker", "--note", "A zeppelin", "--at", "1"])
        self.assertEqual((a.action, a.args, a.note, a.at), ("add", ["Trend", "looker"], "A zeppelin", 1))
        a = fleet.parse_cli(["ideas", "move", "3", "--to", "1"])
        self.assertEqual((a.args, a.to), (["3"], "1"))
        self.assertEqual(fleet.parse_cli(["ideas", "edit", "2", "--status", "built"]).status, "built")


# --------------------------------------------------------------------------- publishing

class FakePlatforms:
    """One local server that answers like Google, YouTube, TikTok and Instagram do
    (the CLI talks to it through FLEET_PUBLISH_FAKE_API)."""

    def __init__(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from urllib.parse import parse_qs, urlparse
        self.calls, self.ig_status, self.got = [], ["IN_PROGRESS", "FINISHED"], {"yt": 0, "tt": 0}
        self.yt_search, self.yt_videos, self.yt_fail = {}, {}, None  # the YouTube Data API, for the trend looker
        self.yt_channels, self.yt_playlists = {}, {}  # and for the box office: channels, their uploads
        self.tt_scope, self.tt_pages, self.tt_fail = "user.info.basic,video.upload", [], None  # TikTok's Display API
        self.ig_media, self.ig_insights = [], {}  # Instagram: the account's posts, and each one's insights
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, code, obj=None, headers=None):
                body = json.dumps({} if obj is None else obj).encode()
                self.send_response(code)
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.route("GET")

            def do_POST(self):
                self.route("POST")

            def do_PUT(self):
                self.route("PUT")

            def route(self, method):
                u = urlparse(self.path)
                size = int(self.headers.get("Content-Length") or 0)
                data = self.rfile.read(size) if size else b""
                form = {k: v[0] for k, v in parse_qs(data.decode("latin-1")).items()} \
                    if "form-urlencoded" in (self.headers.get("Content-Type") or "") else {}
                fake.calls.append({"method": method, "path": u.path, "query": parse_qs(u.query), "form": form,
                                   "headers": dict(self.headers), "data": data})
                rng = re.match(r"bytes (\d+)-(\d+)/(\d+)", self.headers.get("Content-Range") or "")
                p = u.path
                if p == "/google_token":
                    tok = {"access_token": "g-" + form.get("grant_type", "?"), "expires_in": 3599}
                    if form.get("grant_type") == "authorization_code":
                        tok["refresh_token"] = "google-refresh"
                    return self.answer(200, tok)
                if p == "/youtube_upload/videos":
                    return self.answer(200, headers={"Location": fake.base + "/yt-session"})
                if p == "/yt-session":
                    first, last, total = map(int, rng.groups())
                    fake.got["yt"] += last - first + 1
                    if last + 1 < total:
                        return self.answer(308, headers={"Range": f"bytes=0-{last}"})
                    return self.answer(200, {"id": "vid123"})
                if p == "/youtube_upload/thumbnails/set":
                    return self.answer(200, {"items": []})
                if p == "/tiktok_api/oauth/token/":
                    return self.answer(200, {"access_token": "tt-" + form.get("grant_type", "?"), "expires_in": 86400,
                                             "refresh_token": "tiktok-refresh-2", "refresh_expires_in": 31536000,
                                             "open_id": "open-1", "scope": fake.tt_scope})
                if p == "/tiktok_api/post/publish/inbox/video/init/":
                    return self.answer(200, {"data": {"publish_id": "pub-1", "upload_url": fake.base + "/tt-upload"},
                                             "error": {"code": "ok", "message": ""}})
                if p == "/tt-upload":
                    first, last, total = map(int, rng.groups())
                    fake.got["tt"] += len(data)
                    return self.answer(201 if last + 1 == total else 206)
                if p == "/tiktok_api/post/publish/status/fetch/":
                    return self.answer(200, {"data": {"status": "SEND_TO_USER_INBOX"}, "error": {"code": "ok"}})
                if p == "/tiktok_api/video/list/":
                    if fake.tt_fail:
                        return self.answer(*fake.tt_fail)
                    page = int(json.loads(data or b"{}").get("cursor") or 0)
                    return self.answer(200, {"data": {"videos": fake.tt_pages[page] if page < len(fake.tt_pages) else [],
                                                      "cursor": page + 1, "has_more": page + 1 < len(fake.tt_pages)},
                                             "error": {"code": "ok", "message": ""}})
                if p == "/instagram_api/me":
                    if parse_qs(u.query).get("access_token") == ["bad-token"]:
                        return self.answer(400, {"error": {"message": "Invalid OAuth access token - Cannot parse access token"}})
                    return self.answer(200, {"user_id": "1789", "username": "spacefacts", "followers_count": 321})
                if p == "/instagram_api/1789/media" and method == "GET":
                    return self.answer(200, {"data": fake.ig_media})
                ins = re.match(r"^/instagram_api/([\w-]+)/insights$", p)
                if ins:
                    x = fake.ig_insights.get(ins.group(1))
                    if isinstance(x, tuple):
                        return self.answer(*x)
                    return self.answer(200, {"data": [{"name": k, "period": "lifetime", "values": [{"value": v}]}
                                                      for k, v in (x or {}).items()]})
                if p == "/instagram_api/1789/media":
                    return self.answer(200, {"id": "container-1"})
                if p == "/instagram_api/container-1":
                    return self.answer(200, {"status_code": fake.ig_status.pop(0)})
                if p == "/instagram_api/1789/media_publish":
                    return self.answer(200, {"id": "media-1"})
                if p == "/instagram_root/refresh_access_token":
                    return self.answer(200, {"access_token": "ig-renewed", "expires_in": 5184000})
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                if p.startswith("/youtube_data/") and fake.yt_fail:
                    return self.answer(*fake.yt_fail)
                if p == "/youtube_data/search":
                    ids = fake.yt_search.get(q.get("q"), [])
                    return self.answer(200, {"items": [{"id": {"kind": "youtube#video", "videoId": i}} for i in ids]})
                if p == "/youtube_data/videos":
                    return self.answer(200, {"items": [fake.yt_videos[i] for i in q["id"].split(",")
                                                       if i in fake.yt_videos]})
                if p == "/youtube_data/channels":
                    if "," in (q.get("id") or ""):  # the niche scout asks for up to 50 at once
                        return self.answer(200, {"items": [fake.yt_channels[i] for i in q["id"].split(",")
                                                           if i in fake.yt_channels]})
                    c = fake.yt_channels.get(q.get("forHandle") or q.get("id"))
                    return self.answer(200, {"items": [c] if c else []})
                if p == "/youtube_data/playlistItems":
                    if q.get("playlistId") not in fake.yt_playlists:
                        return self.answer(404, {"error": {"message": "The playlist cannot be found."}})
                    return self.answer(200, {"items": [{"contentDetails": {"videoId": i}}
                                                       for i in fake.yt_playlists[q["playlistId"]]]})
                if p == "/youtube_data/videoCategories":
                    if q.get("key") == "good-key":
                        return self.answer(200, {"items": [{"id": "1"}]})
                    return self.answer(400, {"error": {"message": "API key not valid. Please pass a valid API key."}})
                return self.answer(404, {"error": {"message": f"no route {method} {p}"}})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def paths(self, method=None):
        return [c["path"] for c in self.calls if method in (None, c["method"])]

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class PublishTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.fake = FakePlatforms()
        self.addCleanup(self.fake.close)
        env = mock.patch.dict(os.environ, {"FLEET_PUBLISH_FAKE_API": self.fake.base, "FLEET_PUBLISH_POLL_SECONDS": "0",
                                           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        env.start()
        self.addCleanup(env.stop)
        self.cfg = make_cfg(self.tmp, "vps1")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.path.write_text("", encoding="utf-8")
        self.pub = self.cfg.secrets_dir / "publish"
        self.pub.mkdir(parents=True)
        self.browser_saw = []

    def args(self, **kw):
        base = dict(node=None, job_id=None, to=None, at=None, now=False, video_url=None, channel=None, anyway=False,
                    dry_run=False, json=False, login=None, made_for_kids=None, no_ai_label=False, ig_user_id=None,
                    port=0, accounts=False)
        base.update(kw)
        return argparse.Namespace(**base)

    def browser(self, url):
        """Stands in for the owner's browser: it signs in and goes back to the CLI."""
        from urllib.parse import parse_qs, urlparse
        q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        self.browser_saw.append(q)
        back = f"{q['redirect_uri']}?code=the-code&state={q['state']}"
        threading.Thread(target=lambda: urllib_get(back), daemon=True).start()
        return True

    def login(self, platform, **kw):
        with mock.patch("webbrowser.open", side_effect=self.browser):
            return quietly(fleet.cmd_publish, self.cfg, self.args(login=platform, channel="space facts", **kw))

    def job(self, size=600_000, check=True, jid="20261124-090000-space-facts-abcde"):
        d = self.cfg.results_dir / "vps1" / jid
        (d / "output").mkdir(parents=True)
        (d / "logs").mkdir()
        (d / "output" / "video.mp4").write_bytes(os.urandom(size))
        (d / "output" / "thumbnail.png").write_bytes(b"\x89PNG fake")
        (d / "output" / "metadata.json").write_text(json.dumps({
            "title": "Five facts about Saturn", "description": "Rings.", "tags": ["space", "saturn rings"]}),
            encoding="utf-8")
        (d / "job.json").write_text(json.dumps({"channel": "Space Facts", "language": "Brazilian Portuguese"}), encoding="utf-8")
        verdict = {"ok": True, "problems": [], "video": "output/video.mp4"} if check else \
            {"ok": False, "problems": ["the sound is silent"], "video": "output/video.mp4"}
        (d / "logs" / "check.json").write_text(json.dumps(verdict), encoding="utf-8")
        return jid, d

    def test_youtube_sign_in_and_private_draft(self):
        with self.assertRaisesRegex(fleet.FleetError, "no Google app yet"):
            self.login("youtube", made_for_kids="no")  # the owner's own OAuth client comes first
        (self.pub / "youtube-client.json").write_text(json.dumps(
            {"installed": {"client_id": "cid", "client_secret": "csecret"}}), encoding="utf-8")
        rc, out, err = self.login("youtube", made_for_kids="no")
        self.assertEqual(rc, 0, err)
        q = self.browser_saw[-1]
        self.assertEqual((q["scope"], q["code_challenge_method"], q["access_type"]), (fleet.YOUTUBE_SCOPE, "S256", "offline"))
        self.assertTrue(q["redirect_uri"].startswith("http://127.0.0.1:"))
        token_call = [c for c in self.fake.calls if c["path"] == "/google_token"][-1]["form"]
        self.assertEqual(len(token_call["code_verifier"]), 64)
        acct_file = self.pub / "youtube-space-facts.json"
        acct = json.loads(acct_file.read_text(encoding="utf-8"))
        self.assertEqual((acct["refresh_token"], acct["made_for_kids"], acct["synthetic_media"], acct["channel"]),
                         ("google-refresh", False, True, "Space Facts"))
        if POSIX:
            self.assertEqual(acct_file.stat().st_mode & 0o777, 0o600)
        jid, d = self.job()
        acct["expires_at"] = 0  # an old access token: it is renewed first
        acct_file.write_text(json.dumps(acct), encoding="utf-8")
        with mock.patch.object(fleet, "YOUTUBE_CHUNK", 256 * 1024):
            rc, out, err = quietly(fleet.cmd_publish, self.cfg, self.args(node="vps1", job_id=jid, to="youtube"))
        self.assertEqual(rc, 0, err)
        self.assertIn("uploaded as a private draft, it stays private until you publish it", out)
        self.assertIn("https://studio.youtube.com/video/vid123/edit (thumbnail set)", out)
        insert = next(c for c in self.fake.calls if c["path"] == "/youtube_upload/videos")
        meta = json.loads(insert["data"])
        self.assertEqual(meta["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                                          "containsSyntheticMedia": True})
        self.assertEqual(meta["snippet"]["tags"], ["space", "saturn rings"])
        self.assertEqual((meta["snippet"]["defaultLanguage"], meta["snippet"]["defaultAudioLanguage"]), ("pt", "pt"))
        self.assertEqual(insert["headers"]["Authorization"], "Bearer g-refresh_token")
        self.assertEqual(self.fake.paths("PUT"), ["/yt-session"] * 3)
        self.assertEqual(self.fake.got["yt"], 600_000)
        self.assertEqual(json.loads((d / "publish.json").read_text(encoding="utf-8"))["youtube"]["video_id"], "vid123")
        log = [json.loads(x) for x in (self.cfg.results_dir / "publish.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual((log[-1]["platform"], log[-1]["id"]), ("youtube", jid))
        self.assertEqual(fleet.publish_summary(self.cfg, 0), {"youtube": 1})
        # it does not go to the same place twice by accident: after a try that worked for one of two platforms, say
        fleet.save_private(self.cfg, self.pub / "tiktok-space-facts.json", {"access_token": "t"})
        with self.assertRaisesRegex(fleet.FleetError, r"^this video went to youtube on .* \(https://studio\.youtube\.com/video/vid123/edit\) "
                                    r"already\. For the rest: --to tiktok\. To send it there again, add --anyway$"):
            fleet.cmd_publish(self.cfg, self.args(node="vps1", job_id=jid, to="youtube,tiktok"))
        self.assertEqual(self.fake.paths().count("/youtube_upload/videos"), 1)
        self.assertEqual(quietly(fleet.cmd_publish, self.cfg, self.args(node="vps1", job_id=jid, to="youtube", anyway=True))[0], 0)
        self.assertEqual(self.fake.paths().count("/youtube_upload/videos"), 2)

    def test_other_versions_of_the_video(self):
        fleet.save_private(self.cfg, self.pub / "youtube-space-facts.json", {"access_token": "t"})
        jid, first = self.job(size=1000)

        def say(job):
            return quietly(fleet.cmd_publish, self.cfg, self.args(node="vps1", job_id=job, to="youtube", dry_run=True))
        self.assertEqual(say(jid)[2], "")
        for k, state in ((1, "done"), (2, "done"), (3, "failed")):
            _, d = self.job(size=1000, jid=f"{jid}-f{k}")
            (d / "status.json").write_text(json.dumps({"state": state}), encoding="utf-8")
            (d / "job.json").write_text(json.dumps({"channel": "Space Facts", "fix": {"of": jid, "say": f"make  the\ncaptions bigger {k}"}}),
                                        encoding="utf-8")
        self.job(size=1000, jid="20261124-090000-space-facts-other")
        self.assertEqual(say(jid)[2], f"note: {jid}-f2 is a newer version of this video (make the captions bigger 2). This sends {jid}, as you named it\n")
        self.assertEqual(say(f"{jid}-f2")[2], "")  # the newest one that is done
        (first / "publish.json").write_text(json.dumps({"youtube": {"at": "2026-11-25T10:00:00Z", "studio_url": "https://studio.youtube.com/video/v1/edit"},
                                                        "tiktok": {"at": "2026-11-25T10:00:00Z"}}), encoding="utf-8")
        self.assertRegex(say(f"{jid}-f2")[2], rf"^note: {jid}, another version of this video, went to youtube on .* \(https://studio\.youtube\.com/"
                         r"video/v1/edit\)\. Delete it there if this one takes its place\n$")

    def test_youtube_goes_public_only_at_the_time_asked(self):
        (self.pub / "youtube-client.json").write_text(json.dumps({"installed": {"client_id": "c", "client_secret": "s"}}),
                                                      encoding="utf-8")
        self.login("youtube", made_for_kids="yes")
        jid, _ = self.job()
        when = (fleet.datetime.now() + fleet.timedelta(days=2)).strftime("%Y-%m-%d %H:%M")
        rc, out, err = quietly(fleet.cmd_publish, self.cfg, self.args(node="vps1", job_id=jid, to="youtube", at=when))
        self.assertEqual(rc, 0, err)
        status = json.loads(next(c for c in self.fake.calls if c["path"] == "/youtube_upload/videos")["data"])["status"]
        self.assertEqual((status["privacyStatus"], status["selfDeclaredMadeForKids"]), ("private", True))
        self.assertTrue(status["publishAt"].endswith("Z"))
        self.assertIn("goes public by itself", out)
        with self.assertRaisesRegex(fleet.FleetError, "15 minutes from now"):
            fleet.publish_at("2020-01-01 10:00")

    def test_tiktok_inbox(self):
        with self.assertRaisesRegex(fleet.FleetError, "fill in your TikTok app"):
            self.login("tiktok")
        self.assertEqual(json.loads((self.pub / "tiktok-app.json").read_text(encoding="utf-8")),
                         {"client_key": "", "client_secret": ""})  # a template to fill in
        (self.pub / "tiktok-app.json").write_text(json.dumps({"client_key": "ck", "client_secret": "cs"}),
                                                  encoding="utf-8")
        port = free_port()
        with mock.patch.object(fleet, "TIKTOK_PORT", port):
            rc, out, err = self.login("tiktok")
        self.assertEqual(rc, 0, err)
        q = self.browser_saw[-1]
        self.assertEqual(q["redirect_uri"], f"http://127.0.0.1:{port}/callback/")
        self.assertRegex(q["code_challenge"], r"^[0-9a-f]{64}$")  # hex, as TikTok's desktop kit wants
        self.assertEqual(q["scope"], "user.info.basic,video.upload")
        jid, _ = self.job(size=2_500_000)
        with mock.patch.object(fleet, "TIKTOK_CHUNK", 1_000_000):
            rc, out, err = quietly(fleet.cmd_publish, self.cfg, self.args(node="vps1", job_id=jid, to="tiktok"))
        self.assertEqual(rc, 0, err)
        init = json.loads(next(c for c in self.fake.calls if c["path"].endswith("/inbox/video/init/"))["data"])
        self.assertEqual(init["source_info"], {"source": "FILE_UPLOAD", "video_size": 2_500_000,
                                               "chunk_size": 1_000_000, "total_chunk_count": 2})
        ranges = [c["headers"]["Content-Range"] for c in self.fake.calls if c["path"] == "/tt-upload"]
        self.assertEqual(ranges, ["bytes 0-999999/2500000", "bytes 1000000-2499999/2500000"])  # the last takes the rest
        self.assertEqual(self.fake.got["tt"], 2_500_000)
        self.assertIn("is in your TikTok inbox", out)
        self.assertIn("#space #saturnrings", out)

    def test_instagram_posts_only_with_now(self):
        jid, _ = self.job()
        with self.assertRaisesRegex(fleet.FleetError, "Instagram has no drafts"):
            fleet.cmd_publish(self.cfg, self.args(node="vps1", job_id=jid, to="instagram"))
        with mock.patch("getpass.getpass", return_value=" ig-token "):
            rc, out, err = quietly(fleet.cmd_publish, self.cfg, self.args(login="instagram", channel="Space Facts"))
        self.assertEqual(rc, 0, err)
        acct_file = self.pub / "instagram-space-facts.json"
        acct = json.loads(acct_file.read_text(encoding="utf-8"))
        self.assertEqual((acct["access_token"], acct["user_id"], acct["username"]), ("ig-token", "1789", "spacefacts"))
        acct["refreshed_at"] -= 2 * 86400  # two days old: renewed before it is used
        acct_file.write_text(json.dumps(acct), encoding="utf-8")
        rc, out, err = quietly(fleet.cmd_publish, self.cfg, self.args(
            node="vps1", job_id=jid, to="instagram", now=True, video_url="https://media.example.test/v.mp4"))
        self.assertEqual(rc, 0, err)
        made = next(c for c in self.fake.calls if c["path"] == "/instagram_api/1789/media")["form"]
        self.assertEqual((made["media_type"], made["video_url"], made["access_token"]),
                         ("REELS", "https://media.example.test/v.mp4", "ig-renewed"))
        self.assertTrue(made["caption"].startswith("Five facts about Saturn"))
        self.assertIn("/instagram_api/1789/media_publish", self.fake.paths("POST"))
        self.assertIn("posted as a Reel (media media-1)", out)

    def test_instagram_shares_the_video_with_funnel_and_stops_after(self):
        seen = []
        with mock.patch.object(fleet, "tailscale_binary", return_value="tailscale"), \
                mock.patch.object(fleet, "tailscale_self", return_value=("100.64.0.1", "my-pc.tail-net.ts.net")), \
                mock.patch.object(fleet.subprocess, "run", side_effect=lambda argv, **kw: seen.append(argv) or ran()):
            with contextlib.redirect_stdout(io.StringIO()), fleet.shared_publicly(self.tmp / "v.mp4") as url:
                self.assertRegex(url, r"^https://my-pc\.tail-net\.ts\.net/fleet-[\w-]+\.mp4$")
        on, off = seen
        self.assertEqual(on[:4], ["tailscale", "funnel", "--bg", "--https=443"])
        self.assertEqual(off, ["tailscale", "funnel", "--https=443", on[4], "off"])
        self.assertEqual(on[4], "--set-path=" + url.split(".ts.net", 1)[1])

    def test_refusals(self):
        with self.assertRaisesRegex(fleet.FleetError, "run fleet pull vps1 first"):
            fleet.cmd_publish(self.cfg, self.args(node="vps1", job_id="nothing-here", to="youtube"))
        jid, _ = self.job(check=False)
        with self.assertRaisesRegex(fleet.FleetError, "the sound is silent.*--anyway"):
            fleet.cmd_publish(self.cfg, self.args(node="vps1", job_id=jid, to="youtube"))
        with self.assertRaisesRegex(fleet.FleetError, "no youtube account for Space Facts"):
            fleet.cmd_publish(self.cfg, self.args(node="vps1", job_id=jid, to="youtube", anyway=True))
        with self.assertRaisesRegex(fleet.FleetError, "not vimeo"):
            fleet.cmd_publish(self.cfg, self.args(node="vps1", job_id=jid, to="vimeo"))
        with self.assertRaisesRegex(fleet.FleetError, "--channel"):
            fleet.cmd_publish(self.cfg, self.args(login="youtube"))
        self.assertEqual(self.fake.calls, [])

    def test_dry_run_sends_nothing(self):
        (self.pub / "tiktok-space-facts.json").write_text(json.dumps({"platform": "tiktok", "channel": "Space Facts"}),
                                                          encoding="utf-8")
        jid, _ = self.job()
        rc, out, _ = quietly(fleet.cmd_publish, self.cfg, self.args(node="vps1", job_id=jid, to="tiktok", dry_run=True))
        self.assertEqual(rc, 0)
        self.assertIn("title: Five facts about Saturn", out)
        self.assertIn("an upload to the TikTok inbox", out)
        self.assertEqual(self.fake.calls, [])
        self.assertIn("tiktok", quietly(fleet.cmd_publish, self.cfg, self.args(accounts=True))[1])

    def test_captions(self):
        self.assertEqual(fleet.caption({"caption": " Mine "}), "Mine")
        self.assertEqual(fleet.caption({"title": "T", "description": "D", "tags": ["a b", "c-d"]}), "T\n\nD\n\n#ab #cd")
        self.assertEqual(len(fleet.caption({"title": "x" * 3000})), 2200)


def urllib_get(url: str) -> None:
    import urllib.request
    with urllib.request.urlopen(url, timeout=10) as r:
        r.read()


# --------------------------------------------------------------------------- the trend looker

class TrendsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.fake = FakePlatforms()
        self.addCleanup(self.fake.close)
        env = mock.patch.dict(os.environ, {"FLEET_PUBLISH_FAKE_API": self.fake.base,
                                           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        env.start()
        self.addCleanup(env.stop)
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.nodes["vps2"].channels = "History"
        self.cfg.path.write_text("", encoding="utf-8")
        (self.tmp / "channels").mkdir()
        (self.tmp / "channels" / "space-facts.json").write_text(json.dumps({
            "channel": "Space Facts", "plan": {"ideas": "Black holes, rockets and the Moon. Keep it simple."}}),
            encoding="utf-8")
        self.space = "Black holes|rockets|the Moon"  # what the looker searches for Space Facts

    def key(self, k="good-key"):
        fleet.save_private(self.cfg, fleet.trends_key_file(self.cfg), {"key": k})

    def video(self, vid, views, hours, title=None, by="Someone"):
        at = fleet.datetime.now(fleet.timezone.utc) - fleet.timedelta(hours=hours)
        self.fake.yt_videos[vid] = {"id": vid, "snippet": {
            "title": title or f"Video {vid} &amp; more", "channelTitle": by, "publishedAt": at.strftime("%Y-%m-%dT%H:%M:%SZ")},
            "statistics": {"viewCount": str(views)}}

    def trends(self, action="show", *args, **kw):
        base = dict(action=action, args=list(args), brief=None, source=None, words=None, region=None, language=None,
                    min=None, off=False, on=False, wake=False, json=False, swap=None)
        base.update(kw)
        return quietly(fleet.cmd_trends, self.cfg, argparse.Namespace(**base))

    def data(self):
        return fleet.load_trends(self.cfg)

    def rising(self):
        """Space Facts: a and c rise fast, b does not. History: nothing rises."""
        self.key()
        self.fake.yt_search = {self.space: ["a", "b", "c"], "History": ["h"]}
        self.video("a", 48_000, 4, title="Black hole &quot;spaghetti&quot;", by="Sky Lab")
        self.video("b", 3_000, 10)
        self.video("c", 20_000, 2)
        self.video("h", 500, 1)

    def test_what_it_looks_for(self):
        d = self.data()
        space, history = fleet.trend_watch(self.cfg, d, "Space Facts"), fleet.trend_watch(self.cfg, d, "History")
        self.assertEqual((space["words"], space["own_words"], space["min_vph"]), (["Black holes", "rockets", "the Moon"],
                                                                                 False, fleet.TRENDS_MIN_VPH))
        self.assertEqual(history["words"], ["History"])  # no week plan ideas: the channel's name
        self.assertEqual(fleet.watch_line(self.cfg, space), "Space Facts (made on vps1): looking for Black holes | "
                         "rockets | the Moon (from its week plan ideas), rising from 1,000 views an hour")
        rc, out, _ = self.trends("watch", "space facts", words="black holes, mars | comets", region="us", language="EN",
                                 min=500)
        self.assertEqual(out, "Space Facts (made on vps1): looking for black holes | mars | comets in US in the "
                              "language en, rising from 500 views an hour\n")
        self.assertIn("OFF, looking", self.trends("watch", "Space Facts", off=True)[1])
        self.assertNotIn("OFF", self.trends("watch", "Space Facts", on=True)[1])
        self.trends("watch", "Space Facts", words="", region="")
        w = fleet.trend_watch(self.cfg, self.data(), "Space Facts")
        self.assertEqual((w["words"], w["region"], w["language"], w["min_vph"]), (["Black holes", "rockets", "the Moon"],
                                                                                 "", "en", 500))
        for args, kw, msg in [(("Cooking",), {}, "no VPS makes videos for channel 'Cooking'"),
                              (("History",), {"region": "USA"}, "two-letter country code"),
                              (("History",), {"language": "gibberish"}, "a language or its code"),
                              (("History",), {"min": 0}, "1 or more"),
                              (("History",), {"words": ",".join("abcdefghi")}, "at most 8"),
                              (("History",), {"off": True, "on": True}, "not both"), ((), {}, "fleet trends watch")]:
            with self.subTest(kw=kw), self.assertRaisesRegex(fleet.FleetError, msg):
                self.trends("watch", *args, **kw)

    def test_a_look_wakes_hermes_once_for_what_rises(self):
        self.rising()
        rc, out, err = self.trends("look", wake=True)
        self.assertEqual((rc, err), (0, ""))
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("New videos rising fast on YouTube"), out)
        self.assertTrue(lines[1].startswith("Space Facts (made on vps1): looking for"), out)
        self.assertEqual(lines[2], '  yt:a  "Black hole "spaghetti"" by Sky Lab: 48,000 views in 4 h, 12,000 an hour. '
                                   "https://www.youtube.com/watch?v=a")
        self.assertTrue(lines[3].startswith("  yt:c  "), out)  # the fastest first; b and History do not rise
        self.assertEqual(len(lines), 4, out)
        search = [c["query"] for c in self.fake.calls if c["path"] == "/youtube_data/search"]
        self.assertEqual([q["q"][0] for q in search], ["History", self.space])  # the channels in name order
        q = search[1]
        self.assertEqual({k: q[k][0] for k in ("part", "type", "order", "maxResults", "key")},
                         {"part": "snippet", "type": "video", "order": "viewCount", "maxResults": "10", "key": "good-key"})
        self.assertRegex(q["publishedAfter"][0], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        d = self.data()
        self.assertEqual(d["quota"], {"day": fleet.quota_day(), "units": 2 * fleet.TRENDS_UNITS})
        self.assertEqual([f["id"] for f in d["finds"]["space-facts"]], ["yt:a", "yt:c", "yt:b"])
        self.assertEqual(d["looks"][-1]["rising"], 2)
        self.assertEqual(self.trends("look", wake=True)[1], fleet.WAKE_NOT + "\n")  # seen already: Hermes sleeps
        self.assertEqual(self.data()["finds"]["space-facts"][0]["first_seen"], d["finds"]["space-facts"][0]["first_seen"])
        rc, out, _ = self.trends("look")
        self.assertEqual(rc, 0)
        self.assertIn('  yt:a  "Black hole "spaghetti"" by Sky Lab: 48,000 views in 4 h, 12,000 an hour  RISING', out)
        self.assertIn("YouTube quota used today by the trend looker: 606 of 2,000 units", out)
        got = json.loads(self.trends("look", json=True)[1])
        self.assertEqual((got["new"], got["look"]["rising"]), ([], 2))

    def test_a_channel_with_a_pitch_is_quiet_and_the_budget_holds(self):
        self.rising()
        d = self.data()
        d["pitches"].append({"n": 1, "channel": "Space Facts", "title": "T", "status": "waiting", "at": fleet.now_iso()})
        fleet.save_trends(self.cfg, d)
        self.assertEqual(self.trends("look", wake=True)[1], fleet.WAKE_NOT + "\n")
        d = self.data()
        d["pitches"][0].update(status="dropped", at="2020-01-01T00:00:00Z", answered_at=fleet.now_iso())
        fleet.save_trends(self.cfg, d)
        self.assertIn("yt:a", self.trends("look", wake=True)[1])  # quiet no more, and those finds are still news
        self.cfg.trends_budget = 5 * fleet.TRENDS_UNITS + 50  # two looks so far: 4 calls of 101 units
        rc, out, err = self.trends("look")
        self.assertEqual(rc, 1)
        self.assertIn("Space Facts: not looked at: the trend looker has used today's YouTube budget (505 of 555 units",
                      err)
        self.assertEqual(self.data()["quota"]["units"], 5 * fleet.TRENDS_UNITS)
        self.cfg.trends_budget = 0
        self.assertEqual(self.trends("watch", "History", off=True)[0], 0)
        self.assertEqual(self.trends("look", wake=True), (0, fleet.WAKE_NOT + "\n", ""))

    def test_no_key_a_refused_key_and_a_broken_file(self):
        self.assertEqual(self.trends("look", wake=True), (0, fleet.WAKE_NOT + "\n", ""))
        with self.assertRaisesRegex(fleet.FleetError, "no YouTube API key yet"):
            self.trends("look")
        self.assertIn("No YouTube API key yet", self.trends()[1])
        self.rising()
        self.fake.yt_fail = (403, {"error": {"message": "The request cannot be completed because you have exceeded "
                                                        "your quota."}})
        rc, out, err = self.trends("look")
        self.assertEqual(rc, 1)
        self.assertIn("fleet: trend looker: History: GET ", err)
        self.assertIn("/youtube_data/search: HTTP 403: The request cannot be completed", err)
        self.assertNotIn("Space Facts", err)  # the other channels would fail the same way: not tried
        self.assertNotIn("good-key", out + err)
        self.assertEqual(self.data()["quota"]["units"], fleet.TRENDS_UNITS)  # Space Facts' share comes back
        self.assertIn("The last look had problems:", out)
        self.assertEqual(self.trends("look", wake=True)[1], fleet.WAKE_NOT + "\n")
        self.assertIn("HTTP 403", fleet.trends_summary(self.cfg, 0)["problems"][0])
        fleet.trends_file(self.cfg).write_text("{oops", encoding="utf-8")
        rc, out, err = self.trends("look", wake=True)
        self.assertEqual((rc, out), (0, fleet.WAKE_NOT + "\n"))
        self.assertIn("trends.json", err)
        self.assertIn("trends.json", fleet.studio_trends(self.cfg)["trends"]["error"])
        self.assertIn("trends.json", fleet.trends_summary(self.cfg, 0)["error"])

    def test_pitch_go_and_drop(self):
        self.rising()
        self.trends("look", wake=True)
        brief = "What a black hole does to a star that comes too close, in simple words."
        rc, out, _ = self.trends("pitch", "space facts", "  Why black holes  make spaghetti ", brief=brief, source="yt:a")
        self.assertEqual(out, 'pitch 1 for Space Facts: "Why black holes make spaghetti". Answer "go 1" to make it next '
                              'on vps1, or "drop 1".\n')
        for args, kw, msg in [(("Space Facts", "Again"), {"brief": brief}, "pitch 1 for Space Facts still waits"),
                              (("History", "x" * 101), {"brief": brief}, "at most 100 characters"),
                              (("History", "Paper"), {"brief": "short"}, "two or three sentences"),
                              (("History", "Paper"), {"brief": brief, "source": "yt:zzz"}, "not among the finds"),
                              (("Cooking", "Paper"), {"brief": brief}, "no VPS makes videos"),
                              (("History",), {"brief": brief}, "fleet trends pitch")]:
            with self.subTest(args=args), self.assertRaisesRegex(fleet.FleetError, msg):
                self.trends("pitch", *args, **kw)
        self.assertIn('1. Space Facts: "Why black holes make spaghetti" (What a black hole', self.trends()[1])
        sent = []

        def dispatch(cfg, jobs, spec, dry_run, as_json, first=False):
            sent.append((jobs, spec, dry_run, as_json, first))
            print(json.dumps([{"node": "vps1", "id": j["id"], "channel": j["channel"]} for j in jobs]))
            return 0
        with mock.patch.object(fleet, "dispatch_jobs", dispatch):
            rc, out, _ = self.trends("go", "#1")
            self.assertEqual(self.trends("go", "1")[1], f"pitch 1 is already queued on vps1 as {sent[0][0][0]['id']}\n")
        jobs, spec, dry_run, as_json, first = sent[0]
        self.assertEqual((len(sent), spec, dry_run, as_json, first), (1, "auto", False, True, True))
        job = jobs[0]
        self.assertEqual(out, f'queued pitch 1 "Why black holes make spaghetti" on vps1 as {job["id"]}, first in its queue\n')
        self.assertEqual((job["channel"], job["title"], job["trend_pitch"]), ("Space Facts", "Why black holes make spaghetti", 1))
        self.assertIn("-space-facts-", job["id"])
        topic = next(f["content"] for f in job["files"] if f["path"] == "topic.md")
        self.assertTrue(topic.startswith("# Why black holes make spaghetti\n\nChannel: Space Facts\n"), topic)
        self.assertIn(brief, topic)
        self.assertIn('Why now: a video on this subject is rising fast on YouTube: "Black hole "spaghetti"" by Sky Lab, '
                      "48,000 views in 4 hours (https://www.youtube.com/watch?v=a). Make our own video with a fresh "
                      "angle; do not copy theirs.", topic)
        x = self.data()["pitches"][0]
        self.assertEqual((x["status"], x["node"], x["job_id"]), ("go", "vps1", job["id"]))
        with self.assertRaisesRegex(fleet.FleetError, f"already queued on vps1 as {job['id']}; to stop it: fleet cancel"):
            self.trends("drop", "1")
        for args in [(), ("x",), ("1", "2")]:
            with self.subTest(args=args), self.assertRaisesRegex(fleet.FleetError, "give one pitch number"):
                self.trends("go", *args)
        with self.assertRaisesRegex(fleet.FleetError, "there is no pitch 7"):
            self.trends("drop", "7")
        self.trends("pitch", "History", "The first coins", brief="Why people made coins, and what came before them.")
        self.assertEqual(self.trends("drop", "2")[1], 'dropped pitch 2 (History: "The first coins")\n')
        self.assertEqual(self.data()["pitches"][1]["status"], "dropped")

    def zeppelin(self):
        """fleet studio as the zeppelin's page reaches it: its port, the lab's desk, and a post as the
        page sends it, with some headers changed (None: left out)."""
        with mock.patch.object(fleet, "find_hermes", return_value=None):
            desk = fleet.LabDesk(self.cfg, {"127.0.0.1", "::1"})
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None, desk, self.cfg)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]

        def post(body, **over):
            h = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json",
                 "X-Fleet-Lab": desk.key}
            h.update(over)
            return lab_call(port, "/api/zeppelin", body, {k: v for k, v in h.items() if v is not None})
        return port, desk, post

    def test_the_zeppelin_shows_the_looker_and_only_this_computer_gets_the_key(self):
        self.rising()
        self.trends("look", wake=True)
        self.trends("watch", "History", region="gb")
        brief = "What a black hole does to a star that comes too close, in simple words."
        self.trends("pitch", "Space Facts", "Why black holes make spaghetti", brief=brief, source="yt:a")
        port, desk, _ = self.zeppelin()
        code, d = lab_call(port, "/api/zeppelin")
        self.assertEqual((code, d["key"], d["writable"], d["fleet_version"]), (200, desk.key, True, fleet.VERSION))
        self.assertEqual((d["at_hours"], d["units"], d["search_hours"], d["pitch_hours"]),
                         (list(fleet.TRENDS_AT), fleet.TRENDS_UNITS, fleet.TRENDS_HOURS, fleet.TRENDS_PITCH_HOURS))
        t = d["trends"]
        self.assertEqual((t["key"], t["quota"]), (True, {"used": 2 * fleet.TRENDS_UNITS, "budget": self.cfg.trends_budget}))
        self.assertEqual([(x["n"], x["status"], x["source"]["id"], x["source"]["by"], x["answered_at"]) for x in t["pitches"]],
                         [(1, "waiting", "yt:a", "Sky Lab", None)])
        space, history = sorted(t["channels"], key=lambda c: c["channel"], reverse=True)
        self.assertEqual((space["channel"], space["on"], space["own_words"], [f["id"] for f in space["finds"]]),
                         ("Space Facts", "vps1", False, ["yt:a", "yt:c", "yt:b"]))
        self.assertEqual((history["own_words"], history["region"], history["language"]), (False, "GB", ""))
        self.assertEqual([(x["units"], x["rising"], x["errors"]) for x in t["looks"]], [(2 * fleet.TRENDS_UNITS, 2, [])])
        self.assertNotIn("looks", fleet.studio_trends(self.cfg)["trends"])  # the board and the lot get less
        desk.local = {"::1"}  # as if the page were on another device: it reads, but gets no key
        code, d = lab_call(port, "/api/zeppelin")
        self.assertEqual((code, "key" in d, d["writable"]), (200, False, False))
        code, d = lab_call(port, "/api/zeppelin", headers={"X-Fleet-Lab": desk.key})
        self.assertEqual((code, "key" in d, d["writable"]), (200, False, True))
        self.assertEqual(lab_call(port, "/api/zeppelin", headers={"Host": "evil.example"})[0], 403)

    def test_the_zeppelin_answers_pitches_only_from_its_page_with_the_key(self):
        self.rising()
        self.trends("look", wake=True)
        brief = "What a black hole does to a star that comes too close, in simple words."
        self.trends("pitch", "Space Facts", "Why black holes make spaghetti", brief=brief, source="yt:a")
        self.trends("pitch", "History", "The first coins", brief="Why people made coins, and what came before them.")
        port, desk, post = self.zeppelin()
        for over, code in (({"Origin": None}, 403), ({"Origin": "http://evil.example"}, 403), ({"Content-Type": "text/plain"}, 415),
                           ({"X-Fleet-Lab": None}, 403), ({"X-Fleet-Lab": "not-the-key"}, 403),
                           ({"Host": "evil.example", "Origin": "http://evil.example"}, 403)):
            self.assertEqual(post({"op": "drop", "n": 2}, **over)[0], code, over)
        self.assertEqual(self.data()["pitches"][1]["status"], "waiting")  # none of those dropped it
        for body, msg in (({"op": "wait", "n": 2}, "which answer? go, shift or drop"), ({"n": 2}, "which answer? go, shift or drop"),
                          ({"op": "drop", "n": "2"}, "which pitch?"), ({"op": "drop", "n": True}, "which pitch?"),
                          ({"op": "drop", "n": 0}, "which pitch?"), ({"op": "drop"}, "which pitch?")):
            self.assertEqual(post(body), (409, {"error": msg}), body)
        code, doc = post({"op": "drop", "n": 9})
        self.assertEqual(code, 409)
        self.assertIn("there is no pitch 9", doc["error"])
        self.assertEqual(post({"op": "drop", "n": 2}), (200, {"ok": True, "said": 'dropped pitch 2 (History: "The first coins")'}))
        self.assertEqual(self.data()["pitches"][1]["status"], "dropped")
        sent = []
        with mock.patch.object(fleet, "dispatch_jobs", self.dispatch(sent)):
            code, doc = post({"op": "go", "n": 1})
            self.assertEqual(code, 200)
            job = sent[0][1][0]
            self.assertEqual(doc["said"], f'queued pitch 1 "Why black holes make spaghetti" on vps1 as {job["id"]}, '
                                          "first in its queue")
            self.assertEqual(post({"op": "shift", "n": 1}),  # it came with no new topics: only its own video changes
                             (200, {"ok": True, "said": "pitch 1 came with no new topics for other videos, so only its own "
                                                       "video changes the day"}))
        self.assertEqual((len(sent), sent[0][0], sent[0][2]), (1, "auto", True))  # once, and first in its queue
        code, doc = post({"op": "drop", "n": 1})
        self.assertEqual(code, 409)
        self.assertIn("already queued on vps1", doc["error"])
        code, d = lab_call(port, "/api/zeppelin")
        self.assertEqual([(x["n"], x["status"]) for x in d["trends"]["pitches"]], [(2, "dropped"), (1, "go")])  # the latest first
        self.assertTrue(all(x["answered_at"] for x in d["trends"]["pitches"]))

    def test_what_a_command_said_comes_before_its_error(self):
        def says_then_fails(cfg, a):
            print("turned today's 2 other video(s) to Space Facts, each one on its VPS and at its time:")
            print("  #4 15:00 on vps2")
            raise fleet.FleetError("pitch 1 was not queued: no VPS can take a claude job")

        def only_fails(cfg, a):
            raise fleet.FleetError("there is no pitch 4")
        terminal = sys.stdout
        with self.assertRaises(fleet.FleetError) as e:
            fleet.said_by(says_then_fails, self.cfg, None)
        self.assertEqual(str(e.exception), "turned today's 2 other video(s) to Space Facts, each one on its VPS and at its "
                                           "time:\n#4 15:00 on vps2\npitch 1 was not queued: no VPS can take a claude job")
        with self.assertRaisesRegex(fleet.FleetError, "^there is no pitch 4$"):
            fleet.said_by(only_fails, self.cfg, None)
        self.assertIs(sys.stdout, terminal)  # the terminal is back

    def test_a_go_that_fails_can_be_said_again(self):
        self.key()
        self.trends("pitch", "History", "The first coins", brief="Why people made coins, and what came before them.")

        def refused(cfg, jobs, spec, dry_run, as_json, first=False):
            print(f"fleet: {jobs[0]['id']}: channel 'History' is made on vps2, and no VPS can take a claude job",
                  file=sys.stderr)
            print("[]")
            return 1

        def sent_before(cfg, jobs, spec, dry_run, as_json, first=False):
            print(f"fleet: vps2: could not queue {jobs[0]['id']}: job id {jobs[0]['id']} already exists on vps2",
                  file=sys.stderr)
            print("[]")
            return 1
        with mock.patch.object(fleet, "dispatch_jobs", refused), \
                self.assertRaisesRegex(fleet.FleetError, "pitch 1 was not queued: .*no VPS can take a claude job. "
                                                         "Try again later with: fleet trends go 1"):
            self.trends("go", "1")
        x = self.data()["pitches"][0]
        self.assertEqual(x["status"], "waiting")
        self.assertIn("no VPS can take", x["error"])
        jid = x["job_id"]  # kept, so the same video is never queued twice
        with mock.patch.object(fleet, "dispatch_jobs", sent_before):
            self.assertEqual(self.trends("go", "1")[1], f'queued pitch 1 "The first coins" on vps2 as {jid}, first in its queue\n')
        x = self.data()["pitches"][0]
        self.assertEqual((x["status"], x["node"], x["job_id"], "error" in x), ("go", "vps2", jid, False))

    def plan(self, *items):
        """Week plan items (channel, days from today, time, title, status[, more fields]), numbered from 1."""
        today = fleet.datetime.now().date()
        rows = [dict({"id": k, "channel": ch, "day": (today + fleet.timedelta(days=day)).isoformat(), "time": t,
                      "title": title, "brief": f"All about {title}.", "status": status}, **(more[0] if more else {}))
                for k, (ch, day, t, title, status, *more) in enumerate(items, 1)]
        fleet.save_plan(self.cfg, {"version": 1, "next_id": len(rows) + 1, "items": rows})

    def dispatch(self, sent):
        """A dispatch_jobs that queues every job: on the first VPS named, or on its channel's own."""
        def fake(cfg, jobs, spec, dry_run, as_json, first=False):
            sent.append((spec, jobs, first))
            pool = [n for n in cfg.nodes.values() if n.enabled]
            print(json.dumps([{"node": spec.split(",")[0] if spec != "auto" else
                               fleet.channel_home(pool, j["channel"])[0][0].name,
                               "id": j["id"], "channel": j["channel"]} for j in jobs]))
            return 0
        return fake

    def test_shift_turns_the_rest_of_today_to_the_trend(self):
        self.rising()
        self.plan(("History", 0, "00:00", "The first maps", "draft"),
                  ("History", 0, "00:00", "Old coins", "approved"),
                  ("Space Facts", 0, "00:00", "Saturn's rings", "approved"),
                  ("History", 1, "09:00", "Roman roads", "approved"),
                  ("History", 0, "00:00", "Clay tablets", "queued", {"job_id": "j5", "node": "vps2"}),
                  ("History", 0, "00:00", "Papyrus", "rejected"))
        out = self.trends("look", wake=True)[1]
        self.assertIn("Today's videos that no VPS has yet. A pitch can give them new topics on its subject", out)
        self.assertIn('  #1 00:00 History on vps2: "The first maps" [draft]\n  #2 00:00 History on vps2: "Old coins" '
                      '[approved]\n  #3 00:00 Space Facts on vps1: "Saturn\'s rings" [approved]\nAdd --swap', out)
        brief = "What a black hole does to a star that comes too close, in simple words."
        swaps = [["1", "Maps of the night sky", "How sailors found their way by the stars, and what a black hole "
                                                 "would do to them."],
                 ["#2", "Coins from space metal", "Meteorites, the iron they bring, and the first coins made from it."],
                 ["3", "Could Saturn fall into a black hole?", "What would happen to Saturn's rings near a black hole."]]
        for swap, msg in [([["4", "T", brief]], r"--swap 4: not one of today's videos that no VPS has yet \(those "
                                                r"are: #1, #2, #3; fleet plan show\)"),
                          ([["5", "T", brief]], "not one of today's"), ([["99", "T", brief]], "not one of today's"),
                          ([["x", "T", brief]], "not one of today's"),
                          ([swaps[0], ["1", "Other", brief]], "--swap 1 is there twice"),
                          ([["1", "why black holes make SPAGHETTI", brief]], "already the pitch's or another swap's"),
                          ([swaps[0], ["2", "Maps of the night sky", brief]], "already the pitch's or another swap's"),
                          ([["1", "T", "short"]], "--swap 1: a brief of two or three sentences"),
                          ([["1", "x" * 101, brief]], "--swap 1: a title of at most 100"),
                          ([swaps[0]] * 9, "at most 8 --swap")]:
            with self.subTest(swap=swap), self.assertRaisesRegex(fleet.FleetError, msg):
                self.trends("pitch", "Space Facts", "Why black holes make spaghetti", brief=brief, source="yt:a",
                            swap=swap)
        self.assertEqual(self.data()["pitches"], [])  # a refused pitch keeps nothing
        d = self.data()
        d["seen"] = {}  # the same finds, news again
        fleet.save_trends(self.cfg, d)
        with mock.patch.object(fleet, "TRENDS_SWAP_MAX", 2):  # the wake lists only as many as a pitch takes, soonest first
            self.assertEqual(re.findall(r"(?m)^  (#\d) ", self.trends("look", wake=True)[1]), ["#1", "#2"])
        rc, out, _ = self.trends("pitch", "Space Facts", "Why black holes make spaghetti", brief=brief, source="yt:a",
                                 swap=swaps)
        self.assertEqual(out, 'pitch 1 for Space Facts: "Why black holes make spaghetti". Answer "go 1" to make it next '
                              'on vps1, "shift 1" to also turn today\'s 3 other video(s) to its subject, or "drop 1":\n'
                              '  #1 00:00 History on vps2: "The first maps" becomes "Maps of the night sky"\n'
                              '  #2 00:00 History on vps2: "Old coins" becomes "Coins from space metal"\n'
                              '  #3 00:00 Space Facts on vps1: "Saturn\'s rings" becomes "Could Saturn fall into a '
                              'black hole?"\n')
        self.assertIn('Answer "go 1" for this video, "shift 1" to also turn today\'s 3 other video(s) to its subject, '
                      'or "drop 1":\n     #1 00:00 History on vps2: "The first maps" becomes', self.trends()[1])
        x = fleet.studio_trends(self.cfg)["trends"]["pitches"][0]
        self.assertTrue(x["can_shift"])
        self.assertEqual([(w["id"], w["was"]["on"], w["was"]["channel"]) for w in x["swaps"]],
                         [(1, "vps2", "History"), (2, "vps2", "History"), (3, "vps1", "Space Facts")])
        with mock.patch.object(fleet, "parallel", return_value={"vps1": healthy(), "vps2": healthy()}), \
                mock.patch.object(fleet, "fetch_jobs", return_value=([], [])):
            needs = fleet.report_data(self.cfg, 24)["needs"]
        self.assertIn('Trend looker: pitch 1 for Space Facts waits for your answer: "Why black holes make spaghetti". '
                      'Say "go 1", "shift 1" (it also turns today\'s 3 other video(s) to it) or "drop 1"', needs)
        plan = fleet.load_plan(self.cfg)
        plan["items"][1]["title"] = "Old coins, again"  # the owner changed #2 since the pitch
        fleet.save_plan(self.cfg, plan)
        sent = []
        with mock.patch.object(fleet, "dispatch_jobs", self.dispatch(sent)):
            rc, out, _ = self.trends("shift", "1")
        self.assertEqual(rc, 0)
        jid = sent[0][1][0]["id"]
        self.assertEqual([(spec, first) for spec, _, first in sent], [("auto", True)])  # the pitch's own video, as go
        lines = out.splitlines()
        self.assertEqual(lines[0], f'queued pitch 1 "Why black holes make spaghetti" on vps1 as {jid}, first in its queue')
        self.assertEqual(lines[1], "turned today's 2 other video(s) to Space Facts, each one on its VPS and at its time:")
        self.assertRegex(lines[2], r'^  #1 \w{3} \d\d \w{3} 00:00 Space Facts: "Maps of the night sky" on vps2 '
                                   r'\(was History: "The first maps"\)$')
        self.assertRegex(lines[3], r'^  #3 .* Space Facts: "Could Saturn fall into a black hole\?" on vps1 '
                                   r'\(was Space Facts: "Saturn\'s rings"\)$')
        self.assertEqual(lines[4], "The hourly week plan run queues each one when its time comes.")
        self.assertRegex(lines[5], r'^#2 changed since the pitch \(now #2 .* History: "Old coins, again"\), so it '
                                   r'stays as it is$')
        self.assertEqual(len(lines), 6, out)
        items = {i["id"]: i for i in fleet.load_plan(self.cfg)["items"]}
        one = items[1]
        self.assertEqual((one["channel"], one["title"], one["status"], one["on"], one["shifted_from"], one["trend_pitch"]),
                         ("Space Facts", "Maps of the night sky", "approved", "vps2", "History", 1))
        self.assertIn("approved_at", one)
        self.assertIn("Why now: a video on this subject is rising fast on YouTube", one["why"])
        self.assertEqual((items[2]["channel"], items[2]["title"], "on" in items[2]), ("History", "Old coins, again", False))
        self.assertEqual((items[4]["title"], items[5]["status"], items[6]["status"]), ("Roman roads", "queued", "rejected"))
        x = self.data()["pitches"][0]
        self.assertEqual((x["status"], x["shifted"]), ("go", [1, 3]))
        self.assertTrue(self.trends("shift", "1")[1].startswith("today's other videos already turned to pitch 1 at "))
        self.assertIn(f"queued on vps1 as {jid}, and today's 2 other video(s) turned to it", self.trends()[1])
        shown = quietly(fleet.plan_show, self.cfg, argparse.Namespace(week=None, status=None, channel=None, json=False))[1]
        self.assertIn('"Maps of the night sky" [approved] (shifted from History by pitch 1, made on vps2)', shown)
        # the History slot at 00:00 today stays #1's, though #1 is a Space Facts video now
        added = quietly(fleet.plan_add_items, self.cfg, [{"channel": "History", "day": one["day"], "time": "00:00",
                                                           "title": "Ink", "brief": ""}])[1]
        self.assertIn('already planned as #1 "Maps of the night sky"', added)
        sent.clear()
        with mock.patch.object(fleet, "dispatch_jobs", self.dispatch(sent)):
            rc, out, _ = quietly(fleet.plan_run, self.cfg, argparse.Namespace(dry_run=False, quiet=False))
        self.assertEqual([(spec, [j["plan_id"] for j in jobs]) for spec, jobs, _ in sent],
                         [("vps2", [1]), ("auto", [2]), ("vps1", [3])])  # each on the VPS it had
        job = sent[0][1][0]
        self.assertEqual((job["channel"], job["title"]), ("Space Facts", "Maps of the night sky"))
        topic = next(f["content"] for f in job["files"] if f["path"] == "topic.md")
        self.assertIn("Why now: a video on this subject is rising fast on YouTube", topic)
        self.assertIn("queued #1 ", out)
        items = {i["id"]: i for i in fleet.load_plan(self.cfg)["items"]}
        self.assertEqual([(items[k]["status"], items[k]["node"]) for k in (1, 2, 3)],
                         [("queued", "vps2"), ("queued", "vps2"), ("queued", "vps1")])

    def test_a_vps_a_shift_kept_can_leave_the_inventory(self):
        self.plan(("History", 0, "00:00", "Maps", "approved", {"on": "vps9", "shifted_from": "Space Facts"}))
        rc, out, _ = quietly(fleet.plan_run, self.cfg, argparse.Namespace(dry_run=False, quiet=False))
        self.assertIn("NOT QUEUED #1 ", out)
        self.assertIn("unknown node 'vps9'", out)
        self.assertEqual(fleet.load_plan(self.cfg)["items"][0]["tries"], 1)

    def test_a_shift_still_turns_the_day_when_its_go_fails(self):
        self.plan(("Space Facts", 0, "00:00", "Saturn's rings", "draft"))
        self.trends("pitch", "History", "The first coins", brief="Why people made coins, and what came before them.",
                    swap=[["1", "Coins in space", "What astronauts carry, and whether money works on the Moon."]])

        def refused(cfg, jobs, spec, dry_run, as_json, first=False):
            print(f"fleet: {jobs[0]['id']}: channel 'History' is made on vps2, and no VPS can take a claude job",
                  file=sys.stderr)
            print("[]")
            return 1
        with mock.patch.object(fleet, "dispatch_jobs", refused), \
                self.assertRaisesRegex(fleet.FleetError, "pitch 1 was not queued"):
            self.trends("shift", "1")
        i = fleet.load_plan(self.cfg)["items"][0]
        self.assertEqual((i["channel"], i["title"], i["status"], i["on"]), ("History", "Coins in space", "approved", "vps1"))
        x = self.data()["pitches"][0]
        self.assertEqual((x["status"], x["shifted"]), ("waiting", [1]))
        self.assertFalse(fleet.can_shift(x))
        self.assertIn('Answer "go 1" or "drop 1".', fleet.pitch_line(x))
        sent = []
        with mock.patch.object(fleet, "dispatch_jobs", self.dispatch(sent)):
            out = self.trends("shift", "1")[1]  # the go again; the day turned once
        self.assertEqual(len(sent), 1)
        self.assertIn('queued pitch 1 "The first coins" on vps2', out)
        self.assertIn("today's other videos already turned to pitch 1", out)
        # a pitch without new topics is a go; one with yesterday's leaves today as it is
        self.trends("pitch", "Space Facts", "Rockets", brief="How a rocket gets off the ground, step by step.")
        with mock.patch.object(fleet, "dispatch_jobs", self.dispatch(sent)):
            out = self.trends("shift", "2")[1]
        self.assertIn('queued pitch 2 "Rockets" on vps1', out)
        self.assertIn("pitch 2 came with no new topics for other videos, so only its own video changes the day", out)
        self.trends("pitch", "History", "Gold rush", brief="Why so many people ran to find gold, and who got rich.",
                    swap=[["1", "Gold from dying stars", "Where gold comes from, from a neutron star crash to a ring."]])
        d = self.data()
        d["pitches"][-1]["swap_day"] = (fleet.datetime.now().date() - fleet.timedelta(days=1)).isoformat()
        fleet.save_trends(self.cfg, d)
        self.assertIn('Answer "go 3" or "drop 3".', self.trends()[1])
        with mock.patch.object(fleet, "dispatch_jobs", self.dispatch(sent)):
            out = self.trends("shift", "3")[1]
        self.assertIn("pitch 3's new topics were for the videos of", out)
        self.assertEqual(fleet.load_plan(self.cfg)["items"][0]["title"], "Coins in space")
        d = self.data()
        d["pitches"].append({"n": 9, "channel": "Space Facts", "title": "X", "status": "waiting", "at": fleet.now_iso(),
                             "shifted": [1], "shifted_at": fleet.now_iso()})
        fleet.save_trends(self.cfg, d)
        self.assertEqual(self.trends("drop", "9")[1], 'dropped pitch 9 (Space Facts: "X")\nToday\'s videos it turned '
                                                      "keep their new topics (1); change them with fleet plan edit, or "
                                                      "fleet plan reject\n")
        quietly(fleet.plan_edit, self.cfg, argparse.Namespace(args=["1"], channel="Space Facts", day=None, time=None,
                                                              title=None, brief=None))
        i = fleet.load_plan(self.cfg)["items"][0]
        self.assertEqual((i["channel"], "on" in i, "shifted_from" in i), ("Space Facts", False, False))

    def test_pitches_expire_and_old_ones_go(self):
        old, now = "2020-01-01T00:00:00Z", fleet.now_iso()
        ago = (fleet.datetime.now(fleet.timezone.utc) - fleet.timedelta(hours=49)).strftime("%Y-%m-%dT%H:%M:%SZ")
        fleet.trends_file(self.cfg).write_text(json.dumps({"next": 9, "seen": {"space-facts:yt:x": 1, "space-facts:yt:y": fleet.time.time()},
                                                           "pitches": [{"n": 3, "channel": "History", "title": "A", "status": "waiting", "at": ago},
                                                                       {"n": 4, "channel": "History", "title": "B", "status": "go", "at": old,
                                                                        "answered_at": old},
                                                                       {"n": 5, "channel": "History", "title": "C", "status": "?", "at": now},
                                                                       {"n": "6", "title": "bad"}]}), encoding="utf-8")
        d = self.data()
        self.assertEqual([(x["n"], x["status"]) for x in d["pitches"]], [(3, "expired"), (4, "go"), (5, "waiting")])
        self.assertEqual(d["next"], 9)
        fleet.save_trends(self.cfg, d)
        d = self.data()
        self.assertEqual([x["n"] for x in d["pitches"]], [3, 5])  # 3 expired an hour ago; 4 was answered long ago
        self.assertEqual(fleet.parse_stamp(d["pitches"][0]["answered_at"]),
                         fleet.parse_stamp(ago) + fleet.TRENDS_PITCH_HOURS * 3600)
        self.assertEqual(list(d["seen"]), ["space-facts:yt:y"])

    def test_the_key_is_checked_then_kept_private(self):
        with mock.patch("getpass.getpass", return_value=" bad-key "), \
                self.assertRaisesRegex(fleet.FleetError, "Google did not take the key, so nothing was saved: GET .*"
                                                         "videoCategories: HTTP 400: API key not valid") as cm:
            self.trends("key")
        self.assertNotIn("bad-key", str(cm.exception))
        self.assertFalse(fleet.trends_key_file(self.cfg).exists())
        with mock.patch("getpass.getpass", return_value="two words"), \
                self.assertRaisesRegex(fleet.FleetError, "does not look like an API key"):
            self.trends("key")
        with mock.patch("getpass.getpass", return_value="good-key"):
            rc, out, _ = self.trends("key")
        self.assertEqual(rc, 0)
        self.assertNotIn("good-key", out)
        self.assertEqual(fleet.trends_key(self.cfg), "good-key")
        if POSIX:
            self.assertEqual(fleet.trends_key_file(self.cfg).stat().st_mode & 0o777, 0o600)

    def test_the_studio_and_the_report(self):
        self.rising()
        self.trends("look", wake=True)
        self.trends("pitch", "Space Facts", "Spaghetti", brief="What a black hole does to a star.", source="yt:a")
        t = fleet.studio_trends(self.cfg)["trends"]
        self.assertEqual((t["key"], t["quota"], t["errors"]), (True, {"used": 202, "budget": 2000}, []))
        self.assertEqual([(c["channel"], c["on"], len(c["finds"])) for c in t["channels"]],
                         [("History", "vps2", 1), ("Space Facts", "vps1", 3)])
        self.assertEqual(t["channels"][1]["finds"][0]["url"], "https://www.youtube.com/watch?v=a")
        self.assertEqual([(x["n"], x["status"], x["title"]) for x in t["pitches"]], [(1, "waiting", "Spaghetti")])
        json.dumps(t)
        with mock.patch.object(fleet, "parallel", return_value={"vps1": healthy(), "vps2": healthy()}), \
                mock.patch.object(fleet, "fetch_jobs", return_value=([], [])):
            d = fleet.report_data(self.cfg, 24)
        self.assertEqual(d["trends"], {"key": True, "looks": 1, "pitched": 1, "went": 0, "shifted": 0, "waiting": 1})
        out = fleet.report_text(d)
        self.assertIn("Trend looker: 1 look(s), 1 pitch(es), 0 sent to a VPS", out)
        self.assertIn('- Trend looker: pitch 1 for Space Facts waits for your answer: "Spaghetti". Say "go 1" or "drop 1"', out)
        base = {"hours": 24, "nodes": [], "problems": [], "failed": [], "needs": [], "plan": {}, "published": {}}
        self.assertIn("Trend looker: off until it has a YouTube API key",
                      fleet.report_text(dict(base, trends={"key": False})))
        self.assertIn("Trend looker: no look in that time",
                      fleet.report_text(dict(base, trends={"key": True, "looks": 0, "pitched": 0})))
        self.assertNotIn("Trend looker", fleet.report_text(dict(base, hours=6, trends={"key": True, "looks": 0})))

    @unittest.skipUnless(sys.platform.startswith("linux"), "the VPS side runs Linux, with GNU touch")
    def test_first_dates_the_job_before_the_queue(self):
        n = self.cfg.nodes["vps1"]
        for jid, first in (("20261127-080000-a-aaaaa", False), ("20261127-090000-b-bbbbb", True)):
            fleet.upload_job(self.cfg, n, fleet.validate_job({"prompt": "x", "id": jid}), first=first)
        inbox = Path(fleet.root_of(self.cfg, n)) / "jobs" / "inbox"
        self.assertEqual(int((inbox / "20261127-090000-b-bbbbb.json").stat().st_mtime), fleet.FIRST_MTIME)
        self.assertGreater((inbox / "20261127-080000-a-aaaaa.json").stat().st_mtime, fleet.FIRST_MTIME)
        self.assertEqual(sorted(p.name for p in inbox.iterdir()), ["20261127-080000-a-aaaaa.json", "20261127-090000-b-bbbbb.json"])

    def test_command_line(self):
        a = fleet.parse_cli(["trends"])
        self.assertEqual((a.cmd, a.action, a.args), ("trends", "show", []))
        a = fleet.parse_cli(["trends", "pitch", "Space Facts", "Spaghetti", "--brief", "b", "--from", "yt:a"])
        self.assertEqual((a.action, a.args, a.brief, a.source), ("pitch", ["Space Facts", "Spaghetti"], "b", "yt:a"))
        a = fleet.parse_cli(["trends", "watch", "History", "--words", "coins, maps", "--min", "500", "--off"])
        self.assertEqual((a.args, a.words, a.min, a.off), (["History"], "coins, maps", 500, True))
        self.assertTrue(fleet.parse_cli(["trends", "look", "--wake"]).wake)
        a = fleet.parse_cli(["trends", "pitch", "Space Facts", "T", "--brief", "b", "--swap", "3", "New", "Its brief",
                             "--swap", "#4", "Two", "B2"])
        self.assertEqual(a.swap, [["3", "New", "Its brief"], ["#4", "Two", "B2"]])
        self.assertEqual(fleet.parse_cli(["trends", "shift", "3"]).action, "shift")
        self.assertIsNone(fleet.parse_cli(["trends", "go", "3"]).swap)
        self.assertTrue(fleet.parse_cli(["dispatch", "--prompt", "x", "--channel", "History", "--first"]).first)
        self.assertFalse(fleet.parse_cli(["dispatch", "job.json"]).first)


# --------------------------------------------------------------------------- schedules

def load_scheduler():
    path = REPO / "vps" / "worker" / "fleet-schedule"
    loader = importlib.machinery.SourceFileLoader("fleet_schedule", str(path))
    spec = importlib.util.spec_from_loader("fleet_schedule", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


scheduler = load_scheduler()


def utc(s: str) -> float:
    """A UTC time like "2026-11-24 09:00" (a Tuesday) as an epoch."""
    return fleet.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=fleet.timezone.utc).timestamp()


class BoxOfficeTest(TempDirTest):
    """The box office: each channel's own numbers on YouTube, TikTok and Instagram, what works, and its safe."""

    UC = "UC" + "s" * 22

    def setUp(self):
        super().setUp()
        self.fake = FakePlatforms()
        self.addCleanup(self.fake.close)
        env = mock.patch.dict(os.environ, {"FLEET_PUBLISH_FAKE_API": self.fake.base,
                                           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        env.start()
        self.addCleanup(env.stop)
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.nodes["vps2"].channels = "History"
        self.cfg.path.write_text("", encoding="utf-8")
        self.cfg.results_dir.mkdir(parents=True, exist_ok=True)

    def ago(self, hours):
        return (fleet.datetime.now(fleet.timezone.utc) - fleet.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def box(self, action="show", *args, **kw):
        base = dict(action=action, args=list(args), channel=None, port=0, ig_user_id=None, quiet=False, json=False)
        base.update(kw)
        return quietly(fleet.cmd_boxoffice, self.cfg, argparse.Namespace(**base))

    def data(self):
        return fleet.load_boxoffice(self.cfg)

    def youtube(self, views=(900, 1500, 300, 50)):
        """Space Facts on YouTube: four public videos, the newest first, with a key for the API."""
        fleet.save_private(self.cfg, fleet.trends_key_file(self.cfg), {"key": "good-key"})
        self.fake.yt_channels["@spacefacts"] = self.fake.yt_channels[self.UC] = {
            "id": self.UC, "snippet": {"title": "Space Facts &amp; More"},
            "contentDetails": {"relatedPlaylists": {"uploads": "UU" + "s" * 22}}, "statistics": {"subscriberCount": "1200"}}
        ids = ["v1", "v2", "v3", "v4"]
        self.fake.yt_playlists["UU" + "s" * 22] = ids
        for vid, n, hours, title, length in zip(ids, views, (10, 60, 100, 200), ("Black holes eat light", "Mars in a minute",
                                                                               "Why the Moon is grey", "Rockets explained"),
                                                ("PT45S", "PT58S", "PT2M10S", "PT12M")):
            self.fake.yt_videos[vid] = {"id": vid, "snippet": {"title": title, "publishedAt": self.ago(hours)},
                                        "statistics": {"viewCount": str(n), "likeCount": str(n // 10), "commentCount": "3"},
                                        "contentDetails": {"duration": length}}

    def tiktok(self, scope="user.info.basic,video.list,video.upload"):
        fleet.save_private(self.cfg, fleet.account_file(self.cfg, "tiktok", "Space Facts"), {
            "platform": "tiktok", "channel": "Space Facts", "access_token": "tt-live", "expires_at": fleet.time.time() + 3600,
            "refresh_token": "tt-refresh", "scope": scope})

    def instagram(self):
        fleet.save_private(self.cfg, fleet.account_file(self.cfg, "instagram", "Space Facts"), {
            "platform": "instagram", "channel": "Space Facts", "access_token": "ig-live", "user_id": "1789",
            "username": "spacefacts", "refreshed_at": fleet.time.time()})

    def test_youtube_needs_only_the_key_and_the_handle(self):
        for raw, ref in (("@spacefacts", "@spacefacts"), ("spacefacts", "@spacefacts"),
                         ("https://www.youtube.com/@spacefacts/videos", "@spacefacts"),
                         (f"https://youtube.com/channel/{self.UC}", self.UC), (self.UC, self.UC)):
            self.assertEqual(fleet.youtube_ref(raw), ref, raw)
        with self.assertRaisesRegex(fleet.FleetError, "YouTube handle"):
            fleet.youtube_ref("not a handle!")
        with self.assertRaisesRegex(fleet.FleetError, "trend looker's API key, and there is none yet"):
            self.box("youtube", "Space Facts", "@spacefacts")
        self.youtube()
        rc, out, _ = self.box("youtube", "space facts", "https://www.youtube.com/@spacefacts")
        self.assertEqual(out, 'Space Facts is "Space Facts & More" (@spacefacts) on YouTube. The box office reads its '
                              "numbers at its next look (fleet boxoffice look reads them now)\n")
        c = self.data()["channels"]["space-facts"]
        self.assertEqual(c["youtube"], {"ref": "@spacefacts", "id": self.UC, "title": "Space Facts & More",
                                        "uploads": "UU" + "s" * 22, "set_at": c["youtube"]["set_at"]})
        self.assertEqual(c["followers"], {"youtube": 1200})
        with self.assertRaisesRegex(fleet.FleetError, "YouTube knows no channel @nobody"):
            self.box("youtube", "Space Facts", "@nobody")
        rc, out, err = self.box("look")
        self.assertEqual((rc, err), (0, ""))
        c = self.data()["channels"]["space-facts"]
        self.assertEqual([(v["id"], v["views"], v["likes"], v["comments"], v["seconds"]) for v in c["videos"]["youtube"]],
                         [("yt:v1", 900, 90, 3, 45), ("yt:v2", 1500, 150, 3, 58), ("yt:v3", 300, 30, 3, 130),
                          ("yt:v4", 50, 5, 3, 720)])
        self.assertEqual(c["videos"]["youtube"][0]["url"], "https://www.youtube.com/watch?v=v1")
        q = [c_["query"] for c_ in self.fake.calls if c_["path"] == "/youtube_data/playlistItems"][0]
        self.assertEqual((q["playlistId"], q["maxResults"], q["part"]), (["UU" + "s" * 22], ["50"], ["contentDetails"]))
        d = self.data()
        self.assertEqual(d["quota"], {"day": fleet.quota_day(), "units": 2 + fleet.BOX_YT_UNITS})  # two handles checked, one look
        self.assertEqual((d["looks"][-1]["videos"], d["looks"][-1]["gained"]), ({"youtube": 4}, {"youtube": 0}))
        self.assertIn("Space Facts (made on vps1)", out)
        self.assertIn("  YouTube @spacefacts: 4 videos, a typical one 300 views, 3 this week with 2,700 views, "
                      "1,200 subscribers", out)
        self.assertIn('  TikTok: not read yet: it needs its TikTok sign-in (fleet boxoffice login tiktok --channel '
                      '"Space Facts", or the box office\'s safe)', out)
        self.fake.yt_videos["v1"]["statistics"]["viewCount"] = "1400"  # 500 more by the next look
        self.fake.yt_videos["v0"] = {"id": "v0", "snippet": {"title": "Comets, fast", "publishedAt": self.ago(1)},
                                     "statistics": {"viewCount": "70"}, "contentDetails": {"duration": "PT30S"}}
        self.fake.yt_playlists["UU" + "s" * 22].insert(0, "v0")
        self.box("look")
        d = self.data()
        self.assertEqual(d["looks"][-1]["gained"], {"youtube": 570})  # what v1 gained, and all of the new v0's
        self.assertEqual(sum(x.get("youtube", 0) for x in d["channels"]["space-facts"]["days"].values()), 570)
        self.assertEqual(self.box("youtube", "Space Facts", "")[1],
                         "the box office no longer reads the YouTube numbers of Space Facts (@spacefacts)\n")
        self.assertNotIn("youtube", self.data()["channels"]["space-facts"]["videos"])

    def test_tiktok_reads_with_a_sign_in_that_may_list_the_videos(self):
        self.tiktok(scope="user.info.basic,video.upload")  # signed in to publish only
        d = self.data()
        self.assertEqual(fleet.box_setup(self.cfg, d, "Space Facts")["tiktok"]["needs"],
                         "a TikTok sign-in that may read its videos (video.list)")
        self.box("look")
        self.assertNotIn("/tiktok_api/video/list/", self.fake.paths())
        self.tiktok()
        self.fake.tt_pages = [[{"id": 7101, "title": "", "video_description": "Mars in a minute. Why it is red #space",
                                "create_time": int(fleet.time.time()) - 3600, "share_url": "https://www.tiktok.com/@s/video/7101",
                                "view_count": 5400, "like_count": 300, "comment_count": 12, "share_count": 40, "duration": 59}],
                              [{"id": 7100, "title": "Black holes", "video_description": "", "create_time": 1764000000,
                                "share_url": "javascript:alert(1)", "view_count": 800, "duration": 45}]]
        with (self.cfg.results_dir / "publish.jsonl").open("w", encoding="utf-8") as f:
            f.write(json.dumps({"platform": "tiktok", "node": "vps1", "id": "job-mars", "channel": "Space Facts",
                                "caption": "Mars in a minute\n\nWhy it is red", "title": "Mars in a minute"}) + "\n")
        rc, out, err = self.box("look")
        self.assertEqual((rc, err), (0, ""))
        calls = [c for c in self.fake.calls if c["path"] == "/tiktok_api/video/list/"]
        self.assertEqual([json.loads(c["data"]) for c in calls], [{"max_count": 20}, {"max_count": 20, "cursor": 1}])
        self.assertEqual(calls[0]["headers"]["Authorization"], "Bearer tt-live")
        self.assertEqual(calls[0]["query"]["fields"], [fleet.TIKTOK_VIDEO_FIELDS])
        vids = self.data()["channels"]["space-facts"]["videos"]["tiktok"]
        self.assertEqual([(v["id"], v["title"], v["views"], v.get("shares"), v.get("url", ""), v.get("job")) for v in vids],
                         [("tt:7101", "Mars in a minute. Why it is red #space", 5400, 40, "https://www.tiktok.com/@s/video/7101",
                           {"node": "vps1", "id": "job-mars"}), ("tt:7100", "Black holes", 800, None, "", None)])
        self.fake.tt_fail = (401, {"error": {"code": "access_token_invalid", "message": "The access token is invalid"}})
        rc, out, err = self.box("look", quiet=True)
        self.assertEqual((rc, err), (0, ""))
        self.assertEqual(out, f"Box office: the TikTok numbers of Space Facts stopped coming: POST {self.fake.base}/tiktok_api/"
                              "video/list/: HTTP 401: The access token is invalid. Fix it in the box office's safe (fleet "
                              'studio), or: fleet boxoffice login tiktok --channel "Space Facts"\n')
        self.assertEqual(self.box("look", quiet=True)[1], "")  # said once
        self.assertEqual(len(self.data()["channels"]["space-facts"]["videos"]["tiktok"]), 2)  # the numbers read stay
        self.fake.tt_fail = None
        self.box("look", quiet=True)
        self.assertEqual(self.data()["channels"]["space-facts"]["notes"], {})

    def test_instagram_views_come_from_the_insights(self):
        self.instagram()
        self.fake.ig_media = [
            {"id": "m3", "caption": "Saturn's rings are young! #space #facts", "media_type": "VIDEO", "media_product_type": "REELS",
             "permalink": "https://www.instagram.com/reel/m3/", "timestamp": self.ago(5).replace("Z", "+0000"),
             "like_count": 40, "comments_count": 2},
            {"id": "m2", "caption": "A photo", "media_type": "IMAGE", "media_product_type": "FEED", "timestamp": self.ago(30)},
            {"id": "m1", "caption": "", "media_type": "VIDEO", "media_product_type": "FEED", "timestamp": self.ago(80),
             "like_count": 3, "comments_count": 0}]
        self.fake.ig_insights = {"m3": {"views": 2500, "reach": 2000, "saved": 30, "shares": 12}, "m1": {"views": 90}}
        rc, out, err = self.box("look")
        self.assertEqual((rc, err), (0, ""))
        c = self.data()["channels"]["space-facts"]
        self.assertEqual([(v["id"], v["title"], v.get("views"), v.get("reach"), v.get("saved"), v.get("likes"))
                          for v in c["videos"]["instagram"]],
                         [("ig:m3", "Saturn's rings are young!", 2500, 2000, 30, 40), ("ig:m1", "(no caption)", 90, None, None, 3)])
        self.assertEqual(c["followers"], {"instagram": 321})
        q = [x["query"] for x in self.fake.calls if x["path"] == "/instagram_api/m3/insights"][0]
        self.assertEqual((q["metric"], q["access_token"]), (["views,reach,saved,shares"], ["ig-live"]))
        self.fake.ig_insights = {"m3": (400, {"error": {"message": "(#10) Application does not have permission for this action",
                                                        "code": 10}})}
        self.fake.calls.clear()
        rc, out, err = self.box("look")
        self.assertEqual(rc, 0)
        self.assertEqual(len([x for x in self.fake.calls if x["path"].endswith("/insights")]), 1)  # it stops asking
        c = self.data()["channels"]["space-facts"]
        self.assertIn("instagram_business_manage_insights", c["notes"]["instagram"]["text"])
        self.assertEqual(c["videos"]["instagram"][0]["views"], 2500)  # the last views it had stay
        self.assertIn("Instagram: PROBLEM: Instagram gives the likes and comments but not the views", out)

    def test_nothing_set_up_reads_nothing(self):
        rc, out, err = self.box("look")
        self.assertEqual((rc, err, self.fake.calls), (0, "", []))
        self.assertTrue(out.startswith("Nothing to read yet: set up a channel in the box office's safe"), out)
        self.assertEqual(self.box("look", quiet=True)[1:], ("", ""))
        self.assertEqual(fleet.boxoffice_summary(self.cfg)["boxoffice"]["ready"], 0)
        self.assertEqual(fleet.boxoffice_report(self.cfg, 0)["ready"], 0)
        self.assertNotIn("Box office", fleet.report_text(dict(hours=24, nodes=[], problems=[], failed=[], needs=[],
                                                              boxoffice=fleet.boxoffice_report(self.cfg, 0))))

    def test_what_works(self):
        now = fleet.time.time()

        def v(i, views, days, title, seconds=50, job=None):
            out = {"id": f"yt:{i}", "title": title, "views": views, "seconds": seconds,
                   "published": fleet.datetime.fromtimestamp(now - days * 86400, fleet.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            if job:
                out["job"] = {"node": "vps1", "id": job}
            return out
        c = {"channel": "Space Facts", "followers": {}, "looked": {}, "videos": {"youtube": [
            v(1, 400, 1, "Black hole secrets"),  # too new to judge
            v(2, 3000, 3, "Black hole secrets nobody tells", job="pitched-1"), v(3, 200, 4, "Moon facts", seconds=300),
            v(4, 1000, 6, "Mars secrets"), v(5, 900, 8, "Comet facts", seconds=400), v(6, 1100, 10, "Saturn rings"),
            v(7, 150, 12, "Venus facts", seconds=500), v(8, 1000, 18, "Jupiter storms"), v(9, 800, 20, "Pluto, again"),
            v(10, 700, 25, "Sun spots")]}}
        a = fleet.box_analysis(c, {"pitched-1"}, now)
        self.assertEqual(a["platforms"]["youtube"]["typical"], 900)  # the middle of the nine judged
        self.assertEqual(a["best"]["id"], "yt:2")
        self.assertEqual(a["best"]["x"], 3.33)
        self.assertEqual([h["id"] for h in a["hits"]], ["yt:2"])
        self.assertEqual([m["id"] for m in a["misses"]], ["yt:7", "yt:3"])
        self.assertEqual([(r["word"], r["x"], r["videos"]) for r in a["better"]], [("secrets", 2.22, 2)])
        self.assertEqual([(r["word"], r["x"], r["videos"]) for r in a["worse"]], [("facts", 0.22, 3)])
        self.assertEqual(a["length"], {"best": "under a minute", "x": 5.0})
        self.assertEqual(a["pitched"], {"videos": 1, "x": 3.33})
        self.assertEqual(fleet.box_lines(a), [
            "A typical video: YouTube 900 views.",
            'Best this week: "Black hole secrets nobody tells" on YouTube, 3,000 views, 3.33x a typical one.',
            'Doing better: titles with "secrets" (2.22x, 2 videos).',
            'Doing worse: titles with "facts" (0.22x, 3 videos).',
            "Videos under a minute do 5x better than the others.",
            "Videos from trend pitches: 3.33x a typical one (1 video).",
            "Up 19%: the videos of the last two weeks against the two weeks before."])
        self.assertEqual((a["trend"]["recent"], a["trend"]["before"]), (6, 3))
        for rome, said in ((400, '"Carthage" on YouTube, 900 views (too few videos yet to judge).'),
                           (1400, '"Rome" on YouTube, 1,400 views (too new to judge).')):
            few = {"channel": "History", "followers": {}, "looked": {},
                   "videos": {"youtube": [v(11, rome, 1, "Rome"), v(12, 900, 3, "Carthage")]}}
            self.assertEqual(fleet.box_lines(fleet.box_analysis(few, set(), now)), ["Best this week: " + said])

    def test_pitches_see_how_the_channel_does(self):
        self.youtube()
        self.box("youtube", "Space Facts", "@spacefacts")
        self.box("look")
        lines = fleet.box_wake(self.cfg)["space-facts"]
        self.assertEqual(lines[0], "A typical video: YouTube 300 views.")
        fleet.save_private(self.cfg, fleet.trends_key_file(self.cfg), {"key": "good-key"})
        self.fake.yt_search = {"Space Facts": ["r1"]}
        self.fake.yt_videos["r1"] = {"id": "r1", "snippet": {"title": "A comet!", "channelTitle": "Sky", "publishedAt": self.ago(2)},
                                     "statistics": {"viewCount": "50000"}}
        out = quietly(fleet.cmd_trends, self.cfg, argparse.Namespace(
            action="look", args=[], brief=None, source=None, words=None, region=None, language=None, min=None, off=False,
            on=False, wake=True, json=False, swap=None))[1]
        self.assertIn("  How the channel's own videos do (the box office):\n    A typical video: YouTube 300 views.\n", out)
        self.assertIn("the box office says how its own videos do", fleet.TRENDS_PROMPT)

    def test_the_report_counts_the_views(self):
        self.youtube()
        self.box("youtube", "Space Facts", "@spacefacts")
        self.box("look")
        self.fake.yt_videos["v2"]["statistics"]["viewCount"] = "2500"
        self.box("look")
        b = fleet.boxoffice_report(self.cfg, fleet.time.time() - 3600)
        self.assertEqual((b["ready"], b["looks"], b["gained"]), (1, 2, {"youtube": 1000}))
        self.assertEqual(b["best"]["title"], "Mars in a minute")
        text = fleet.report_text({"hours": 24, "nodes": [], "problems": [], "failed": [], "needs": [],
                                  "boxoffice": {k: len(v) if k == "problems" else v for k, v in b.items()}})
        self.assertIn('Box office: 1,000 new views. Most watched this week: "Mars in a minute" (Space Facts, YouTube), '
                      "2,500 views", text)

    def studio(self, local=True):
        """fleet studio as the box office's page reaches it: its port, the lab's desk, the TikTok sign-ins, and a
        post as the page sends it, with some headers changed (None: left out)."""
        with mock.patch.object(fleet, "find_hermes", return_value=None):
            desk = fleet.LabDesk(self.cfg, {"127.0.0.1", "::1"} if local else {"::1"})
        signins = fleet.BoxSignIns(self.cfg)
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None, desk, self.cfg,
                                       None, signins)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]

        def post(body, **over):
            h = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json",
                 "X-Fleet-Lab": desk.key}
            h.update(over)
            return lab_call(port, "/api/boxoffice", body, {k: v for k, v in h.items() if v is not None})
        return port, desk, post

    def secrets_in(self, raw) -> list:
        return [s for s in ("good-key", "tt-live", "tt-refresh", "ig-live", "ig-new", "app-secret-1", "app-key-1")
                if s in json.dumps(raw)]

    def test_the_safe_takes_keys_and_sign_ins_and_never_gives_them_back(self):
        import stat
        port, desk, post = self.studio()
        code, d = lab_call(port, "/api/boxoffice")
        self.assertEqual((code, d["key"], d["writable"], d["local"], d["keys"]), (200, desk.key, True, True,
                                                                                {"youtube": False, "tiktok_app": False}))
        self.assertEqual([c["channel"] for c in d["channels"]], ["History", "Space Facts"])
        self.assertEqual(d["channels"][1]["setup"]["youtube"], {"ready": False, "account": "", "title": "",
                                                                "needs": "the YouTube API key and its handle"})
        for over, code in (({"Origin": None}, 403), ({"Origin": "http://evil.example"}, 403), ({"Content-Type": "text/plain"}, 415),
                           ({"X-Fleet-Lab": None}, 403), ({"X-Fleet-Lab": "not-the-key"}, 403)):
            self.assertEqual(post({"op": "youtube-key", "key": "good-key"}, **over)[0], code, over)
        self.assertFalse(fleet.trends_key_file(self.cfg).exists())  # none of those got in
        for body, msg in (({"op": "youtube-key", "key": "bad key"}, "that does not look like a YouTube API key; nothing was saved"),
                          ({"op": "youtube-key", "key": 7}, "that does not look like a YouTube API key"),
                          ({"op": "tiktok-app", "client_key": "app-key-1"}, "give your TikTok app's client key and its client "
                                                                            "secret; nothing was saved"),
                          ({"op": "instagram-token", "token": "ig-new"}, "which channel?"),
                          ({"op": "instagram-token", "channel": "Cooking", "token": "ig-new"}, "no VPS makes videos for channel"),
                          ({"op": "forget", "platform": "x", "channel": "History"}, "forget which?"),
                          ({"op": "open"}, "which change?")):
            code, doc = post(body)
            self.assertEqual(code, 409, body)
            self.assertIn(msg, doc["error"])
        code, doc = post({"op": "youtube-key", "key": "wrong-key"})
        self.assertEqual(code, 409)
        self.assertIn("Google did not take the key, so nothing was saved", doc["error"])
        self.assertEqual(post({"op": "youtube-key", "key": "good-key"}), (200, {"ok": True, "said": (
            "saved the YouTube API key on this computer: the box office and the trend looker use it")}))
        self.assertEqual(fleet.trends_key(self.cfg), "good-key")
        self.youtube()
        code, doc = post({"op": "youtube-channel", "channel": "space facts", "handle": "@spacefacts"})
        self.assertEqual((code, doc["said"].split(" on YouTube")[0]), (200, 'Space Facts is "Space Facts & More" (@spacefacts)'))
        self.assertEqual(post({"op": "tiktok-app", "client_key": "app-key-1", "client_secret": "app-secret-1"}),
                         (200, {"ok": True, "said": "saved your TikTok app's client key and secret on this computer"}))
        self.assertEqual(post({"op": "tiktok-app", "client_key": "", "client_secret": "app-secret-2"})[0], 200)  # keeps the key
        self.assertEqual(fleet.app_keys(self.cfg, "tiktok"), {"client_key": "app-key-1", "client_secret": "app-secret-2"})
        code, doc = post({"op": "instagram-token", "channel": "Space Facts", "token": "bad-token"})
        self.assertEqual(code, 409)
        self.assertIn("Instagram did not take the token, so nothing was saved", doc["error"])
        self.assertNotIn("bad-token", doc["error"])  # the address in the error leaves the token out
        self.assertEqual(post({"op": "instagram-token", "channel": "Space Facts", "token": "ig-new"})[1]["said"],
                         "saved the Instagram token of Space Facts (@spacefacts) on this computer: the box office reads its "
                         "numbers at its next look, and publishing to Instagram uses it too")
        acct = json.loads(fleet.account_file(self.cfg, "instagram", "Space Facts").read_text(encoding="utf-8"))
        self.assertEqual((acct["access_token"], acct["user_id"], acct["username"]), ("ig-new", "1789", "spacefacts"))
        if not fleet.IS_WINDOWS:
            for f in (fleet.trends_key_file(self.cfg), fleet.publish_dir(self.cfg) / "tiktok-app.json",
                      fleet.account_file(self.cfg, "instagram", "Space Facts")):
                self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600, f)
            self.assertEqual(stat.S_IMODE(fleet.publish_dir(self.cfg).stat().st_mode), 0o700)
        self.tiktok()
        self.fake.ig_media = [{"id": "m9", "caption": "Moon dust", "media_type": "VIDEO", "timestamp": self.ago(70)}]
        code, doc = post({"op": "look"})
        self.assertEqual((code, doc["said"]), (200, "looked at 5 videos"))
        code, d = lab_call(port, "/api/boxoffice")
        self.assertEqual(self.secrets_in(d), [])  # what goes into the safe never comes out
        self.assertEqual(d["keys"], {"youtube": True, "tiktok_app": True})
        space = d["channels"][1]
        self.assertEqual({p: s["ready"] for p, s in space["setup"].items()}, {"youtube": True, "tiktok": True, "instagram": True})
        self.assertEqual(space["setup"]["instagram"]["account"], "@spacefacts")
        self.assertEqual([v["id"] for v in space["videos"]["youtube"]], ["yt:v1", "yt:v2", "yt:v3", "yt:v4"])
        self.assertEqual(space["analysis"]["platforms"]["youtube"]["typical"], 300)
        self.assertEqual(space["lines"][0], "A typical video: YouTube 300 views.")
        self.assertEqual(len(space["days"]), 14)
        snap = fleet.boxoffice_summary(self.cfg)["boxoffice"]
        self.assertEqual((snap["ready"], snap["videos"], snap["best"]["title"]), (3, 5, "Mars in a minute"))
        self.assertEqual((snap["of"], snap["every_hours"], snap["problems"], snap["note"]), (6, 3, 0, ""))
        self.assertEqual(self.secrets_in(fleet.zeppelin_snapshot(self.cfg, True)), [])
        zep = fleet.zeppelin_snapshot(self.cfg, True)["analysis"]  # what the zeppelin's analysis reads
        self.assertEqual((zep["every_hours"], zep["channels"][1]["on"], zep["channels"][1]["ready"], zep["channels"][1]["lines"][0]),
                         (3, "vps1", ["youtube", "tiktok", "instagram"], "A typical video: YouTube 300 views."))
        self.assertEqual((zep["channels"][0]["channel"], zep["channels"][0]["on"], zep["channels"][0]["ready"]), ("History", "vps2", []))
        self.assertIn("forgot the TikTok sign-in of Space Facts on this computer",
                      post({"op": "forget", "platform": "tiktok", "channel": "Space Facts"})[1]["said"])
        self.assertFalse(fleet.account_file(self.cfg, "tiktok", "Space Facts").exists())
        desk.local = {"::1"}  # as if the page were on another device: it reads, gets no key, and starts no TikTok sign-in
        code, d = lab_call(port, "/api/boxoffice")
        self.assertEqual((code, "key" in d, d["writable"], d["local"]), (200, False, False, False))
        code, doc = post({"op": "tiktok-sign-in", "channel": "Space Facts"})
        self.assertEqual(code, 409)
        self.assertIn("start it from the box office there", doc["error"])

    def test_a_tiktok_sign_in_from_the_safe(self):
        import urllib.request
        from urllib.parse import parse_qs, urlparse
        fleet.save_private(self.cfg, fleet.publish_dir(self.cfg) / "tiktok-app.json",
                           {"client_key": "app-key-1", "client_secret": "app-secret-1"})
        self.tiktok(scope="user.info.basic,video.upload")  # signed in to publish: the new sign-in keeps that
        self.fake.tt_scope = "user.info.basic,video.list,video.upload"
        port, desk, post = self.studio()
        with mock.patch.object(fleet, "TIKTOK_PORT", free_port()):
            code, doc = post({"op": "tiktok-sign-in", "channel": "Space Facts"})
            self.assertEqual(code, 200, doc)
            q = {k: v[0] for k, v in parse_qs(urlparse(doc["url"]).query).items()}
            self.assertEqual((q["scope"], q["client_key"]), ("user.info.basic,video.list,video.upload", "app-key-1"))
            code2, doc2 = post({"op": "tiktok-sign-in", "channel": "History"})
            self.assertEqual(code2, 409)
            self.assertIn("a TikTok sign-in for Space Facts is open", doc2["error"])
            back = urlparse(q["redirect_uri"])
            with urllib.request.urlopen(f"{q['redirect_uri']}?code=c0de&state={q['state']}", timeout=10) as r:
                self.assertIn(b"Signed in", r.read())
            self.assertEqual(back.path, "/callback/")
            for _ in range(100):
                st = lab_call(port, "/api/boxoffice")[1].get("signing_in") or {}
                if st.get("ended"):
                    break
                fleet.time.sleep(0.05)
        self.assertEqual((st["channel"], st["error"]), ("Space Facts", ""))
        self.assertIn("signed in to TikTok for Space Facts", st["said"])
        acct = json.loads(fleet.account_file(self.cfg, "tiktok", "Space Facts").read_text(encoding="utf-8"))
        self.assertEqual((acct["access_token"], acct["scope"]), ("tt-authorization_code", "user.info.basic,video.list,video.upload"))
        self.assertTrue(fleet.box_setup(self.cfg, self.data(), "Space Facts")["tiktok"]["ready"])


# --------------------------------------------------------------------------- the niche scout

class NichesTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.fake = FakePlatforms()
        self.addCleanup(self.fake.close)
        env = mock.patch.dict(os.environ, {"FLEET_PUBLISH_FAKE_API": self.fake.base,
                                           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
        env.start()
        self.addCleanup(env.stop)
        self.cfg = make_cfg(self.tmp, "vps1", "vps2")
        self.cfg.nodes["vps1"].channels = "Space Facts"
        self.cfg.nodes["vps2"].channels = "History"
        self.cfg.path.write_text("", encoding="utf-8")
        self.space, self.cooking = "space facts|universe", "Cooking"

    def key(self, k="good-key"):
        fleet.save_private(self.cfg, fleet.trends_key_file(self.cfg), {"key": k})

    def video(self, vid, views, days, chan, title=None):
        at = fleet.datetime.now(fleet.timezone.utc) - fleet.timedelta(days=days)
        self.fake.yt_videos[vid] = {"id": vid, "snippet": {
            "title": title or f"Video {vid}", "channelTitle": f"Channel {chan}", "channelId": chan,
            "publishedAt": at.strftime("%Y-%m-%dT%H:%M:%SZ")}, "statistics": {"viewCount": str(views)}}

    def channel(self, cid, subs, hidden=False):
        self.fake.yt_channels[cid] = {"id": cid, "statistics": {"subscriberCount": str(subs), "hiddenSubscriberCount": hidden}}

    def niches(self, action="show", *args, **kw):
        base = dict(action=action, args=list(args), words=None, region=None, language=None, length=None, by=None, why=None,
                    all=False, wake=False, json=False)
        base.update(kw)
        return quietly(fleet.cmd_niches, self.cfg, argparse.Namespace(**base))

    def data(self):
        return fleet.load_niches(self.cfg)

    def world(self):
        """Space facts: ten videos from small channels and big ones, black holes in three titles from
        three channels. Cooking: two big channels share four videos."""
        self.key()
        space = []
        for i in range(10):
            vid, chan = f"s{i}", f"UCs{i % 7}"
            space.append(vid)
            title = ["Black hole facts &amp; more", "The black hole next door", "Black hole sizes"][i] if i < 3 else \
                f"Mars rover day {i}" if i < 6 else f"Saturn moon {i}"
            self.video(vid, 100_000 * (10 - i), 2 + i % 3, chan, title)
        for i in range(7):
            self.channel(f"UCs{i}", 5_000 * (i + 1) if i < 5 else 2_000_000, hidden=(i == 6))
        cooking = []
        for i in range(4):
            vid = f"c{i}"
            cooking.append(vid)
            self.video(vid, 50_000, 5, f"UCc{i % 2}", f"Pasta night {i}")
        self.channel("UCc0", 3_000_000)
        self.channel("UCc1", 1_500_000)
        self.fake.yt_search = {self.space: space, self.cooking: cooking}
        self.niches("add", "Space facts", words="space facts, universe")
        self.niches("add", "Cooking")

    def test_add_change_remove_and_the_starter_list(self):
        rc, out, _ = self.niches("add", "  Deep  sea ", words="deep sea, ocean creatures", region="us", language="EN",
                                 length="any")
        self.assertEqual(out, "added Deep sea: looking for deep sea | ocean creatures, videos of any length in US in the "
                              "language en. The next look takes it (fleet niches look).\n")
        n = self.data()["niches"]["deep-sea"]
        self.assertEqual((n["by"], n["region"], n["language"], n["length"], n["stats"]), ("owner", "US", "en", "any", None))
        d = self.data()
        d["niches"]["deep-sea"].update(looked_at=fleet.now_iso(), history=[["2026-01-01", 50, 900]], change=0.2)
        fleet.save_niches(self.cfg, d)
        self.assertIn("changed Deep sea: looking for deep sea | ocean creatures, short videos (under 4 minutes) in US",
                      self.niches("add", "deep sea", length="short")[1])  # its name stays as it was added
        n = self.data()["niches"]["deep-sea"]
        self.assertEqual((n["looked_at"], n["history"], n["change"]), ("", [], None))  # its numbers start afresh
        d = self.data()
        d["niches"]["deep-sea"].update(looked_at="2026-01-02T07:00:00Z", history=[["2026-01-02", 52, 950]])
        fleet.save_niches(self.cfg, d)
        self.niches("add", "Deep sea", words="deep sea, ocean creatures", region="US", language="en", length="short")
        n = self.data()["niches"]["deep-sea"]
        self.assertEqual((n["looked_at"], len(n["history"])), ("2026-01-02T07:00:00Z", 1))  # the same search keeps them
        with self.assertRaisesRegex(fleet.FleetError, "the owner already has Deep sea on the scout's list: Hermes leaves it"):
            self.niches("add", "deep sea", why="Hermes saw it", by="hermes")
        n = self.data()["niches"]["deep-sea"]
        self.assertEqual((n["by"], n["why"]), ("owner", ""))  # Hermes only adds: the owner's niches stay as they are
        for args, kw, msg in [(("Space",), {"region": "USA"}, "two-letter country code"),
                              (("Space",), {"language": "gibberish"}, "a language or its code"),
                              (("Space",), {"words": ",".join("abcdefg")}, "at most 6"),
                              (("x" * 61,), {}, "at most 60 characters"), (("!!",), {}, "at most 60 characters"),
                              ((), {}, "fleet niches add")]:
            with self.subTest(args=args, kw=kw), self.assertRaisesRegex(fleet.FleetError, msg):
                self.niches("add", *args, **kw)
        self.assertNotIn("space", self.data()["niches"])
        # the owner gives it to a VPS: its subject, and what the trend looker looks for
        fleet.write_file(self.cfg.path, "[vps1]\nchannels = Space Facts\n[vps2]\nchannels = History\n[vps3]\n")
        self.cfg.nodes = fleet.load_config(self.cfg.path).nodes
        said = fleet.niches_post(self.cfg, {"op": "subject", "niche": "deep SEA", "vps": "vps3"})["said"]
        self.assertTrue(said.startswith("vps3 makes videos about: Deep sea\nIts channel goes by the VPS's name, vps3"), said)
        self.assertEqual({x["name"]: x["subject"] for x in fleet.niches_snapshot(self.cfg, True)["nodes"]},
                         {"vps1": "", "vps2": "", "vps3": "Deep sea"})
        words = lambda c: fleet.trend_watch(self.cfg, fleet.load_trends(self.cfg), c)["words"]  # noqa: E731
        self.assertEqual(words("vps3"), ["deep sea", "ocean creatures"])
        quietly(fleet.cmd_trends, self.cfg, fleet.parse_cli(["trends", "watch", "Space Facts", "--words", "rockets"]))
        fleet.niches_post(self.cfg, {"op": "subject", "niche": "Deep sea", "vps": "vps1"})
        self.assertEqual(fleet.load_trends(self.cfg)["watch"]["space-facts"]["words"], ["rockets"])  # the owner's own words stay
        for body, why in (({"niche": "Knitting", "vps": "vps1"}, "does not look at 'Knitting'"), ({"niche": "Deep sea", "vps": "vps9"}, "unknown node"),
                          ({"niche": "Deep sea"}, "VPS")):
            with self.assertRaisesRegex(fleet.FleetError, why):
                fleet.niches_post(self.cfg, dict(body, op="subject"))
        self.assertEqual(self.niches("remove", "DEEP SEA")[1], "removed Deep sea from the scout's list\n")
        with self.assertRaisesRegex(fleet.FleetError, "does not look at 'Deep sea'"):
            self.niches("remove", "Deep sea")
        self.assertIn("No niche to look at yet", self.niches()[1])
        out = self.niches("starter")[1]
        self.assertTrue(out.startswith(f"added {len(fleet.NICHE_STARTER)} niche(s): Space facts, Animal facts"), out)
        self.assertEqual(self.niches("starter")[1], "the starter niches are all on the list already\n")
        self.assertEqual(self.data()["niches"]["space-facts"]["words"], ["space facts", "universe", "planets"])
        for i in range(fleet.NICHE_BY_HERMES_MAX):
            self.niches("add", f"Hermes pick {i}", by="hermes", why="It came up nearby")
        with self.assertRaisesRegex(fleet.FleetError, "Hermes has added 12 niches already"):
            self.niches("add", "One more", by="hermes")
        for i in range(fleet.NICHE_MAX - len(self.data()["niches"])):
            self.niches("add", f"Owner pick {i}")
        with self.assertRaisesRegex(fleet.FleetError, "already looks at 60 niches"):
            self.niches("add", "Too many")
        self.assertTrue(self.niches("add", "Hermes pick 3", words="x")[1].startswith("changed Hermes pick 3"))  # full: a change still goes

    def test_a_look_scores_the_niches_and_ranks_them(self):
        self.world()
        rc, out, err = self.niches("look")
        self.assertEqual((rc, err), (0, ""))
        search = {c["query"]["q"][0]: c["query"] for c in self.fake.calls if c["path"] == "/youtube_data/search"}
        self.assertEqual(set(search), {self.space, self.cooking})
        q = search[self.space]
        self.assertEqual({k: q[k][0] for k in ("part", "type", "order", "maxResults", "videoDuration", "key")},
                         {"part": "snippet", "type": "video", "order": "viewCount", "maxResults": "50",
                          "videoDuration": "short", "key": "good-key"})
        self.assertRegex(q["publishedAfter"][0], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        chans = [c["query"]["id"][0] for c in self.fake.calls if c["path"] == "/youtube_data/channels"]
        self.assertIn("UCs0,UCs1,UCs2,UCs3,UCs4,UCs5,UCs6", chans)  # one call for all of a niche's channels
        d = self.data()
        st = d["niches"]["space-facts"]["stats"]
        # views a day: 1,000,000/2, 900,000/3, 800,000/4, 700,000/2, 600,000/3, 500,000/4, 400,000/2, 300,000/3,
        # 200,000/4, 100,000/2: the middle two are 200,000 and 200,000. UCs6 hides its subscribers, UCs5 is big.
        self.assertEqual((st["videos"], st["views_day"], st["channels"], st["known"], st["small"]), (10, 200_000, 7, 9, 8))
        self.assertEqual(st["parts"], {"demand": 1.0, "room": 0.89, "spread": 0.7})
        self.assertEqual(st["score"], fleet.niche_score(200_000, 8 / 9, 0.7))
        self.assertEqual(st["score"], 91)
        cook = d["niches"]["cooking"]["stats"]
        self.assertEqual((cook["views_day"], cook["small"], cook["channels"], cook["thin"]), (10_000, 0, 2, True))
        self.assertEqual([k for k, _ in fleet.niche_rank(d)], ["space-facts", "cooking"])
        ex = d["niches"]["space-facts"]["examples"]
        self.assertEqual([(e["id"], e["small"]) for e in ex], [("s0", True), ("s3", True), ("s1", True), ("s2", True)])
        self.assertEqual(ex[0]["title"], "Black hole facts & more")
        self.assertEqual(ex[0]["url"], "https://www.youtube.com/watch?v=s0")
        self.assertEqual(d["niches"]["space-facts"]["nearby"], ["saturn moon", "black hole", "mars rover"])
        self.assertEqual(d["niches"]["space-facts"]["history"], [[fleet.datetime.now().date().isoformat(), 91, 200_000]])
        self.assertEqual(d["quota"], {"day": fleet.quota_day(), "searches": 2})
        self.assertIn("1. Space facts: 91 of 100. Its top 10 videos get 200,000 views a day each (the middle one); 8 of 9 "
                      "come from small channels (under 100k subscribers); 7 channels share them", out)
        self.assertIn('   small channel: "Black hole facts & more" by Channel UCs0 (5,000 subscribers): 1,000,000 views in 2 days. '
                      "https://www.youtube.com/watch?v=s0", out)
        self.assertIn("   nearby: saturn moon, black hole, mars rover", out)
        self.assertIn("2. Cooking: ", out)
        self.assertIn("Few videos: try broader words", out)
        self.assertIn("YouTube searches used today by the niche scout: 2 of 30", out)
        self.assertTrue(self.niches("look")[1].startswith("Nothing to look at now: each niche is looked at once in 20 hours"))
        self.assertEqual(self.data()["quota"]["searches"], 2)  # nothing due: no search
        self.fake.yt_videos["s9"]["statistics"]["viewCount"] = "2000000"
        self.niches("look", all=True)  # again today: today's numbers replace this morning's
        n = self.data()["niches"]["space-facts"]
        self.assertEqual((len(n["history"]), n["change"]), (1, None))
        got = json.loads(self.niches(json=True)[1])
        self.assertEqual([x["niche"] for x in got["niches"]], ["Space facts", "Cooking"])
        self.assertEqual((got["searches"], got["youtube_key"], got["writable"]), ({"used": 4, "most": 30}, True, False))

    def test_hermes_hears_once_what_comes_into_the_top_and_what_rises(self):
        self.world()
        rc, out, err = self.niches("look", wake=True)
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("New in the top 3: Space facts.", out)  # Cooking is too thin to count
        self.assertIn("The best niches now:\n  1. Space facts: 91 of 100", out)
        self.assertIn("nearby, not on the list: saturn moon, black hole, mars rover", out)
        self.assertIn("The fleet's channels: History (made on vps2); Space Facts (made on vps1).", out)
        self.assertIn("You may add up to 3 nearby niche(s) to the list: fleet niches add", out)
        self.assertEqual(self.data()["told"]["top"], ["space-facts"])
        self.assertEqual(self.niches("look", wake=True, all=True)[1], fleet.WAKE_NOT + "\n")  # told already
        d = self.data()  # yesterday it did half as well: it rises
        d["niches"]["space-facts"]["history"] = [["2020-01-01", 70, 100_000]]
        fleet.save_niches(self.cfg, d)
        out = self.niches("look", wake=True, all=True)[1]
        self.assertIn("Rising fast: Space facts (+100% views a day since its last look).", out)
        self.assertNotIn("New in the top", out)
        self.assertEqual(self.data()["niches"]["space-facts"]["change"], 1.0)
        d = self.data()
        d["niches"]["space-facts"]["history"] = [["2020-01-01", 70, 100_000]]
        fleet.save_niches(self.cfg, d)
        self.assertEqual(self.niches("look", wake=True, all=True)[1], fleet.WAKE_NOT + "\n")  # once a week at most
        self.assertIn("+100% views a day since its last look, RISING", self.niches()[1])

    def test_the_budget_a_refused_key_and_a_broken_file(self):
        self.assertEqual(self.niches("look", wake=True), (0, fleet.WAKE_NOT + "\n", ""))
        with self.assertRaisesRegex(fleet.FleetError, "no YouTube API key yet"):
            self.niches("look")
        self.world()
        self.cfg.niche_searches = 1
        rc, out, err = self.niches("look")
        self.assertEqual(rc, 0)
        self.assertIn("1 niche(s) wait for tomorrow: the scout has used today's 1 YouTube searches", out)
        self.assertEqual(self.data()["quota"]["searches"], 1)
        self.assertEqual(len([c for c in self.fake.calls if c["path"] == "/youtube_data/search"]), 1)
        self.cfg.niche_searches = 30
        self.fake.yt_fail = (403, {"error": {"message": "The request cannot be completed because you have exceeded "
                                                        "your quota."}})
        rc, out, err = self.niches("look", all=True)
        self.assertEqual(rc, 1)
        self.assertIn("/youtube_data/search: HTTP 403: The request cannot be completed", err)
        self.assertNotIn("good-key", out + err)
        self.assertEqual(self.data()["quota"]["searches"], 2)  # the second niche's search comes back
        self.assertIn("The last look had problems:", out)
        bad = [n for n in self.data()["niches"].values() if n["error"]]
        self.assertEqual(len(bad), 1)
        self.assertIn("HTTP 403", fleet.niches_report(self.cfg, 0)["problems"][0])
        self.assertEqual(self.niches("look", wake=True, all=True)[1], fleet.WAKE_NOT + "\n")
        fleet.niches_file(self.cfg).write_text("{oops", encoding="utf-8")
        rc, out, err = self.niches("look", wake=True)
        self.assertEqual((rc, out), (0, fleet.WAKE_NOT + "\n"))
        self.assertIn("niches.json", err)
        self.assertIn("niches.json", fleet.niches_summary(self.cfg)["niches"]["error"])
        self.assertIn("niches.json", fleet.niches_report(self.cfg, 0)["error"])
        self.assertIn("niches.json", fleet.niches_snapshot(self.cfg, True)["error"])

    def test_the_lot_the_report_and_the_cabin(self):
        self.world()
        self.niches("look")
        s = fleet.niches_summary(self.cfg)["niches"]
        self.assertEqual((s["key"], s["count"], [x["niche"] for x in s["top"]], s["searches"]),
                         (True, 2, ["Space facts", "Cooking"], {"used": 2, "most": 30}))
        self.assertIn("niches", fleet.studio_snapshot(self.cfg, 20))
        with mock.patch.object(fleet, "parallel", return_value={}), mock.patch.object(fleet, "fetch_jobs", return_value=([], [])):
            d = fleet.report_data(self.cfg, 24)
        self.assertEqual(d["niches"]["best"][0], {"niche": "Space facts", "score": 91})
        self.assertIn("Niche scout, the best niches now: Space facts (91), Cooking (", fleet.report_text(d))
        with mock.patch.object(fleet, "find_hermes", return_value=None):
            desk = fleet.LabDesk(self.cfg, {"127.0.0.1", "::1"})
        handler = fleet.studio_handler({}, {"snapshot": {}}, threading.Lock(), fleet.LOOPBACK_NAMES, None, desk, self.cfg)
        srv = fleet.studio_server("127.0.0.1", 0, handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]

        def post(body, **over):
            h = {"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json",
                 "X-Fleet-Lab": desk.key}
            h.update(over)
            return lab_call(port, "/api/niches", body, {k: v for k, v in h.items() if v is not None})
        code, d = lab_call(port, "/api/niches")
        self.assertEqual((code, d["key"], d["writable"], d["youtube_key"], d["tiktok_trends"]),
                         (200, desk.key, True, True, fleet.TIKTOK_TRENDS_URL))
        self.assertEqual([(x["rank"], x["niche"]) for x in d["niches"]], [(1, "Space facts"), (2, "Cooking")])
        self.assertEqual(d["channels"], [{"channel": "History", "subject": "", "on": "vps2"},
                                         {"channel": "Space Facts", "subject": "", "on": "vps1"}])
        desk.local = {"::1"}
        code, d = lab_call(port, "/api/niches")
        self.assertEqual((code, "key" in d, d["writable"]), (200, False, False))
        for over, code in (({"Origin": None}, 403), ({"X-Fleet-Lab": None}, 403), ({"Content-Type": "text/plain"}, 415)):
            self.assertEqual(post({"op": "remove", "niche": "Cooking"}, **over)[0], code, over)
        self.assertIn("cooking", self.data()["niches"])
        self.assertEqual(post({"op": "remove", "niche": "Cooking"}), (200, {"ok": True, "said": "removed Cooking from the scout's list"}))
        self.assertEqual(post({"op": "add", "niche": "Deep sea", "words": "deep sea, abyss", "length": "long"}),
                         (200, {"ok": True, "said": "added Deep sea: looking for deep sea | abyss, videos over 20 minutes"}))
        self.assertEqual(self.data()["niches"]["deep-sea"]["by"], "owner")
        self.fake.yt_search["deep sea|abyss"] = ["s1"]
        code, doc = post({"op": "look"})
        self.assertEqual((code, doc["said"]), (200, "looked at 1 niche"))
        self.assertEqual(post({"op": "look"}), (200, {"ok": True, "said": "nothing was due: each niche is looked at once in 20 hours"}))
        self.assertTrue(post({"op": "starter"})[1]["said"].startswith("added 23 niche(s): Animal facts"))
        for body, msg in (({"op": "fly"}, "which change? look, add, remove, starter or subject"), ({"op": "add"}, "give the niche a name"),
                          ({"op": "remove", "niche": "Nowhere"}, "does not look at 'Nowhere'")):
            code, doc = post(body)
            self.assertEqual(code, 409, body)
            self.assertIn(msg, doc["error"])


class ScheduleRulesTest(TempDirTest):
    """vps/worker/fleet-schedule, which each VPS asks before it starts a job."""

    def sched(self, node="vps1", **parts):
        return scheduler.Schedule(scheduler.check(dict({"tz": "UTC", "seed": "abcd"}, **parts), now=utc("2026-11-24 00:00")),
                                  node)

    def state(self, s, when, starts=(), last_end=""):
        return s.state(utc(when), [(utc(e), j) for e, j in starts], utc(last_end) if last_end else 0)

    def test_hours_and_a_night_window(self):
        s = self.sched(hours=[["08:00", "12:00"], ["22:00", "02:00"]])
        self.assertEqual(self.state(s, "2026-11-24 07:00")["reason"], "off duty until 08:00")
        st = self.state(s, "2026-11-24 09:00")
        self.assertEqual((st["open"], st["until"], st["note"]), (True, utc("2026-11-24 12:00"), "working until 12:00"))
        self.assertEqual(self.state(s, "2026-11-24 12:30")["reason"], "off duty until 22:00")
        self.assertTrue(self.state(s, "2026-11-25 01:30")["open"])  # the night that started on Tuesday
        self.assertEqual(self.state(s, "2026-11-25 02:00")["reason"], "off duty until 08:00")

    def test_days_and_days_off(self):
        s = self.sched(hours=[["22:00", "07:00"]], days=["mon", "tue", "wed", "thu", "fri"])
        self.assertTrue(self.state(s, "2026-11-28 06:00")["open"])  # Saturday morning ends Friday's night
        self.assertEqual(self.state(s, "2026-11-28 08:00")["reason"], "day off until Mon 22:00")
        s = self.sched(off=[["2026-11-25", "2026-11-26"], ["2026-01-01", "2026-01-02"]])
        self.assertEqual(s.s["off"], [["2026-11-25", "2026-11-26"]])  # ranges that are over leave the list
        self.assertEqual(self.state(s, "2026-11-25 10:00")["reason"], "day off until Fri 00:00")
        self.assertTrue(self.state(s, "2026-11-24 23:59")["open"])

    def test_work_then_rest(self):
        s = self.sched(hours=[["08:00", "23:00"]], cycle=[180, 60])
        self.assertEqual([(a - utc("2026-11-24 00:00")) / 3600 for a, _ in s.blocks(fleet.datetime(2026, 11, 24).date())],
                         [8, 12, 16, 20])
        self.assertEqual(self.state(s, "2026-11-24 11:30")["reason"], "resting until 12:00")
        self.assertTrue(self.state(s, "2026-11-24 22:59")["open"])

    def test_pause_after_each_video(self):
        s = self.sched(gap=45)
        self.assertEqual(self.state(s, "2026-11-24 10:00", last_end="2026-11-24 09:40")["reason"],
                         "pause after a video until 10:25")
        self.assertTrue(self.state(s, "2026-11-24 10:25", last_end="2026-11-24 09:40")["open"])

    def test_daily_cap_counts_each_job_once(self):
        s = self.sched(hours=[["08:00", "23:00"]], cap=2)
        again = [("2026-11-24 09:00", "a"), ("2026-11-24 11:00", "a")]  # a job back from a usage limit
        self.assertTrue(self.state(s, "2026-11-24 15:00", again)["open"])
        st = self.state(s, "2026-11-24 15:00", again + [("2026-11-24 12:00", "b")])
        self.assertEqual(st["reason"], "done for the day (2 videos) until tomorrow 08:00")
        self.assertTrue(self.state(s, "2026-11-24 15:00", [("2026-11-23 20:00", "x"), ("2026-11-23 21:00", "y")])["open"])

    def test_random_start_times(self):
        s = self.sched(hours=[["08:00", "23:00"]], random=[4, 60])
        day = fleet.datetime(2026, 11, 24).date()
        picks = s.picks(day)
        self.assertEqual(picks, self.sched(hours=[["08:00", "23:00"]], random=[4, 60]).picks(day))  # the same all day
        self.assertNotEqual(picks, self.sched("vps2", hours=[["08:00", "23:00"]], random=[4, 60]).picks(day))
        self.assertEqual(len(picks), 4)
        self.assertTrue(all(utc("2026-11-24 08:00") <= p < utc("2026-11-24 23:00") for p in picks))
        self.assertTrue(all(b - a >= 3600 for a, b in zip(picks, picks[1:])))
        self.assertTrue(all(p % 60 == 0 for p in picks))
        before = s.state(picks[0] - 60, [], 0)
        self.assertEqual(before["until"], picks[0])
        self.assertTrue(before["reason"].startswith(("off duty until", "next random start at")))
        self.assertTrue(s.state(picks[0], [], 0)["open"])
        late = picks[1] - 60  # the first start time is still good until the second one
        self.assertTrue(s.state(late, [], 0)["open"])
        used = [(picks[0] + 120, "a")]
        st = s.state(picks[0] + 180, used, 0)
        self.assertEqual((st["open"], st["until"]), (False, picks[1]))
        self.assertTrue(st["reason"].startswith("next random start at "))
        w = s.workday(picks[1] + 60, used, 0)
        self.assertEqual([p["state"] for p in w["picks"]], ["used", "now", "ahead", "ahead"])
        squeezed = self.sched(hours=[["08:00", "09:00"]], random=[6, 60]).picks(day)  # cannot fit 6 an hour apart
        self.assertEqual(len(squeezed), 6)
        self.assertTrue(all(utc("2026-11-24 08:00") <= p < utc("2026-11-24 09:00") for p in squeezed))

    def test_extra_time_beats_everything(self):
        s = self.sched(hours=[["08:00", "09:00"]], cap=1, open_until=int(utc("2026-11-24 20:00")))
        st = self.state(s, "2026-11-24 19:00", [("2026-11-24 08:10", "a")])
        self.assertEqual((st["open"], st["kind"], st["until"]), (True, "extra", utc("2026-11-24 20:00")))
        self.assertEqual(self.state(s, "2026-11-24 20:00")["reason"], "off duty until tomorrow 08:00")

    def test_odd_schedules_are_refused(self):
        bad = [({"hours": [["08:00", "08:00"]]}, "same time"), ({"hours": [["8:00", "9:00"]]}, "two times"),
               ({"hours": [["08:00", "12:00"], ["11:00", "13:00"]]}, "overlap"),
               ({"hours": [["22:00", "07:00"], ["06:00", "09:00"]]}, "overlap"), ({"tz": "Mars/Base"}, "unknown"),
               ({"tz": "+15:00"}, "out of range"), ({"cycle": [5, 5]}, "10 to 1440"), ({"random": [0, 5]}, "1 to 48"),
               ({"days": []}, "days"), ({"days": ["monday"]}, "days"), ({"off": [["2026-12-02", "2026-12-01"]]}, "before"),
               ({"cap": True}, "cap"), ({"gap": "45"}, "gap"), ([], "object")]
        for s, words in bad:
            with self.assertRaisesRegex(ValueError, words, msg=s):
                scheduler.check(s)

    def test_words(self):
        w = scheduler.summary
        self.assertEqual(w({"tz": "UTC"}), "works 24/7")
        self.assertEqual(w({"hours": [["08:00", "12:00"], ["14:00", "23:00"]], "days": ["mon", "tue", "wed", "thu", "fri"],
                            "gap": 45, "cap": 3}),
                         "works 08:00-12:00 and 14:00-23:00 on weekdays; a 45 min pause after each video; "
                         "at most 3 videos a day")
        self.assertEqual(w({"days": ["mon", "wed"], "cycle": [180, 90], "random": [1, 0], "off": [["2026-12-24", "2026-12-24"]]}),
                         "works around the clock on Mon and Wed; in blocks of 3h with 1h30 of rest between them; "
                         "1 random start time a day; days off: 24 Dec")
        self.assertEqual(scheduler.days_words(["tue", "wed", "thu"]), "from Tue to Thu")

    @unittest.skipUnless(scheduler.ZoneInfo, "no zoneinfo")
    def test_summer_time(self):
        try:
            s = self.sched(tz="Europe/Paris", hours=[["08:00", "09:00"]])
        except ValueError:
            self.skipTest("no time zone data here (pip install tzdata)")
        self.assertEqual(s.windows(fleet.datetime(2026, 3, 28).date()), [(utc("2026-03-28 07:00"), utc("2026-03-28 08:00"))])
        self.assertEqual(s.windows(fleet.datetime(2026, 3, 29).date()), [(utc("2026-03-29 06:00"), utc("2026-03-29 07:00"))])
        self.assertEqual(s.clock(utc("2026-03-29 06:00"), utc("2026-03-29 01:00")), "08:00")


class ScheduleFileTest(TempDirTest):
    """What the worker loop and `fleet-worker schedule` do with fleet-schedule."""

    def setUp(self):
        super().setUp()
        self.now = utc("2026-11-24 10:00")

    def save(self, **changes):
        return scheduler.save(str(self.tmp), changes, now=self.now)

    def test_changes_merge_and_24_7_removes_the_file(self):
        self.save(hours=[["08:00", "23:00"]], tz_default="+01:00")
        self.save(cap=3, tz_default="+02:00")  # a guessed offset follows the PC's clock
        s = json.loads((self.tmp / "schedule.json").read_text(encoding="utf-8"))
        self.assertEqual((s["hours"], s["cap"], s["tz"]), ([["08:00", "23:00"]], 3, "+02:00"))
        seed = s["seed"]
        self.save(tz="UTC", random=[2, 30])
        self.save(cap=None, tz_default="+05:00")  # an explicit zone stays
        s = json.loads((self.tmp / "schedule.json").read_text(encoding="utf-8"))
        self.assertEqual((s.get("cap"), s["tz"], s["seed"]), (None, "UTC", seed))
        self.assertIsNone(self.save(reset=True))
        self.assertFalse((self.tmp / "schedule.json").exists())
        self.assertIsNone(scheduler.status(str(self.tmp), now=self.now))
        with self.assertRaisesRegex(ValueError, "open_for"):
            self.save(open_for=-5)

    def test_open_for_then_close(self):
        self.save(hours=[["01:00", "02:00"]], tz="UTC")
        self.assertEqual(scheduler.gate(str(self.tmp), now=self.now), f"{int(self.now) + 300}\toff duty until tomorrow 01:00")
        self.save(open_for=90)
        st = scheduler.status(str(self.tmp), now=self.now)
        self.assertEqual((st["open"], st["note"]), (True, "extra work time until 11:30"))
        self.assertEqual(scheduler.gate(str(self.tmp), now=self.now), f"{int(self.now) + 300}\t")
        self.save(open_for=0)
        self.assertFalse(scheduler.status(str(self.tmp), now=self.now)["open"])

    def test_the_gate_reads_starts_and_ends(self):
        self.save(gap=30, cap=2, tz="UTC")
        (self.tmp / ".starts").write_text(f"{int(self.now) - 7200} a\n{int(self.now) - 3600} b\nnot a line\n",
                                          encoding="utf-8")
        (self.tmp / ".last-end").write_text(str(int(self.now) - 600), encoding="utf-8")
        until, why = scheduler.gate(str(self.tmp), now=self.now).split("\t")
        self.assertEqual(why, "done for the day (2 videos) until tomorrow 00:00")
        self.assertEqual(int(until), int(self.now) + 300)  # asked again within five minutes
        st = scheduler.status(str(self.tmp), now=self.now)
        self.assertEqual(st["workday"]["started"], 2)
        self.assertIn("now: done for the day", scheduler.text(st))

    def test_an_unreadable_schedule_starts_nothing(self):
        (self.tmp / "schedule.json").write_text("{not json", encoding="utf-8")
        until, why = scheduler.gate(str(self.tmp), now=self.now).split("\t")
        self.assertTrue(why.startswith("the schedule could not be read"))
        self.assertEqual(int(until), int(self.now) + 60)
        st = scheduler.status(str(self.tmp), now=self.now)
        self.assertEqual((st["open"], st["kind"]), (False, "error"))
        self.save(reset=True, hours=[["08:00", "20:00"]])  # setting it again mends it
        self.assertTrue(scheduler.status(str(self.tmp), now=self.now)["open"])


class ScheduleCliTest(TempDirTest):
    def test_parsers(self):
        self.assertEqual([fleet.parse_minutes(v, "x") for v in ("45m", "2h", "1h30", "1.5h", "90", "90min", "off")],
                         [45, 120, 90, 90, 90, 90, 0])
        self.assertEqual(fleet.parse_hours("8-12, 14:30-23"), [["08:00", "12:00"], ["14:30", "23:00"]])
        self.assertEqual(fleet.parse_hours("22:00-07:00"), [["22:00", "07:00"]])
        self.assertEqual(fleet.parse_hours("18:00 to 24:00"), [["18:00", "24:00"]])
        self.assertIsNone(fleet.parse_hours("00:00-24:00"))
        self.assertIsNone(fleet.parse_hours("all"))
        self.assertEqual(fleet.parse_days("mon-fri"), ["mon", "tue", "wed", "thu", "fri"])
        self.assertEqual(fleet.parse_days("fri-mon"), ["mon", "fri", "sat", "sun"])
        self.assertEqual(fleet.parse_days("Saturday, sunday"), ["sat", "sun"])
        self.assertIsNone(fleet.parse_days("every day"))
        self.assertEqual(fleet.parse_off("2026-12-24..2026-12-26,2027-01-01"),
                         [["2026-12-24", "2026-12-26"], ["2027-01-01", "2027-01-01"]])
        self.assertEqual(fleet.parse_cycle("3h/45m"), [180, 45])
        self.assertEqual([fleet.parse_count(v, "x") for v in ("4", "4/day", "4 a day", "none")], [4, 4, 4, 0])
        for fn, v in ((fleet.parse_minutes, "soon"), (fleet.parse_hours, "25-26"), (fleet.parse_hours, "24-02"),
                      (fleet.parse_days, "mon-funday"), (fleet.parse_off, "2026-02-30"), (fleet.parse_cycle, "3h"),
                      (fleet.parse_count, "lots")):
            with self.assertRaises(fleet.FleetError, msg=v):
                fn(v, "x") if fn in (fleet.parse_minutes, fleet.parse_count) else fn(v)

    def test_command_line(self):
        a = fleet.parse_cli(["schedule", "vps1,vps2"])  # no action: show
        self.assertEqual((a.action, a.args), ("show", ["vps1,vps2"]))
        a = fleet.parse_cli(["--config", "x.ini", "schedule", "set", "vps1", "24/7", "--cap", "3"])
        self.assertEqual((a.action, a.args, a.cap), ("set", ["vps1", "24/7"], "3"))
        self.assertEqual(fleet.parse_cli(["schedule"]).action, "show")
        self.assertEqual(fleet.parse_cli(["schedule", "--json"]).action, "show")

    def args(self, action="set", *words, **kw):
        base = dict(action=action, args=list(words), hours=None, days=None, off=None, cycle=None, gap=None, random=None,
                    min_gap=None, cap=None, tz=None, for_=None, json=False)
        base.update(kw)
        return argparse.Namespace(**base)

    def run_schedule(self, a, answer=None, cfg=None):
        cfg = cfg or make_cfg(self.tmp, "vps1", "vps2", channels="Space Facts")
        sent = []

        def fake_remote(c, n, command, stdin=None, **kw):
            sent.append((n.name, command, json.loads(stdin) if stdin else None))
            return ran(out=json.dumps(answer).encode())
        with mock.patch.object(fleet, "remote", side_effect=fake_remote), \
                mock.patch.object(fleet, "pc_zone", return_value="+01:00"):
            rc, out, err = quietly(fleet.cmd_schedule, cfg, a)
        return rc, out, err, sent

    def test_set_sends_the_changes(self):
        a = self.args("set", "vps1", hours="08:00-23:00", days="weekdays", gap="45m", random="4/day", cap="3")
        rc, out, _, sent = self.run_schedule(a, {"summary": "works 08:00-23:00 on weekdays", "tz": "+01:00",
                                                 "config": {"tz": "+01:00", "tz_guess": True},
                                                 "note": "working until 23:00", "open": True, "workday": {}})
        self.assertEqual(rc, 0)
        (node, command, changes), = sent
        self.assertEqual(node, "vps1")
        self.assertTrue(command.endswith("schedule set"))
        self.assertEqual(changes, {"hours": [["08:00", "23:00"]], "days": ["mon", "tue", "wed", "thu", "fri"], "gap": 45,
                                   "random": [4, 30], "cap": 3, "tz_default": "+01:00"})
        self.assertIn("vps1 (Space Facts): works 08:00-23:00 on weekdays. Times in UTC+01:00.", out)
        self.assertIn("To follow summer time, add timezone = Area/City", out)
        _, _, _, sent = self.run_schedule(self.args("set", "all", "24/7", tz="Europe/Paris"))
        self.assertEqual([s[2] for s in sent], [{"reset": True, "tz": "Europe/Paris", "tz_default": "+01:00"}] * 2)
        cfg = make_cfg(self.tmp, "vps1")
        cfg.timezone = "Europe/Paris"  # [defaults] timezone in fleet.ini
        _, _, _, sent = self.run_schedule(self.args("set", "vps1", cap="0"), cfg=cfg)
        self.assertEqual(sent[0][2], {"cap": None, "tz": "Europe/Paris", "tz_default": "+01:00"})

    def test_open_close_and_show(self):
        _, _, _, sent = self.run_schedule(self.args("open", "vps1,vps2", for_="2h"))
        self.assertEqual(sorted((s[0], s[2]["open_for"]) for s in sent), [("vps1", 120), ("vps2", 120)])
        _, _, _, sent = self.run_schedule(self.args("close", "vps2"))
        self.assertEqual(sent[0][2], {"open_for": 0})
        rc, out, _, sent = self.run_schedule(self.args("show"), None)
        self.assertEqual(rc, 0)
        self.assertEqual([s[1].endswith("schedule show --json") for s in sent], [True, True])
        self.assertIn("vps2 (Space Facts): works 24/7", out)

    def test_refusals(self):
        for a, words in ((self.args("set", "vps1"), "say what to change"), (self.args("open"), "name the VPSs"),
                         (self.args("show", "24/7"), "24/7 goes with set"),
                         (self.args("set", "vps1", min_gap="1h"), "--min-gap goes with --random"),
                         (self.args("set", "vps1", tz="Paris time"), "time zone"),
                         (self.args("open", "vps1", for_="200h"), "7 days"), (self.args("set", "vps9", cap="1"), "unknown node")):
            with self.assertRaisesRegex(fleet.FleetError, words):
                self.run_schedule(a)

    def test_a_vps_off_duty_keeps_its_jobs(self):
        off = {"open": False, "kind": "off", "reason": "off duty until 08:00", "until": fleet.time.time() + 3600}
        self.assertEqual(fleet.node_readiness(healthy(schedule=off), "claude"), "held by its schedule (off duty until 08:00)")
        self.assertIsNone(fleet.node_readiness(healthy(schedule={"open": True, "kind": "open"}), "claude"))
        cfg = make_cfg(self.tmp, "vps1", "vps2", channels="all")
        cfg.nodes["vps1"].channels = "Space Facts"
        uploaded = []
        statuses = {"vps1": healthy(schedule=off), "vps2": healthy(schedule=dict(off, until=fleet.time.time() + 60))}
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(statuses[n.name], node=n.name)), \
                mock.patch.object(fleet, "upload_job", side_effect=lambda c, n, j, first=False: uploaded.append(n.name)):
            rc, _, err = quietly(fleet.dispatch_jobs, cfg, [fleet.validate_job({"prompt": "a", "channel": "Space Facts"}),
                                                            fleet.validate_job({"prompt": "b", "channel": "History"})],
                                 "auto", False, False)
        self.assertEqual((rc, uploaded), (0, ["vps1", "vps2"]))  # its own VPS keeps it; the shared one opens first
        self.assertIn("waits in its queue until its schedule lets it start", err)
        bad = {"error": "not JSON", "open": False, "kind": "error", "reason": "the schedule could not be read: not JSON"}
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(healthy(schedule=bad), node=n.name)):
            problems = fleet.health_problems(make_cfg(self.tmp, "vps1"))
        self.assertIn("vps1: its schedule could not be read (not JSON)", problems["vps1:schedule"])
        never = dict(off, until=None, reason="day off, no work time in the next 60 days")
        st = healthy(schedule=never, queue=dict(healthy()["queue"], inbox=2))
        with mock.patch.object(fleet, "fetch_status", side_effect=lambda c, n: dict(st, node=n.name)):
            self.assertIn("no work time in the next 60 days", fleet.health_problems(make_cfg(self.tmp, "vps1"))["vps1:schedule"])
            rc, out, _ = quietly(fleet.cmd_status, make_cfg(self.tmp, "vps1"), argparse.Namespace(targets=None, json=False))
        self.assertIn("OFF DUTY", out)


# --------------------------------------------------------------------------- the Hermes gateway

class GatewayTest(TempDirTest):
    """fleet gateway: is Hermes' gateway running, does it come back by itself, and the watch."""

    STUB = REPO / "tests" / "lib" / "hermes-stub.py"

    def setUp(self):
        super().setUp()
        self.hh = self.tmp / "hermes"
        (self.hh / "logs").mkdir(parents=True)
        for p in (mock.patch.object(fleet, "hermes_home", lambda: self.hh),
                  mock.patch.object(fleet, "STATE_DIR", self.tmp / "state"),
                  mock.patch.object(fleet, "find_hermes", lambda: "hermes"),
                  mock.patch.object(fleet, "GATEWAY_WAKE_SECONDS", 0),
                  mock.patch.object(fleet, "gateway_cmd", self.stub)):
            p.start()
            self.addCleanup(p.stop)
        self.stub_env, self.calls = {}, []

    def stub(self, exe, *args, timeout=120, env=None):
        self.calls.append(args[0])
        return subprocess.run([sys.executable, str(self.STUB), "gateway", *args], capture_output=True,
                              env=dict(os.environ, HERMES_HOME=str(self.hh), **self.stub_env, **(env or {})))

    def beat(self, seconds_ago, state="running", z=False):
        at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - seconds_ago)) + ("Z" if z else "+00:00")
        (self.hh / "gateway_state.json").write_text(json.dumps({"gateway_state": state, "updated_at": at}), encoding="utf-8")

    def run_gateway(self, action="status", **kw):
        return quietly(fleet.cmd_gateway, self.tmp / "fleet.ini", argparse.Namespace(action=action, json=False, **kw))

    def test_a_sign_of_life_says_whether_it_runs(self):
        self.assertIsNone(fleet.gateway_running())          # Hermes never ran a gateway here
        self.beat(20)
        self.assertIs(fleet.gateway_running(), True)
        self.beat(20, z=True)
        self.assertIs(fleet.gateway_running(), True)
        self.beat(20, state="stopped")                      # stopped on purpose a moment ago
        self.assertIs(fleet.gateway_running(), False)
        self.beat(6 * 86400)
        self.assertIs(fleet.gateway_running(), False)
        self.assertEqual(fleet.gateway_beat()[0], "running")
        (self.hh / "gateway_state.json").write_text("{half", encoding="utf-8")
        self.assertIsNone(fleet.gateway_running())

    def test_the_stops_nobody_announced_come_from_hermes_diary(self):
        lines = [{"ts": "2026-11-07T10:18:57+00:00", "tag": "gateway.start"},
                 {"ts": "2026-11-18T21:03:04.7+00:00", "tag": "gateway.previous_unclean_exit",
                  "last_heartbeat_at": "2026-11-09T16:19:46.9+00:00"},
                 {"ts": "2026-11-25T17:49:24+00:00", "tag": "gateway.previous_unclean_exit",
                  "last_heartbeat_at": "2026-11-24T14:40:51+00:00"}]
        (self.hh / "logs" / "gateway-exit-diag.log").write_text(
            "\n".join(json.dumps(x) for x in lines) + "\nnot json\n", encoding="utf-8")
        past = fleet.gateway_past()
        self.assertEqual(len(past), 2)
        self.assertEqual(fleet.ago(past[0]["back"] - past[0]["stopped"]), "9 days")
        self.assertEqual(fleet.ago(past[1]["back"] - past[1]["stopped"]), "1 day")
        self.assertEqual((fleet.ago(59), fleet.ago(60), fleet.ago(7200)), ("59 seconds", "1 minute", "2 hours"))

    def test_status_says_what_is_wrong_and_how_to_fix_it(self):
        self.beat(6 * 86400)
        rc, out, _ = self.run_gateway()
        self.assertEqual(rc, 1)
        self.assertRegex(out, r"running now: +NO \(last sign of life 6 days ago\)")
        self.assertRegex(out, r"starts when you log in: +NO")
        self.assertIn("Fix it with: fleet gateway keep", out)
        self.assertEqual(self.calls, ["service-status"])    # status starts nothing

    def test_keep_installs_it_and_starts_it(self):
        rc, out, _ = self.run_gateway("keep")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.calls[:3], ["service-status", "install", "service-status"])
        self.assertTrue((self.hh / "gateway-service").is_dir())
        self.assertRegex(out, r"running now: +yes")
        self.assertRegex(out, r"starts when you log in: +yes \(stub\)")
        self.assertNotIn("fleet gateway keep", out)
        self.calls.clear()
        rc, out, _ = self.run_gateway("keep")               # a second time changes nothing
        self.assertEqual((rc, self.calls), (0, ["service-status", "service-status"]))

    def test_keep_says_so_when_hermes_cannot_install_it(self):
        self.stub_env = {"HERMES_STUB_NO_INSTALL": "1"}
        rc, out, _ = self.run_gateway("keep")
        self.assertEqual(rc, 1)
        self.assertIn("Hermes could not install it", out)
        self.assertRegex(out, r"running now: +yes")         # it runs all the same, started without a service
        self.assertRegex(out, r"starts when you log in: +NO")

    def test_on_windows_keep_adds_the_watch(self):
        tasks = []

        def schtasks(*args):
            if args[0] == "/Query":
                return (0 if tasks else 1), ""
            tasks.append(args)
            return 0, "SUCCESS"
        with mock.patch.object(fleet, "IS_WINDOWS", True), mock.patch.object(fleet, "schtasks", schtasks):
            rc, out, _ = self.run_gateway()
            self.assertEqual(rc, 1)
            self.assertRegex(out, r"watched every 10 minutes: +NO")
            rc, out, _ = self.run_gateway("keep")
            self.assertEqual(rc, 0, out)
            self.assertIn("scheduled task Fleet_Gateway_Watch", out)
            self.assertRegex(out, r"watched every 10 minutes: +yes")
            self.assertEqual(tasks[0][:4], ("/Create", "/TN", "Fleet_Gateway_Watch", "/XML"))
            xml = Path(tasks[0][4]).read_text(encoding="utf-16")
            rc, out, _ = self.run_gateway("off")
            self.assertEqual((rc, tasks[-1][0]), (0, "/Delete"))
            self.assertIn("The watch is off", out)
        import xml.etree.ElementTree as ET
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        root = ET.fromstring(xml.split("?>", 1)[1])
        self.assertEqual(root.find(".//t:Repetition/t:Interval", ns).text, "PT10M")
        self.assertEqual(root.find(".//t:StopIfGoingOnBatteries", ns).text, "false")
        self.assertEqual(root.find(".//t:StartWhenAvailable", ns).text, "true")
        self.assertIsNone(root.find(".//t:LogonTrigger", ns))           # that one needs an administrator
        self.assertTrue(root.find(".//t:Exec/t:Arguments", ns).text.endswith('fleet" gateway watch'))

    def test_the_watch_task_holds_any_user_name(self):
        import xml.etree.ElementTree as ET
        xml = fleet.gateway_watch_xml(r"C:\Users\R&D <Zoé>\python\pythonw.exe", r"C:\Users\R&D <Zoé>\hermes-fleet\home\bin\fleet", "PC\\Zoé")
        root = ET.fromstring(xml.split("?>", 1)[1])
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        self.assertEqual(root.find(".//t:Exec/t:Command", ns).text, r"C:\Users\R&D <Zoé>\python\pythonw.exe")
        self.assertEqual(root.find(".//t:UserId", ns).text, "PC\\Zoé")

    def test_the_watch_leaves_a_running_gateway_alone(self):
        self.beat(30)
        self.assertEqual(fleet.gateway_watch_once(), 0)
        self.assertEqual(self.calls, [])
        self.assertFalse(fleet.gateway_watch_log().exists())

    def test_the_watch_starts_a_gateway_that_is_gone_and_notes_it(self):
        self.beat(3 * 3600)
        self.assertEqual(fleet.gateway_watch_once(), 0)
        self.assertEqual(self.calls, ["ensure"])
        self.assertIs(fleet.gateway_running(), True)
        log = fleet.gateway_watch_log().read_text(encoding="utf-8")
        self.assertRegex(log, r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d the gateway was not running \(its last sign of life was 3 hours ago\): started it again\n$")
        rc, out, _ = self.run_gateway()
        self.assertIn("The watch started it again:", out)

    def test_the_watch_notes_a_gateway_it_cannot_start(self):
        self.beat(3 * 3600)
        self.stub_env = {"HERMES_STUB_NO_START": "1"}
        self.assertEqual(fleet.gateway_watch_once(), 1)
        self.assertIn("could not start it (inaccessible: stub refuses)", fleet.gateway_watch_log().read_text(encoding="utf-8"))

    def test_an_ensure_without_no_replace_falls_back_to_start(self):
        def older(exe, *args, timeout=120, env=None):
            if args[0] != "ensure":
                return self.stub(exe, *args, timeout=timeout, env=env)
            self.calls.append("ensure")     # it answers as its own docs say: invalid invocation, exit code 2
            return subprocess.CompletedProcess([], 2, b'{"endpoint":null,"reason_code":"invalid_invocation","state":"inaccessible"}\n', b"")
        self.beat(3 * 3600)
        with mock.patch.object(fleet, "gateway_cmd", older):
            self.assertEqual(fleet.gateway_start("hermes"), (True, "started"))
        self.assertEqual(self.calls, ["ensure", "start"])
        self.assertIs(fleet.gateway_running(), True)

    def test_a_service_status_without_enabled_cannot_tell(self):
        self.assertIsNone(fleet.gateway_at_login(None))
        self.assertIs(fleet.gateway_at_login({"installed": False}), False)
        self.assertIs(fleet.gateway_at_login({"installed": True, "enabled": False}), False)
        self.assertIs(fleet.gateway_at_login({"installed": True, "enabled": True}), True)
        self.assertIsNone(fleet.gateway_at_login({"installed": True}))
        self.beat(20)
        with mock.patch.object(fleet, "gateway_service", lambda exe: {"installed": True, "backend": "stub"}), \
                mock.patch.object(fleet, "gateway_watch_on", lambda: None):   # the watch is Windows' own: not asked here
            rc, out, _ = self.run_gateway()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"starts when you log in: +cannot tell")
        self.assertNotIn("fleet gateway keep", out)

    def test_the_watch_waits_for_a_pc_that_just_woke_up(self):
        self.beat(3 * 3600)
        naps = []

        def nap(s):
            naps.append(s)
            self.beat(1)        # the gateway was alive all along and writes its state again

        with mock.patch.object(fleet, "GATEWAY_WAKE_SECONDS", 90), mock.patch.object(fleet.time, "sleep", nap):
            self.assertEqual(fleet.gateway_watch_once(), 0)
        self.assertEqual((naps, self.calls), ([15], []))

    def test_the_watch_leaves_alone_a_gateway_that_hermes_is_updating(self):
        def draining(exe, *args, timeout=120, env=None):
            return subprocess.CompletedProcess([], 6, json.dumps({"state": "draining", "reason_code": "update"}).encode(), b"")
        with mock.patch.object(fleet, "gateway_cmd", draining):
            self.assertEqual(fleet.gateway_start("hermes"), (False, "Hermes is updating or stopping it: left alone"))

    def test_an_older_hermes_without_ensure_is_started_the_old_way(self):
        def old(exe, *args, timeout=120, env=None):
            self.calls.append(args[0])
            if args[0] == "ensure":
                return subprocess.CompletedProcess([], 2, b"", b"invalid choice: 'ensure'")
            self.beat(1)
            return subprocess.CompletedProcess([], 0, b"started", b"")
        with mock.patch.object(fleet, "gateway_cmd", old):
            self.assertEqual(fleet.gateway_start("hermes"), (True, "started"))
            self.assertIsNone(fleet.gateway_service("hermes"))
        self.assertEqual(self.calls, ["ensure", "start", "service-status"])

    def test_the_watchs_diary_keeps_its_newest_lines(self):
        for i in range(fleet.GATEWAY_WATCH_LOG_LINES + 20):
            fleet.gateway_watch_note(f"line {i}")
        lines = fleet.gateway_watch_log().read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), fleet.GATEWAY_WATCH_LOG_LINES)
        self.assertTrue(lines[-1].endswith(f"line {fleet.GATEWAY_WATCH_LOG_LINES + 19}"))

    def test_a_full_disk_is_named(self):
        self.beat(5)
        with mock.patch.object(fleet.shutil, "disk_usage", return_value=mock.Mock(free=200 * 1024 * 1024)):
            _, out, _ = self.run_gateway()
        self.assertIn("only 200 MB free on the disk", out)

    def test_without_hermes(self):
        with mock.patch.object(fleet, "find_hermes", lambda: None):
            rc, out, _ = self.run_gateway()
            self.assertEqual(rc, 1)
            self.assertIn("The hermes command was not found", out)
            with self.assertRaises(fleet.FleetError):
                self.run_gateway("keep")
            self.assertEqual(fleet.gateway_watch_once(), 1)

    def test_the_command_needs_no_inventory(self):
        r = subprocess.run([sys.executable, str(CLI), "--config", str(self.tmp / "none.ini"), "gateway", "--json"],
                           capture_output=True, text=True,
                           env=dict(os.environ, HERMES_HOME=str(self.hh), FLEET_STATE_DIR=str(self.tmp / "state"), PATH=""))
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["ok"], False)


# --------------------------------------------------------------------------- command line

class CommandLineTest(TempDirTest):
    def run_cli(self, *args, env=None):
        return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True,
                              env=dict(os.environ, **(env or {})))

    def test_version_and_help(self):
        self.assertEqual(self.run_cli("--version").stdout.strip(), f"fleet {fleet.VERSION}")
        r = self.run_cli("--help")
        self.assertEqual(r.returncode, 0)
        for cmd in ("dispatch", "pause", "resume", "retry", "handover", "studio", "hermes-cron", "doctor", "gateway"):
            self.assertIn(cmd, r.stdout)

    def test_missing_config_is_a_clear_error(self):
        r = self.run_cli("--config", str(self.tmp / "none.ini"), "status")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Run `fleet init`", r.stderr)

    def test_parser(self):
        p = fleet.build_parser()
        a = p.parse_args(["dispatch", "a.json", "b.json", "--to", "vps1,vps2", "--json"])
        self.assertEqual((a.job_files, a.to, a.json), (["a.json", "b.json"], "vps1,vps2", True))
        a = p.parse_args(["provider", "install", "claude", "vps3", "--version", "2.1.0"])
        self.assertEqual((a.action, a.name, a.targets, a.version), ("install", "claude", ["vps3"], "2.1.0"))
        self.assertEqual(p.parse_args(["secrets", "push", "claude"]).targets, "all")
        a = p.parse_args(["handover", "vps2", "vps4", "job-a", "job-b", "--dry-run"])
        self.assertEqual((a.from_node, a.to_node, a.job_ids, a.dry_run), ("vps2", "vps4", ["job-a", "job-b"], True))
        self.assertEqual(p.parse_args(["handover", "vps2", "vps4"]).job_ids, [])
        self.assertEqual(p.parse_args(["jobs", "--state", "moved"]).state, "moved")
        a = p.parse_args(["studio", "--tailnet", "--port", "9000", "--no-browser"])
        self.assertEqual((a.tailnet, a.port, a.every, a.no_browser, a.json), (True, 9000, 20, True, False))
        self.assertEqual(p.parse_args(["studio"]).port, fleet.STUDIO_PORT)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            p.parse_args(["jobs", "--state", "weird"])

    def test_exec_options_work_on_either_side_of_the_targets(self):
        for argv in (["exec", "vps1", "--root", "--", "id", "-u"],
                     ["exec", "--root", "vps1", "--", "id", "-u"],
                     ["--config", "x.ini", "exec", "vps1", "--root", "--", "id", "-u"]):
            a = fleet.parse_cli(argv)
            self.assertEqual((a.targets, a.root, a.command), (["vps1"], True, ["id", "-u"]), argv)
        a = fleet.parse_cli(["exec", "all", "--timeout", "5", "--", "ls", "--", "-la"])
        self.assertEqual((a.root, a.timeout, a.command), (False, 5, ["ls", "--", "-la"]))
        self.assertEqual(fleet.parse_cli(["exec", "vps2"]).command, [])
        # Only `fleet exec` splits at "--".
        self.assertEqual(fleet.parse_cli(["dispatch", "--", "job.json"]).job_files, ["job.json"])

    @unittest.skipUnless(POSIX and shutil.which("bash"), "the local transport needs bash")
    def test_exec_over_local_transport(self):
        ini = self.tmp / "fleet.ini"
        ini.write_text(f"[defaults]\ntransport = local\nremote_root = {self.tmp}/{{node}}\n[vps1]\n[vps2]\n",
                       encoding="utf-8")
        r = self.run_cli("--config", str(ini), "exec", "all", "--", "echo", "hello from $FLEET_NODE")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--- vps1 (exit 0)\nhello from vps1", r.stdout)
        self.assertIn("--- vps2 (exit 0)\nhello from vps2", r.stdout)
        r = self.run_cli("--config", str(ini), "exec", "vps2", "--", "exit 4")
        self.assertEqual(r.returncode, 4)


if __name__ == "__main__":
    unittest.main()
