"""Risky behavior of kr.py: Card IDs, moves, validation, one phase from start to publish, the report, setup."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KIT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KIT / "kanban-rememory/orchestrator/tools"))
from kanban import report  # noqa: E402

spec = importlib.util.spec_from_file_location("kr", KIT / "kanban-rememory/orchestrator/tools/kr.py")
KR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(KR)
WORKFLOW = json.loads((KIT / "kanban-rememory.json").read_text())["workflow"]


class KrTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        # Never read the real session logs, never reach the real Telegram configuration.
        environment = {name: str(self.base / name) for name in ("KR_CLAUDE_HOME", "KR_CODEX_HOME", "HOME", "LOCALAPPDATA")}
        environment.update(CODEX_THREAD_ID="A", GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                           GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
        patcher = mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.settings = {"name": "Fixture", "modules": ["a", "b", "misc"],
                         "workflow": dict(WORKFLOW, wip_limit=1), "version": "0.0.0", "directory": "project"}
        self.root = self.repository("repo")
        self.install(self.root, self.settings)
        self.git(self.base, "init", "-q", "--bare", "origin.git")
        self.git(self.root, "remote", "add", "origin", self.base / "origin.git")
        self.commit(self.root, "Initialize")
        self.git(self.root, "push", "-q", "origin", "main")

    def install(self, root, settings):
        """The config file and empty boards the installer writes, without the installer."""
        (root / "kanban-rememory.json").write_text(json.dumps(settings))
        folders = [root / settings["directory"] / "rememory"] + [
            root / settings["directory"] / "modules" / module / stage
            for module in settings["modules"] for stage in (*settings["workflow"]["stages"], "resources")]
        for folder in folders:
            folder.mkdir(parents=True)
            (folder / ".gitkeep").touch()

    def repository(self, name):
        root = self.base / name
        shutil.copytree(KIT / "kanban-rememory/orchestrator/tools", root / "kanban-rememory/orchestrator/tools",
                        ignore=shutil.ignore_patterns("__pycache__", "test-*.py"))
        (root / ".gitignore").write_text("__pycache__/\n")
        self.git(root, "init", "-q", "-b", "main")
        return root

    def git(self, cwd, *args):
        return subprocess.check_output(["git", "-c", "commit.gpgsign=false", *map(str, args)], cwd=cwd, text=True,
                                       stderr=subprocess.PIPE).strip()

    def kr(self, root, *args, expected=0, stdin=""):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), mock.patch.object(sys, "stdin", io.StringIO(stdin)):
            try:
                code = KR.main([str(arg) for arg in args], root)
            except SystemExit as exit:
                code = exit.code
        self.assertEqual(code or 0, expected, output.getvalue())
        return output.getvalue()

    def commit(self, cwd, message):
        self.git(cwd, "add", "-A")
        self.git(cwd, "commit", "-qm", message)
        return self.git(cwd, "rev-parse", "HEAD")

    def board(self, module, root=None):
        return (root or self.root) / "project/modules" / module

    def card(self, root, task_id):
        return root / self.kr(root, "path", task_id).strip()

    def parallel(self, limit=2):
        root = self.root
        self.settings["workflow"] = dict(WORKFLOW, wip_limit=limit)
        (root / "kanban-rememory.json").write_text(json.dumps(self.settings))
        for title in ("First", "Second"):
            self.kr(root, "new", title)
        self.git(root, "switch", "-qc", "codex/phase-001")
        self.kr(root, "start", "CARD-00000001", "--release")
        self.commit(root, "Open release")
        self.kr(root, "worktree", "CARD-00000001")
        return root / ".worktrees/card-001", root / ".worktrees/card-002"

    def race(self, *commands):
        script = "import kr, sys; from pathlib import Path; sys.exit(kr.main(root=Path.cwd()))"
        jobs = [subprocess.Popen([sys.executable, "-c", script, *args], cwd=root,
                                 env=dict(os.environ, PYTHONPATH=str(Path(__file__).parent.resolve())),
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for root, *args in commands]
        output = [job.communicate(timeout=30)[0] for job in jobs]
        return [job.returncode for job in jobs], output

    def test_phase_sessions(self):
        root = self.root
        card = "CARD-00000001"
        self.kr(root, "new", "Spec")
        self.kr(root, "start", card, "--main")
        record = root / ".git/kanban-rememory/phase-CARD-00000001.json"
        original = record.read_bytes()
        with mock.patch.dict(os.environ, CODEX_THREAD_ID="B"):
            shown = self.kr(root, "show")
            self.assertIn("occupied", shown)
            recipient = shown.splitlines()[0].split()[-1]
            for command in [("resume",), ("new", "Other"), ("start", "--issue", "2"),
                            ("move", card, "cancellation"), ("check",), ("publish",),
                            ("transfer", card + "-0", "--to", recipient)]:
                self.assertIn("occupied", self.kr(root, *command, expected=1))
            self.assertEqual(original, record.read_bytes())
        self.kr(root, "transfer", card + "-0", "--to", recipient)
        self.kr(root, "resume", expected=1)
        with mock.patch.dict(os.environ, CODEX_THREAD_ID="B"):
            self.kr(root, "resume")
            self.kr(root, "new", "Other")
        state = json.loads(original)
        del state["session"]
        record.write_text(json.dumps(state))
        self.kr(root, "resume", expected=1)
        self.kr(root, "transfer", card + "-0", "--recover", " ", expected=1)
        with mock.patch.dict(os.environ, CODEX_THREAD_ID="", CODEX_SESSION_ID="",
                             CLAUDE_CODE_SESSION_ID="", KR_SESSION_ID=""):
            self.kr(root, "transfer", card + "-0", "--recover", "Approved", expected=1)
        self.kr(root, "transfer", card + "-0", "--recover", "Approved")
        codes, output = self.race(*[(root, "transfer", card + "-1", "--to", key * 24) for key in "bc"])
        self.assertEqual(sorted(codes), [0, 1], output)
        history = json.loads(record.read_text())["transfers"]
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["recovery_approval"], "Approved")

    def test_post_publish_release_and_main(self):
        root = self.root
        output = self.base / "delivered"
        script = root / "delivery.py"
        script.write_text("import json, os, sys\nwith open(sys.argv[1], 'a') as f:\n"
                          "    print(json.dumps([os.getcwd(), os.environ['KR_SHA'], os.environ['KR_VERSION'], "
                          "json.loads(os.environ['KR_CARDS'])]), file=f)\n")
        self.settings["hooks"] = {"post_publish": [sys.executable, script.name, str(output)]}
        (root / "kanban-rememory.json").write_text(json.dumps(self.settings))
        self.commit(root, "Setup")
        release = self.base / "release"
        self.git(root, "worktree", "add", "-qb", "phase-1", release)
        self.kr(release, "new", "First")
        self.kr(release, "start", "CARD-00000001", "--release")
        self.commit(release, "Ready")
        publish = ["publish", "--summary", "Delivery", "--approval", "Yes"]
        self.kr(release, *publish, expected=1)
        self.assertFalse(output.exists())
        self.kr(release, "check")
        self.kr(release, *publish)
        self.assertFalse(release.exists())
        self.assertEqual(json.loads(output.read_text()), [str(root), self.git(root, "rev-parse", "v0.1.0"),
                                                        "0.1.0", ["CARD-00000001"]])
        script.write_text("raise SystemExit(2)")
        self.kr(root, "new", "Second")
        self.kr(root, "start", "CARD-00000002", "--main")
        self.commit(root, "Ready")
        self.kr(root, "check")
        self.assertIn("post_publish failed", self.kr(root, *publish, expected=1))
        self.assertIn("verify v0.1.1 delivery on post_publish", self.kr(root, "show"))
        self.assertIn("Verify post_publish", self.kr(root, "publish", expected=1))
        self.assertEqual(self.git(root, "rev-parse", "v0.1.1"), self.git(root, "rev-parse", "origin/main"))

        self.kr(root, "confirm-production", "v0.1.1", "--target", "post_publish", "--evidence", "Recovered")
        self.assertIn("Phase: none", self.kr(root, "show"))

    def test_hook_refuses_changed_script(self):
        from kanban.phase import post_publish
        script = self.root / "delivery.py"
        script.write_text("pass")
        head = self.commit(self.root, "Approved")
        script.write_text("open('unexpected', 'w').close()")
        with redirect_stderr(io.StringIO()) as output:
            post_publish(self.root, [sys.executable, script.name], head, head, "v1.0.0", [])
        self.assertIn("differs", output.getvalue())
        self.assertFalse((self.root / "unexpected").exists())

    def test_read_github_backlog(self):
        root = self.root
        (root / "kanban-rememory.json").write_text(json.dumps(dict(self.settings, backlog="github")))
        first = [dict(pull_request={})] * 99 + [dict(number=2, title="Taken", labels=[dict(name="kr-reserved-2")])]
        second = [dict(number=3, title="Available", labels=[])]
        with mock.patch("kanban.issues.repository", return_value="test/fixture"), mock.patch("kanban.issues.api") as api:
            api.side_effect = [first, second, first, second, []]
            show = self.kr(root, "show")
            self.assertIn("2 open", show)
            self.assertIn("#2 | Taken | reserved", show)
            self.assertIn("Next: #3 | Available", self.kr(root, "resume"))
            self.assertIn("readable", self.kr(root, "doctor"))
            self.assertTrue(all(call.args[2] == "GET" for call in api.call_args_list))
            self.assertIn("page=2", api.call_args_list[1].args[3])
            api.side_effect = ValueError("offline")
            show = self.kr(root, "show")
            self.assertIn("development", show)
            self.assertIn("unavailable", show)
            for command in ("doctor", "resume"):
                self.assertIn("offline", self.kr(root, command, expected=1))

    def test_doctor_and_local_suggestion(self):
        root = self.root
        self.assertIn("Git push dry run: OK", self.kr(root, "doctor"))
        self.git(root, "remote", "set-url", "--push", "origin", self.base / "missing.git")
        self.assertIn("Git push dry run failed", self.kr(root, "doctor", expected=1))
        self.kr(root, "new", "Blocked", "--body", stdin="- State: blocked")
        self.assertIn("no available", self.kr(root, "resume"))
        self.kr(root, "new", "Ready")
        self.kr(root, "new", "Later")
        self.assertIn("Next: CARD-00000002", self.kr(root, "resume"))
        self.git(root, "remote", "remove", "origin")
        self.assertIn("Cannot read origin/main", self.kr(root, "doctor", expected=1))

    def test_github_issue_lifecycle(self):
        root = self.root
        start = ["start", "--issue", "42", "--module", "a"]
        self.assertIn("backlog", self.kr(root, *start, "--main", expected=1))
        self.settings["backlog"] = "github"
        (root / "kanban-rememory.json").write_text(json.dumps(self.settings))
        issue = dict(title="Fix", body="Keep this\n## History\n[link](missing)\n````", state="open")
        labels, closed = set(), []
        fail_close = [True]
        def api(cwd, repo, method, path, **fields):
            self.assertEqual(repo, "test/fixture")
            if path == "labels":
                if fields["name"] in labels:
                    raise ValueError("HTTP 422")
                labels.add(fields["name"])
            elif method == "DELETE":
                labels.remove(path.split("/")[-1])
            elif method == "GET":
                return [data for endpoint, data in closed if endpoint.endswith("/comments")] if "/comments?" in path else issue
            elif method == "PATCH" and fail_close:
                fail_close.pop()
                raise ValueError("GitHub offline")
            elif method == "PATCH" or path.endswith("/comments"):
                closed.append((path, fields))
        with mock.patch("kanban.issues.api", api), mock.patch("kanban.issues.repository", return_value="test/fixture"):
            self.kr(root, *start, "--main")
            self.assertIn("reservation", self.kr(root, *start, expected=1))
            self.kr(root, "start", "--issue", "43", "--module", "a", expected=1)
            self.assertEqual(labels, {"kr-reserved-42"})
            self.assertFalse(list((self.board("a") / "backlog").glob("*.md")))
            issue["body"] = "Changed"
            card = self.card(root, "CARD-00000001").read_text()
            self.assertIn("Keep this", card)
            self.assertIn("github.com/test/fixture/issues/42", card)
            self.commit(root, "Ready")
            publish = ["publish", "--summary", "Ready", "--approval", "Yes"]
            self.kr(root, *publish, expected=1)
            self.assertFalse(closed)
            self.kr(root, "check")
            self.kr(root, *publish, "--target", "web", "--target", "Studio")
            self.assertFalse(closed)
            self.assertEqual(labels, {"kr-reserved-42"})
            self.assertIn("development", self.card(root, "CARD-00000001").parts)
            confirm = ["confirm-production", "v0.0.1", "--target"]
            self.kr(root, *confirm, "web", "--evidence", " ", expected=1)
            self.kr(root, *confirm, "other", "--evidence", "Live", expected=1)
            self.kr(root, "publish", "--target", "other", expected=1)
            self.kr(root, *confirm, "web", "--evidence", "Live")
            self.assertFalse(closed)
            self.assertIn("verify v0.0.1 delivery on Studio", self.kr(root, "resume"))
            self.assertIn("GitHub offline", self.kr(root, *confirm, "Studio", "--evidence", "Production verified", expected=1))
            self.assertEqual(labels, {"kr-reserved-42"})
            self.assertIn("resume publish", self.kr(root, "resume"))
            closing = self.git(root, "rev-parse", "HEAD")
            self.kr(root, "publish")
            self.assertEqual(closing, self.git(root, "rev-parse", "HEAD"))
            self.kr(root, *confirm, "Studio", "--evidence", "Live", expected=1)
            self.assertEqual(len(closed), 2)
            self.assertEqual(closed[0], ("issues/42/comments", {"body": "CARD-00000001 delivered in v0.0.1."}))
            self.assertEqual(closed[1][1]["state"], "closed")
            self.assertFalse(labels)
            self.kr(root, "new", "Direct")
            self.kr(root, "start", "CARD-00000002", "--main")

    def test_concurrent_starts(self):
        for title in ("First", "Second", "Third"):
            self.kr(self.root, "new", title)
        self.commit(self.root, "Backlog")
        a, b = self.base / "a", self.base / "b"
        for root in (a, b):
            self.git(self.root, "worktree", "add", "-qb", root.name, root)
        codes, output = self.race(*[(root, "start", "CARD-00000001", "--release") for root in (a, b)])
        self.assertEqual(sorted(codes), [0, 1], output)
        winner, other = (a, b) if codes[0] == 0 else (b, a)
        with mock.patch.dict(os.environ, CODEX_THREAD_ID="B"):
            self.kr(other, "start", "CARD-00000002", "--release")
            self.kr(other, "resume")
            self.kr(winner, "resume", expected=1)
        self.kr(self.root, "move", "CARD-00000001", "cancellation", expected=1)
        self.assertIn("run show", self.kr(self.root, "check", expected=1).lower())
        self.assertEqual(self.kr(self.root, "show").count("WIP: 1/1"), 2)
        self.kr(winner, "start", "CARD-00000003", expected=1)
        (other / "kanban-rememory.json").write_text("<<<<<<< unresolved")
        codes, output = self.race((winner, "new", "Extra"), (self.root, "new", "Spec"))
        self.assertEqual(codes, [0, 0], output)
        for number in ("00000004", "00000005"):
            self.assertIn(number, "".join(output))

    def test_five_slots_per_phase(self):
        self.settings["workflow"]["wip_limit"] = 5
        (self.root / "kanban-rememory.json").write_text(json.dumps(self.settings))
        ids = [f"CARD-{i:08d}" for i in range(1, 13)]
        for task in ids:
            self.kr(self.root, "new", task)
        self.commit(self.root, "Backlog")
        a, b = self.base / "a", self.base / "b"
        for root, group in ((a, ids[:4]), (b, ids[4:8])):
            self.git(self.root, "worktree", "add", "-qb", root.name, root)
            self.kr(root, "start", group[0], "--release")
            for task in group[1:]:
                self.kr(root, "start", task)
        self.assertIn(f"Next: {ids[8]}", self.kr(self.root, "resume"))
        path = self.card(a, ids[0])
        path.write_text(path.read_text() + "\n- State: blocked\n- Blocker: waiting for input\n")
        codes, output = self.race((a, "start", ids[8]), (a, "start", ids[9]), (b, "start", ids[10]))
        self.assertEqual(sorted(codes[:2]), [0, 1], output)
        self.assertEqual(codes[2], 0, output)
        for root in (a, b):
            self.assertEqual(self.kr(root, "show").count("WIP: 5/5"), 2)
            self.assertIn("WIP limit", self.kr(root, "start", ids[11], expected=1))

    def test_concurrent_publications(self):
        a, b = self.base / "release a", self.base / "release b"
        heads = {}
        (self.root / ".gitignore").write_text("__pycache__/\nnode_modules/\ndist/\n")
        for i, root in enumerate((a, b), 1):
            self.kr(self.root, "new", f"Spec {i}")
            self.commit(self.root, f"Backlog {i}")
            self.git(self.root, "worktree", "add", "-qb", f"phase-{i}", root)
            self.kr(root, "start", f"CARD-{i:08d}", "--release")
            (root / "node_modules/pkg").mkdir(parents=True)
            (root / "node_modules/pkg/index.js").touch()
            heads[root] = self.commit(root, f"Start {i}")
            self.kr(root, "check")
        publish = ["publish", "--summary", "Delivery", "--approval", "Yes", "--revision"]
        self.assertIn("Local main moved", self.kr(a, *publish, heads[a], expected=1))
        self.git(a, "merge", "--no-edit", "main")
        self.kr(a, "check")
        heads[a] = self.git(a, "rev-parse", "HEAD")
        self.assertIn("requires --revision", self.kr(a, *publish, heads[b], expected=1))
        codes, output = self.race(*[(root, *publish, heads[root]) for root in (a, b)])
        self.assertEqual(sorted(codes), [0, 1], output)
        self.assertFalse((a, b)[codes.index(0)].exists())
        remaining = (a, b)[codes.index(1)]
        self.assertIn("origin/main moved", output[codes.index(1)])
        self.assertTrue((remaining / "node_modules/pkg/index.js").exists())
        local = remaining / "dist/local.backup"
        local.parent.mkdir()
        local.touch()
        self.assertEqual(self.git(remaining, "rev-parse", "HEAD"), heads[remaining])
        self.assertEqual(self.git(self.root, "rev-parse", "main"), self.git(self.root, "rev-parse", "v0.1.0"))
        self.git(remaining, "merge", "--no-edit", "main")
        self.kr(remaining, "check")
        self.kr(remaining, *publish, heads[remaining], expected=1)
        # Simulate interruption after main advanced, before removing the phase record.
        unlink = Path.unlink
        def interrupt(path, *args, **kwargs):
            if path.name.startswith("phase-") and path.suffix == ".json":
                raise OSError("interrupted")
            return unlink(path, *args, **kwargs)

        with mock.patch.object(Path, "unlink", interrupt):
            self.assertIn("interrupted", self.kr(remaining, *publish, self.git(remaining, "rev-parse", "HEAD"), expected=1))
        summary = self.kr(remaining, "resume")
        self.assertIn("Recorded merge approval: - ", summary)
        self.assertIn("review the closing commit", summary)
        report = self.kr(remaining, "publish", "--summary", "Delivery")
        self.assertTrue(local.exists())
        self.assertIn(str(remaining), report)
        self.assertIn("ignored local file 'dist/local.backup'", report)
        self.assertRegex(report, r"\d+ KiB")
        self.assertEqual(self.git(self.root, "rev-parse", "origin/main"), self.git(self.root, "rev-parse", "v0.2.0"))
        day, = (self.root / "project/rememory").glob("*.md")
        self.assertEqual(day.read_text().count("Verified revision:"), 2)
        self.assertEqual(len(list((self.board("misc") / "completion").glob("*.md"))), 2)

    def test_parallel_release(self):
        root = self.root
        first, second = "CARD-00000001", "CARD-00000002"
        a, b = self.parallel()
        self.kr(root, "worktree", second)
        self.assertIn("Integrate or cancel", self.kr(root, "check", expected=1))
        self.assertIn("Integrate or cancel", self.kr(root, "publish", expected=1))
        self.kr(a, "move", second, "cancellation", expected=1)
        self.kr(a, "new", "Wrong checkout", expected=1)
        self.kr(a, "integrate", second, expected=1)
        for path in (a, b):
            (path / path.name).write_text("feature")
            self.commit(path, "Implement")
        # A second agent checks while the first is running its commands.
        with mock.patch.dict(os.environ, CODEX_THREAD_ID="delegate"):
            self.kr(a, "check", "--", sys.executable, str(b / "kanban-rememory/orchestrator/tools/kr.py"), "check")
        self.assertEqual(self.kr(root, "show").count("| verified "), 2)
        (a / "extra").touch()
        self.commit(a, "Adjust")
        shown = self.kr(root, "show")
        self.assertIn(f"stale {self.git(a, 'rev-parse', 'HEAD')}", shown)
        self.assertIn(f"run check {first}", shown)
        self.assertIn(f"integrate {second}", shown)
        self.assertIn("Run check", self.kr(root, "integrate", first, expected=1))
        self.kr(a, "check")
        self.kr(a, "check", "--", sys.executable, "-c", "exit(1)", expected=1)
        self.kr(root, "integrate", first, expected=1)
        self.kr(a, "check")
        self.kr(root, "integrate", first)
        self.kr(root, "move", first, "cancellation", expected=1)
        extra = b / "local"
        extra.touch()
        shown = self.kr(root, "show")
        self.assertNotIn("integrate or cancel", shown)
        self.assertIn(f"Next: wait for {second}", shown)
        self.assertIn("dirty", shown)
        self.assertIn("review local changes", shown)
        extra.unlink()
        self.assertIn(f"integrate {second}", self.kr(root, "show"))
        self.kr(root, "integrate", second)
        self.kr(root, "publish", "--summary", "Both", "--approval", "Yes", expected=1)
        self.kr(root, "check")
        (a / "__pycache__").mkdir(exist_ok=True)
        (a / "__pycache__/cached.pyc").touch()
        (b / "unfinished").touch()
        report = self.kr(root, "publish", "--summary", "Both", "--approval", "Yes")
        self.assertIn(str(b), report)
        self.assertIn("local changes", report)
        self.assertFalse(a.exists())
        self.assertTrue((b / "unfinished").exists())
        self.assertEqual(self.git(root, "rev-parse", "origin/main"), self.git(root, "rev-parse", "v0.1.0"))
        for path in (a, b):
            self.assertTrue((root / path.name).exists())
        self.assertIn("completion: 2", self.kr(root, "show"))

    def test_retained_card_protects_release(self):
        release = self.base / "release"
        (self.root / ".gitignore").write_text("node_modules/\n__pycache__/\n")
        self.commit(self.root, "Ignore dependencies")
        self.git(self.root, "worktree", "add", "-qb", "phase-1", release)
        self.kr(release, "new", "First")
        card = "CARD-00000001"
        self.kr(release, "start", card, "--release")
        self.commit(release, "Ready")
        self.kr(release, "worktree", card)
        child = release / ".worktrees/card-001"
        (child / "feature").touch()
        self.commit(child, "Implement")
        self.kr(child, "check")
        self.kr(release, "integrate", card)
        self.kr(release, "check")
        local = child / "node_modules/private.key"
        local.parent.mkdir()
        local.touch()
        report = self.kr(release, "publish", "--summary", "Delivery", "--approval", "Yes")
        self.assertTrue(local.exists())
        self.assertIn(str(child), report)
        self.assertIn("private.key", report)
        self.assertIn("contains a retained Card checkout", report)
        self.assertEqual(report.count(" KiB"), 2)

    def test_check_card_from_release(self):
        first, second = "CARD-00000001", "CARD-00000002"
        a, b = self.parallel()
        self.kr(self.root, "check", second, expected=1)
        self.kr(self.root, "worktree", second)
        (b / "unfinished").touch()
        (a / "first").touch()
        head = self.commit(a, "First")
        result = self.kr(self.root, "check", first, "--", sys.executable, "-c",
                         "from pathlib import Path; assert Path('first').is_file()")
        self.assertIn(head, result)
        self.assertEqual(self.kr(self.root, "show").count("| verified "), 1)
        self.kr(self.root, "check", expected=1)
        self.kr(self.root, "publish", expected=1)
        self.kr(self.root, "integrate", first)
        self.kr(self.root, "check", first, expected=1)

    def test_resume_from_card_reads_release_without_writing(self):
        a, _ = self.parallel()
        path = self.card(self.root, "CARD-00000001")
        path.write_text(path.read_text().replace("## History", "Keep F4.\n## History") +
                        "\n- 2026-12-29 — Review before commit.\n")
        before = self.git(self.root, "diff")
        summary = self.kr(a, "resume")
        for value in ("codex/phase-001", str(a), "Keep F4.", "- 2026-12-29 — Review before commit.",
                      "Recorded merge approval: unknown", "Last verified revision: unknown"):
            self.assertIn(value, summary)
        self.assertEqual(self.git(self.root, "diff"), before)
        self.git(a, "switch", "-qc", "other")
        self.assertIn("Restore codex/card-001", self.kr(self.root, "resume"))

    def test_worktree_requires_release(self):
        self.kr(self.root, "new", "Direct")
        self.kr(self.root, "start", "CARD-00000001", "--main")
        self.commit(self.root, "Start")
        self.assertIn("require a release", self.kr(self.root, "worktree", "CARD-00000001", expected=1))

    def test_parallel_limits_and_cancellation(self):
        root = self.root
        a, b = self.parallel(1)
        self.assertIn("WIP limit", self.kr(root, "worktree", "CARD-00000002", expected=1))
        self.assertFalse(b.exists())
        (a / "project/rememory/extra.md").touch()
        self.commit(a, "Wrong scope")
        self.assertIn("Only the release", self.kr(a, "check", expected=1))
        self.kr(root, "move", "CARD-00000001", "cancellation")
        self.commit(root, "Cancel")
        self.kr(a, "check", expected=1)
        self.kr(root, "check")

    def test_parallel_conflict(self):
        root = self.root
        a, b = self.parallel()
        self.kr(root, "worktree", "CARD-00000002")
        for path in (a, b):
            (path / "shared").write_text(path.name)
            self.commit(path, "Edit")
            self.kr(path, "check")
        self.kr(root, "integrate", "CARD-00000001")
        before = self.git(root, "rev-parse", "HEAD")
        self.assertIn("Merge failed", self.kr(root, "integrate", "CARD-00000002", expected=1))
        self.assertEqual(before, self.git(root, "rev-parse", "HEAD"))
        self.assertEqual("", self.git(root, "status", "--porcelain"))
        # Resolve against the integrated tree, then verify the new revision.
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(b, "rebase", before)
        (b / "shared").write_text("both")
        self.git(b, "add", "shared")
        self.git(b, "-c", "core.editor=true", "rebase", "--continue")
        self.kr(root, "integrate", "CARD-00000002", expected=1)
        self.kr(b, "check")
        self.kr(root, "integrate", "CARD-00000002")
        self.assertEqual("both", (root / "shared").read_text())

    def test_new_allocates_project_wide_ids_once(self):
        self.kr(self.root, "new", "First", "--module", "a")
        first = self.board("a") / "backlog/card-00000001-first.md"
        self.assertIn('id: "CARD-00000001"\nmodule: "a"\n---\n\n# CARD-00000001 — First\n', first.read_text())
        self.kr(self.root, "new", "Default", "--body", stdin="- Dependencies: None.\n\n## Acceptance criteria\n")
        self.assertTrue((self.board("misc") / "backlog/card-00000002-default.md").read_text().endswith(
            "# CARD-00000002 — Default\n\n- Dependencies: None.\n\n## Acceptance criteria\n"))
        self.assertIn("empty Card body", self.kr(self.root, "new", "Empty", "--body", expected=1))
        (self.root / "kanban-rememory.json").write_text(json.dumps(dict(self.settings, last_card_id=40)))
        self.assertIn("must contain", self.kr(self.root, "new", "Refused", expected=1))
        (self.root / "kanban-rememory.json").write_text(json.dumps(self.settings))
        self.kr(self.root, "new", "Later", "--module", "b")
        self.assertTrue((self.board("b") / "backlog/card-00000003-later.md").is_file())
        shutil.copy(first, self.board("b") / "backlog" / first.name)
        self.assertIn("Duplicate CARD-00000001", self.kr(self.root, "new", "Collision", expected=1))
        self.assertIn("Unknown module", self.kr(self.root, "new", "Elsewhere", "--module", "z", expected=1))

    def test_moves_follow_the_workflow_and_keep_history(self):
        self.kr(self.root, "new", "Example", "--module", "a")
        self.assertIn("not allowed", self.kr(self.root, "move", "CARD-00000001", "completion", expected=1))
        self.assertIn("start CARD-00000001", self.kr(self.root, "move", "CARD-00000001", "development", expected=1))
        self.kr(self.root, "move", "CARD-00000001", "cancellation")
        moved = self.board("a") / "cancellation/card-00000001-example.md"
        self.assertRegex(moved.read_text(), r"## History\n\n- \S+ — Stage moved from `backlog` to `cancellation`\.\n$")
        self.assertIn("history", self.kr(self.root, "move", "CARD-00000001", "backlog", expected=1))

    def test_validate_skips_the_templates_written_for_other_repositories(self):
        template = self.root / "kanban-rememory/orchestrator/templates/AGENTS.md"
        template.parent.mkdir(parents=True, exist_ok=True)
        template.write_text("[workflow](kanban-rememory/orchestrator/workflow.md)\n")
        self.kr(self.root, "validate")

    def test_validate_reports_each_record_and_document_problem(self):
        self.kr(self.root, "new", "Example", "--module", "a")
        self.kr(self.root, "new", "Shared")
        self.kr(self.root, "validate")
        card = self.board("a") / "backlog/card-00000001-example.md"
        card.write_text(card.read_text().replace('module: "a"', 'module: "b"')
                        + "\n## Resources\n\n- [Spec](../resources/other.png)\n")
        (self.board("a") / "resources/other.png").write_text("image")
        shared = self.board("misc") / "backlog/card-00000002-shared.md"
        shared.write_text(shared.read_text().replace('module: "misc"', 'module: "misc"\naffected_modules: ["misc"]'))
        (self.board("a") / "backlog/notes.md").write_text("x\n")
        (self.board("b") / "completion/card-00000009-done.md").write_text(
            '---\nid: "CARD-00000009"\nmodule: "b"\n---\n\n## Acceptance criteria\n\n- [ ] Open.\n\n'
            "[Old link](gone.md)\n")
        shutil.copy(card, self.board("b") / "cancellation" / card.name)
        (self.root / "project/modules/z").mkdir()
        guide = self.root / "kanban-rememory/documentation/guide.md"
        guide.parent.mkdir()
        guide.write_text("[Missing](missing.md) [Anchor](#nowhere) `kanban-rememory/orchestrator/tools/gone.py`\n")
        os.symlink(self.root, self.board("a") / "resources/link")
        output = self.kr(self.root, "validate", expected=1)
        for finding in ("needs exactly one module field set to a", "attachment ../resources/other.png",
                        "affected_modules must list", "notes.md: expected card-NNNNNNNN",
                        "duplicate CARD-00000001", "project/modules/z: module missing", "missing link target missing.md",
                        "missing heading anchor #nowhere", "missing tool kanban-rememory/orchestrator/tools/gone.py", "symbolic link"):
            self.assertIn(finding, output)
        self.assertNotIn("gone.md", output)  # completed Cards keep the links of their time

    def test_remote_tag_stops_publication_before_closure(self):
        root = self.root
        self.kr(root, "new", "Conflict")
        self.kr(root, "start", "CARD-00000001", "--main")
        candidate = self.commit(root, "Ready")
        self.kr(root, "check")
        upstream = self.git(root, "rev-parse", "origin/main")
        self.git(self.base / "origin.git", "tag", "v0.0.1", upstream)
        output = self.kr(root, "publish", "--summary", "Ready", "--approval", "Yes", expected=1)
        self.assertIn("Remote tag v0.0.1", output)
        self.assertEqual(self.git(root, "rev-parse", "HEAD"), candidate)
        self.assertEqual(self.git(root, "status", "--porcelain"), "")
        self.assertEqual(self.git(self.base / "origin.git", "rev-parse", "main"), upstream)

    def test_phase_from_start_to_publish(self):
        self.settings["workflow"].pop("auto_archive", None)
        (self.root / "kanban-rememory.json").write_text(json.dumps(self.settings))
        for title, module in (("Alpha", "a"), ("Beta", "a"), ("Other", "b"), ("Dropped", "a")):
            self.kr(self.root, "new", title, "--module", module)
        self.commit(self.root, "Add Cards")
        root = self.root
        self.assertIn("Choose where to work", self.kr(root, "start", "CARD-00000001", expected=1))
        self.assertIn("dedicated branch", self.kr(root, "start", "CARD-00000001", "--release", expected=1))
        self.git(root, "switch", "-qc", "claude/phase-1")
        self.assertIn("from main", self.kr(root, "start", "CARD-00000001", "--main", expected=1))
        self.kr(root, "start", "CARD-00000001", "--release")
        self.commit(root, "Start")
        self.git(root, "switch", "-qc", "other", "main")
        self.assertIn("runs on claude/phase-1", self.kr(root, "start", "CARD-00000003", expected=1))
        self.assertIn("runs on claude/phase-1", self.kr(root, "new", "Late", expected=1))
        self.git(root, "switch", "-q", "claude/phase-1")
        self.assertIn("belongs to b", self.kr(root, "start", "CARD-00000003", expected=1))
        self.assertIn("WIP limit", self.kr(root, "start", "CARD-00000002", expected=1))
        self.kr(root, "move", "CARD-00000001", "completion")
        self.kr(root, "start", "CARD-00000004")
        self.kr(root, "move", "CARD-00000004", "cancellation")  # abandoned inside the phase: skipped at closure
        self.kr(root, "start", "CARD-00000002")
        (root / "src.txt").write_text("change\n")
        self.assertIn("local changes", self.kr(root, "check", expected=1))
        self.commit(root, "Implement")
        moved = self.git(root, "commit-tree", "origin/main^{tree}", "-p", "origin/main", "-m", "Advance main")
        self.git(root, "push", "-q", "origin", f"{moved}:refs/heads/main")
        self.assertIn("Merge origin/main", self.kr(root, "check", expected=1))
        self.git(root, "merge", "-q", "--no-edit", "origin/main")
        self.kr(root, "check", "--", sys.executable, "-c", "pass", "--", sys.executable, "-c", "raise SystemExit(3)",
                expected=3)
        self.assertIn("verified: no", self.kr(root, "show"))
        (root / "src.txt").write_text("fixed\n")
        candidate = self.commit(root, "Fix\n\nCo-Authored-By: Fixture Agent <agent@example.invalid>")
        self.assertIn("is not verified", self.kr(root, "publish", "--summary", "S.", "--approval", "Yes", expected=1))
        self.assertIn(f"Verified revision: {candidate}", self.kr(root, "check", "--", sys.executable, "-c", "pass"))
        (root / "src.txt").write_text("unapproved\n")
        self.commit(root, "Change after approval")
        self.assertIn("only Cards and the journal: src.txt", self.kr(root, "publish", expected=1))
        self.git(root, "reset", "-q", "--hard", candidate)
        hook = self.base / "origin.git/hooks/update"
        hook.write_text('#!/bin/sh\n[ "$1" != refs/tags/v0.1.0 ]\n')
        hook.chmod(0o755)
        self.kr(root, "publish", "--summary", "Alpha and Beta.", "--approval", "Oui, fusionne", expected=1)
        self.assertEqual(self.git(self.base / "origin.git", "rev-parse", "main"), moved)
        hook.unlink()  # the push failed after the closing commit: publishing again must not close twice
        closing = self.git(root, "rev-parse", "HEAD")
        self.assertIn("Co-Authored-By: Fixture Agent <agent@example.invalid>", self.git(root, "log", "-1", "--format=%B"))
        output = self.kr(root, "publish", "--summary", "Alpha and Beta.", "--notify", "Chat", "--language", "fr")
        self.assertIn("Session auto-archive: enabled", output)
        self.assertIn(f"Published {closing} on origin/main as v0.1.0", output)
        self.assertEqual(json.loads((root / "kanban-rememory.json").read_text())["version"], "0.1.0")
        self.assertEqual(self.git(root, "rev-parse", "v0.1.0^{commit}"), closing)
        self.assertEqual(self.git(root, "ls-remote", "origin", "refs/tags/v0.1.0").split()[0], self.git(root, "rev-parse", "v0.1.0"))
        self.assertIn("nothing was sent", output)  # no Telegram configuration in this HOME: the publication stands
        for task_id in ("CARD-00000001", "CARD-00000002"):
            self.assertEqual(self.card(root, task_id).read_text().count(
                f"verified candidate `{candidate}`: “Oui, fusionne”"), 1)
        self.assertNotIn("Merge approved", self.card(root, "CARD-00000004").read_text())
        journal = "".join(day.read_text() for day in (root / "project/rememory").glob("*.md"))
        self.assertEqual(journal.count("## a/CARD-00000001"), 1)
        self.assertRegex(journal, r"## a/CARD-00000001\n\nAlpha and Beta\.\n\nPhase Cards: CARD-00000001, "
                                  r"CARD-00000004, CARD-00000002\.\n\nDuration: .+ Tokens \(Claude Code\): unavailable \(no matching session log\)\.")
        self.assertIn(f"Verified revision: `{candidate}`. [Card](<../modules/a/completion/", journal)
        self.assertEqual(self.git(root, "ls-remote", "origin", "refs/heads/main").split()[0], closing)
        self.assertEqual((self.git(root, "branch", "--show-current"), self.git(root, "rev-parse", "HEAD")),
                         ("main", closing))
        self.assertNotIn("claude/phase-1", self.git(root, "branch", "--list"))
        self.assertIn("Phase: none", self.kr(root, "show"))
        self.assertRegex(self.kr(root, "versions"), r"Current version: 0\.1\.0\nv0\.1\.0 \| \d{4}-\d\d-\d\d \| Close ")

    def test_phase_on_main_commits_there_and_publishes_with_a_patch_tag(self):
        self.kr(self.root, "new", "Direct", "--module", "a")
        self.commit(self.root, "Add Card")
        root = self.root
        self.assertNotIn("Next:", self.kr(root, "show"))
        self.kr(root, "start", "CARD-00000001", "--main")
        self.assertIn("Next: commit the changes", self.kr(root, "show"))
        (root / "src.txt").write_text("change\n")
        config = root / "kanban-rememory.json"
        flags = {"slack": {"configured": True, "active": True}, "telegram": {"configured": True, "active": False}}
        self.settings["workflow"]["auto_archive"] = False
        config.write_text(json.dumps(dict(self.settings, notifications=flags)))
        candidate = self.commit(root, "Implement on main")
        self.assertIn("Next: run check", self.kr(root, "show"))
        self.kr(root, "check")
        self.assertIn("Next: ask for approval, then publish", self.kr(root, "show"))
        run = subprocess.run
        notifications = []

        def simulate_notification(args, **kwargs):
            if len(args) > 1 and Path(args[1]).name == "notifications.py":
                notifications.append(args[2:])
                return subprocess.CompletedProcess(args, 0, "Slack: confirmed delivery.\n", "")
            return run(args, **kwargs)

        with mock.patch.object(subprocess, "run", side_effect=simulate_notification):
            output = self.kr(root, "publish", "--summary", "Direct.", "--approval", "Oui")
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications[0][:7],
                         ["completed", "--card", "CARD-00000001", "--id", "delivery", "--text", "Direct."])
        self.assertIn("Session auto-archive: disabled", output)
        self.assertIn("Slack: confirmed delivery.", output)
        self.assertIn(" as v0.0.1", output)
        self.assertEqual(self.git(root, "tag", "--list"), "v0.0.1")
        self.assertEqual(self.git(root, "ls-remote", "origin", "refs/tags/v0.0.1").split()[0], self.git(root, "rev-parse", "v0.0.1"))
        self.assertEqual(json.loads((root / "kanban-rememory.json").read_text())["version"], "0.0.1")
        self.assertEqual(self.git(root, "ls-remote", "origin", "refs/heads/main").split()[0],
                         self.git(root, "rev-parse", "HEAD"))
        self.assertEqual(self.git(root, "rev-parse", "HEAD~1"), candidate)
        self.assertIn("Phase: none", self.kr(root, "show"))

    def test_check_and_publish_refuse_unsafe_states(self):
        root = self.root
        self.kr(root, "new", "Direct", "--module", "a")
        self.commit(root, "Add Card")
        self.kr(root, "start", "CARD-00000001", "--main")
        (root / "project/modules/a/backlog/notes.md").write_text("x\n")
        self.commit(root, "Invalid record")
        self.kr(root, "check", expected=1)  # validate fails: nothing is verified
        self.assertIn("run check", self.kr(root, "show"))
        (root / "project/modules/a/backlog/notes.md").unlink()
        self.commit(root, "Fix record")
        self.kr(root, "check")
        self.assertIn("nonempty single lines", self.kr(root, "publish", "--summary", "a\nb", "--approval", "Oui", expected=1))
        self.assertIn("alert needs --summary", self.kr(root, "publish", "--notify", "Chat", expected=1))
        self.assertIn("Give --summary and --approval", self.kr(root, "publish", expected=1))
        configuration = self.base / "HOME/.config/kanban-rememory/telegram.json"
        configuration.parent.mkdir(parents=True)
        configuration.write_text("{}")  # configured Telegram: the delivery alert is automatic, so the summary is required
        self.assertIn("alert needs --summary", self.kr(root, "publish", "--approval", "Oui", expected=1))
        configuration.unlink()
        with self.card(root, "CARD-00000001").open("a") as stream:
            stream.write("Note.\n")
        self.commit(root, "Note")
        self.assertIn("lacks its closure", self.kr(root, "publish", "--summary", "S", "--approval", "Oui", expected=1))
        self.kr(root, "check")
        self.git(self.base, "clone", "-q", "-b", "main", "origin.git", "other")
        other = self.base / "other"
        (other / "elsewhere.txt").write_text("moved\n")
        self.commit(other, "Move origin")
        self.git(other, "push", "-q", "origin", "main")
        self.assertIn("origin/main moved", self.kr(root, "publish", "--summary", "S", "--approval", "Oui", expected=1))
        self.assertIn("Merge origin/main", self.kr(root, "check", expected=1))
        self.assertEqual(self.git(root, "ls-remote", "origin", "refs/heads/main").split()[0], self.git(other, "rev-parse", "HEAD"))

    def test_report_sums_durations_and_host_tokens_of_the_phase(self):
        start = datetime.fromisoformat("2026-11-15T10:00:00+01:00")
        end = datetime.fromisoformat("2026-11-15T11:30:00+01:00")
        history = ("- 2026-11-15T10:05:00+01:00 — Stage moved from `backlog` to `development`.\n"
                   "- 2026-11-15T10:20:00+01:00 — Stage moved from `development` to `completion`.\n")
        self.assertEqual(report.card_duration(history, ["development"], "completion"), "15 min")
        self.assertEqual(report.minutes(start, end), "1 h 30 min")
        work = self.base / "work"
        logs = self.base / "KR_CLAUDE_HOME/projects" / "".join(c if c.isalnum() else "-" for c in str(work))
        logs.mkdir(parents=True)
        usage = lambda n: {"input_tokens": n, "cache_creation_input_tokens": 2 * n,
                           "cache_read_input_tokens": 3 * n, "output_tokens": 4 * n}
        rows = [{"timestamp": "2026-11-15T08:59:59Z", "message": {"id": "old", "usage": usage(100)}},
                {"timestamp": "2026-11-15T09:10:00Z", "message": {"id": "m1", "model": "claude-test", "usage": usage(1)}},
                {"timestamp": "2026-11-15T09:10:01Z", "message": {"id": "m1", "model": "claude-test", "usage": usage(1)}},
                {"timestamp": "2026-11-15T09:20:00Z", "message": {"id": "m2", "model": "claude-test", "usage": usage(2)}},
                {"timestamp": "2026-11-15T12:00:00Z", "message": {"id": "late", "usage": usage(100)}}]
        (logs / "s.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\nnot json\n")
        rollout = self.base / "KR_CODEX_HOME/sessions/2026/11/15/rollout-x.jsonl"
        rollout.parent.mkdir(parents=True)
        count = lambda at, i, c, o: {"timestamp": at, "type": "event_msg", "payload": {"type": "token_count", "info": {
            "total_token_usage": {"input_tokens": i, "cached_input_tokens": c, "output_tokens": o}}}}
        rows = [{"timestamp": "2026-11-15T08:00:00Z", "type": "session_meta", "payload": {"cwd": str(work), "id": "session"}},
                count("2026-11-15T08:30:00Z", 100, 50, 10), count("2026-11-15T09:30:00Z", 300, 150, 40),
                count("2026-11-15T12:00:00Z", 900, 450, 90)]
        rows.insert(1, {"type": "turn_context", "payload": {"model": "codex-test"}})
        rows.insert(4, rows[3])
        rollout.write_text("\n".join(map(json.dumps, rows)) + "\n")
        text = report.report(start, end, [("CARD-1", history)], ["development"], "completion", {work})
        self.assertIn("Duration: 1 h 30 min (CARD-1 15 min).", text)
        self.assertIn("Tokens (Claude Code): input 18, uncached input 3, cache read 9, cache write 6, "
                      "output 12, cache rate 50.00%, calls 2, models claude-test.", text)
        self.assertIn("Tokens (Codex): input 200, uncached input 100, cache read 100, cache write n/a, "
                      "output 30, cache rate 50.00%, calls 1, models codex-test.", text)
        self.assertIn("Tokens (Claude Code): unavailable (no matching session log).", report.report(start, end, [], [], "", {self.base}))
        self.assertIn("- CARD-1 — Tokens (Claude Code): input 6,", text)
        self.assertIn("- Phase only — Tokens (Claude Code): input 12,", text)
        second = history.replace("10:20", "10:45").replace("10:05", "10:20")
        cards = [("CARD-1", history), ("CARD-2", second)]
        state = {"session": report.fingerprint("session")}
        rows[3:3] = [count("2026-11-15T09:10:00Z", 150, 70, 20),
                     {"type": "turn_context", "payload": {"model": "second-model"}}]
        rollout.write_text("\n".join(map(json.dumps, rows)))
        other = rollout.with_name("rollout-other.jsonl")
        other.write_text(rollout.read_text().replace('"session"', '"other"'))
        text = report.report(start, end, cards, ["development"], "completion", {work}, state)
        self.assertIn("Tokens (Codex): input 200, uncached input 100, cache read 100, cache write n/a, "
                      "output 30, cache rate 50.00%, calls 2, models codex-test, second-model.", text)
        self.assertIn("- CARD-1 — Tokens (Codex): input 50, uncached input 30, cache read 20, cache write n/a, output 10, cache rate 40.00%, "
                      "calls 1, models codex-test.", text)
        self.assertIn("- CARD-2 — Tokens (Codex): input 150, uncached input 70, cache read 80, cache write n/a, output 20,", text)
        self.assertIn("no usage for phase session", text)
        transfer = {"at": "2026-11-15T10:20:00+01:00", "from": report.fingerprint("s")}
        switched = report.report(start, end, cards, ["development"], "completion", {work},
                                 dict(state, transfers=[transfer]))
        self.assertIn("- CARD-1 — Tokens (Claude Code): input 6,", switched)
        self.assertIn("- CARD-2 — Tokens (Codex): input 150,", switched)
        overlap = [("CARD-1", history), ("CARD-2", history)]
        text = report.report(start, end, overlap, ["development"], "completion", {work}, state)
        self.assertIn("- Phase only — Tokens (Codex): input 200,", text)
        self.assertIn("- CARD-1 — No attributable usage.", text)

    def test_missing_and_zero_cache_metrics(self):
        message = {"timestamp": "2026-11-15T09:10:00Z", "message": {"usage": {"input_tokens": 0, "output_tokens": 5}}}
        work = self.base / "work"
        logs = self.base / "KR_CLAUDE_HOME/projects" / "".join(c if c.isalnum() else "-" for c in str(work))
        logs.mkdir(parents=True)
        at = report.moment(message["timestamp"])
        for expected in ("n/a", "0"):
            (logs / "s.jsonl").write_text(json.dumps(message))
            text = report.report(at, at, [], [], "", {work})
            self.assertIn(f"input {expected}, uncached input 0, cache read {expected}, cache write {expected}, "
                          "output 5, cache rate n/a, calls 1, models n/a.", text)
            message["message"]["usage"].update(cache_creation_input_tokens=0, cache_read_input_tokens=0)

    def test_config_file_holds_the_settings_and_picks_the_working_folder(self):
        fresh = self.repository("fresh")
        self.install(fresh, dict(self.settings, directory="work", kit="0.3.0"))
        self.assertTrue((fresh / "work/rememory").is_dir())
        self.assertFalse((fresh / "project").exists())
        self.assertIn("Kanban validation passed", self.kr(fresh, "validate"))
        for change in ({"directory": "../x"}, {"directory": "kanban-rememory"}, {"directory": ".git"}, {"directory": ""},
                       {"workflow": dict(WORKFLOW, auto_archive=0)}, {"kit": "x"}, {"other": 1}):
            (fresh / "kanban-rememory.json").write_text(json.dumps(dict(self.settings, **change)))
            self.assertIn("Invalid kanban-rememory.json", self.kr(fresh, "validate", expected=1))
        (fresh / "kanban-rememory.json").write_text("[]")
        self.assertIn("Invalid kanban-rememory.json", self.kr(fresh, "validate", expected=1))


if __name__ == "__main__":
    unittest.main()
