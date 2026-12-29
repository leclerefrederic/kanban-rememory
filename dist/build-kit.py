"""Build the installation kit as a ZIP archive from the committed files of HEAD.

The kit sits under kanban-rememory/, the one folder the install replaces; installer/ holds every file of
dist/installer/ except the tests (test-*). The kit's own tests (tools/test-*.py) stay out too. Both stay inside the archive's own folder. kanban-rememory.json is this repository's own configuration and stays out; VERSION
carries the kit version."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build(root, output=None, revision="HEAD"):
    """Write dist/kanban-rememory-kit-<version>.zip, or output, and return its path."""
    config = subprocess.check_output(["git", "show", f"{revision}:kanban-rememory.json"], cwd=root)
    version = json.loads(config)["version"]
    folder = f"kanban-rememory-kit-{version}"
    target = Path(output) if output else root / "dist" / f"{folder}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(["git", "archive", "--format=zip", f"--prefix={folder}/", "-o", str(target),
                           revision, "--", "kanban-rememory", ":(exclude)kanban-rememory/orchestrator/tools/test-*.py"], cwd=root)
    with zipfile.ZipFile(target, "a") as kit:
        listing = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", revision, "--", "dist/installer"],
                                          cwd=root, text=True).splitlines()
        for name in listing:
            relative = Path(name).relative_to("dist/installer")
            if not relative.name.startswith("test-"):
                kit.writestr(f"{folder}/installer/{relative.as_posix()}",
                             subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=root))
        kit.writestr(f"{folder}/kanban-rememory/VERSION", f"{version}\n")
    return target


def main(argv=None, root=ROOT):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) > 1:
        raise SystemExit("usage: build-kit.py [output.zip | --publish]")
    try:
        if argv == ["--publish"]:
            sha = os.environ["KR_SHA"]
            tag = "v" + os.environ["KR_VERSION"]
            ref = f"refs/tags/{tag}^{{commit}}"
            if subprocess.check_output(["git", "rev-parse", ref], cwd=root, text=True).strip() != sha:
                raise ValueError(f"{tag} differs from the published commit.")
            with tempfile.TemporaryDirectory() as directory:
                archive = build(root, Path(directory) / "kanban-rememory-kit-latest.zip", sha)
                subprocess.check_call(["gh", "release", "create", tag, str(archive), "--verify-tag",
                                       "--title", tag, "--notes", f"Kanban Rememory {tag}"], cwd=root)
        else:
            print(build(root, argv[0] if argv else None))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Cannot build the kit: {error}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
