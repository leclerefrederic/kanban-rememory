"""build-kit.py: the ZIP holds the committed kit under kanban-rememory/, every installer script but its tests, and nothing else."""

import importlib.util
import json
import os
from unittest import mock
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location("build_kit", Path(__file__).with_name("build-kit.py"))
build_kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_kit)


class BuildKitTests(unittest.TestCase):
    def test_zip_holds_the_committed_kit_files_under_kanban_rememory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {"kanban-rememory.json": json.dumps({"version": "1.2.3"}), "notes.md": "not in the kit\n",
                     "kanban-rememory/orchestrator/tools/kr.py": "print()\n", "kanban-rememory/orchestrator/tools/test-kr.py": "tests\n", "kanban-rememory/orchestrator/templates/GUARDRAILS.md": "rules\n", "dist/installer/init.py": "installer\n",
                     "dist/installer/more.py": "second\n", "dist/installer/test-init.py": "test\n"}
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            for args in (["init", "-q", "-b", "main"], ["add", "-A"],
                         ["-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-qm", "kit"]):
                subprocess.check_call(["git", *args], cwd=root)
            sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
            subprocess.check_call(["git", "tag", "v1.2.3"], cwd=root)
            run = subprocess.check_call

            def publish(command, cwd):
                if command[0] != "gh":
                    return run(command, cwd=cwd)
                self.assertEqual(command[:4], ["gh", "release", "create", "v1.2.3"])
                self.assertIn("--verify-tag", command)
                self.assertEqual(Path(command[4]).name, "kanban-rememory-kit-latest.zip")
                with zipfile.ZipFile(command[4]) as kit:
                    self.assertEqual(kit.read("kanban-rememory-kit-1.2.3/kanban-rememory/VERSION"), b"1.2.3\n")

            with mock.patch.dict(os.environ, KR_SHA=sha, KR_VERSION="1.2.3"), mock.patch(
                    "subprocess.check_call", side_effect=publish) as calls:
                build_kit.main(["--publish"], root)
                self.assertEqual(calls.call_args.args[0][0], "gh")
            archive = build_kit.build(root)
            self.assertEqual(archive, root / "dist/kanban-rememory-kit-1.2.3.zip")
            with zipfile.ZipFile(archive) as kit:
                names = set(kit.namelist())
                version = kit.read("kanban-rememory-kit-1.2.3/kanban-rememory/VERSION").decode()
        prefix = "kanban-rememory-kit-1.2.3/"
        self.assertTrue(all(name.startswith((prefix + "kanban-rememory/", prefix + "installer/")) for name in names - {prefix}))
        self.assertIn(prefix + "installer/init.py", names)
        self.assertIn(prefix + "installer/more.py", names)
        self.assertNotIn(prefix + "installer/test-init.py", names)
        self.assertEqual(version, "1.2.3\n")
        self.assertIn(prefix + "kanban-rememory/orchestrator/templates/GUARDRAILS.md", names)
        self.assertIn(prefix + "kanban-rememory/orchestrator/tools/kr.py", names)
        self.assertNotIn(prefix + "kanban-rememory/orchestrator/tools/test-kr.py", names)


    def test_the_real_kit_validates_once_installed(self):
        """Build this repository's kit, install it into an empty folder with its own installer, and run validate."""
        proposal = {"name": "T", "directory": "work", "modules": ["misc"],
                    "workflow": {"stages": ["backlog", "development", "completion", "cancellation"],
                                 "active": ["development"], "completed": "completion", "wip_limit": 1,
                                 "timezone": "Europe/Paris",
                                 "transitions": {"backlog": ["development", "cancellation"],
                                                 "development": ["completion", "cancellation"]}},
                    "version": "0.0.0"}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            archive = build_kit.build(build_kit.ROOT, target / "kit.zip")
            with zipfile.ZipFile(archive) as kit:
                kit.extractall(target / "unpacked")
            folder = next((target / "unpacked").iterdir())
            project = target / "project"
            project.mkdir()
            (target / "proposal.json").write_text(json.dumps(proposal))
            shutil.copytree(folder / "kanban-rememory", project / "kanban-rememory")
            subprocess.check_call(["git", "init", "-q"], cwd=project)
            subprocess.check_call(["python3", str(folder / "installer/init.py"), str(target / "proposal.json"), "--apply"],
                                  cwd=project, stdout=subprocess.DEVNULL)
            result = subprocess.run(["python3", "kanban-rememory/orchestrator/tools/kr.py", "validate"], cwd=project,
                                    capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stdout.strip().splitlines()[-1]),
                             (0, "Kanban validation passed."), result.stdout)


if __name__ == "__main__":
    unittest.main()
