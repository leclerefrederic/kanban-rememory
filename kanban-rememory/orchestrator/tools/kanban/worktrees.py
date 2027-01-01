"""Local Card checkouts. Only the release checkout changes the board or merges."""

from contextlib import contextmanager
import os
from pathlib import Path
import subprocess

from .board import card_blocker, find_card
from .project import common_directory, git, settings_path, modules_path, journal_path


def records(root):
    return (f"{modules_path(root).as_posix()}/", f"{journal_path(root).as_posix()}/")


def is_ancestor(root, ancestor, revision):
    result = subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, revision], cwd=root)
    if result.returncode not in (0, 1):
        result.check_returncode()
    return result.returncode == 0


def dirty(root):
    return git(root, "--no-optional-locks", "status", "--porcelain", "--untracked-files=normal")


def require_clean(root):
    if dirty(root):
        raise ValueError("Commit or remove the local changes first: only a committed revision counts.")


@contextmanager
def locked(file):
    """Serialize shared updates, including across linked checkouts. OS releases on exit."""
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.with_suffix(".lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def checkout(entry):
    root = Path(entry["path"])
    if (not (root / ".git").is_file()
            or git(root, "symbolic-ref", "--short", "HEAD") != entry["branch"]):
        raise ValueError(f"Restore {entry['branch']} in {root}.")
    return root


def generated(name):
    parts = name.split("/")
    if name == "node_modules/.package-lock.json":
        return True
    if len(parts) < 2 or any(part.startswith(".") for part in parts):
        return False
    if any(marker in name.lower() for marker in ("secret", "credential", "private", "token", "password")):
        return False
    if parts[-2] == "__pycache__":
        return parts[-1].endswith(".pyc")
    if parts[0] == "node_modules" and parts[-1] in {
            "package.json", "LICENSE", "README.md", "CHANGELOG.md"}:
        return True
    return (parts[0] in {"node_modules", "dist"}
            and parts[-1].endswith((".js", ".mjs", ".cjs", ".ts", ".css", ".map", ".wasm", ".html")))


def remove_checkout(parent, path, revision):
    require_clean(path)
    if git(path, "rev-parse", "HEAD") != revision:
        raise ValueError("the checkout revision changed")
    if not (path / ".git").is_file():
        raise ValueError("primary checkout")
    # Git removes ignored files too. Preserve the entire checkout on any unknown path.
    ignored = subprocess.check_output(
        ["git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard"], cwd=path)
    for name in ignored.split(b"\0"):
        if name and not generated(os.fsdecode(name)):
            raise ValueError(f"ignored local file {os.fsdecode(name)!r}")
    git(parent, "worktree", "remove", str(path))


def report_kept(path, reason):
    try:
        size = subprocess.check_output(["du", "-sk", str(path)], text=True).split()[0] + " KiB"
    except (OSError, subprocess.CalledProcessError):
        try:
            total = sum(item.lstat().st_size for item in path.rglob("*"))
            size = f"{(total + 1023) // 1024} KiB apparent"
        except OSError:
            size = "size unavailable"
    print(f"Kept {path} ({size}): {reason}")


def remove_completed(root, state):
    kept = False
    for card, entry in state.get("worktrees", {}).items():
        path = Path(entry["path"])
        if not path.exists():
            continue
        try:
            if not entry.get("integrated"):
                raise ValueError("not integrated")
            remove_checkout(root, checkout(entry), entry["integrated"])
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            report_kept(path, f"{card}: {error}")
            kept = True
    return kept


def card_action(project, state, card, entry, path):
    root = checkout(entry)
    head = git(root, "rev-parse", "HEAD")
    if git(project.root, "branch", "--show-current") != state["branch"]:
        return "unavailable", f"restore {state['branch']} first"
    if blocker := card_blocker(path):
        return "waiting", blocker
    if dirty(root):
        return f"dirty {head}", "review local changes and resume work here"
    if head == entry["base"]:
        return f"unchecked {head}", "resume Card work here"
    if head != entry["verified"]:
        check_scope(project, state, entry, head)
        status = "stale" if entry["verified"] else "unchecked"
        return f"{status} {head}", f"run check {card} from the release"
    if dirty(project.root):
        return f"verified {head}", "resolve local release changes first"
    if not is_ancestor(project.root, head, "HEAD"):
        check_scope(project, state, entry, head)
    return f"verified {head}", f"review, then integrate {card} from the release if approved"


def describe(project, state):
    for card, entry in state["worktrees"].items():
        _, stage, path = find_card(project, card)
        action = None
        if stage in project.frozen - {project.workflow["completed"]}:
            status = "cancelled"
        elif entry.get("integrated"):
            status = "integrated " + entry["integrated"]
        else:
            try:
                status, action = card_action(project, state, card, entry, path)
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                status, action = "unavailable", str(error)
        print(f"  {card} | {entry['branch']} | {status} | {entry['path']}")
        if entry["verified"] and not status.startswith(("verified", "integrated")):
            print(f"    Last verified revision: {entry['verified']}")
        if action:
            print(f"    Next: {action}")


def create(phase, card):
    state = phase.here()
    if state["mode"] != "release":
        raise ValueError("Worktrees require a release.")
    if card in state.get("worktrees", {}):
        raise ValueError(f"{card} already has a worktree: run show.")
    root = phase.root
    number = card.split("-")[1].lstrip("0").zfill(3)
    branch = state["branch"].rpartition("/")[0]
    branch = (branch + "/" if branch else "") + "card-" + number
    path = root / ".worktrees" / f"card-{number}"
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError(f"Refusing a symlink in {path}.")
    if path.exists() or git(root, "branch", "--list", branch):
        raise ValueError(f"Path {path} or branch {branch} already exists.")
    require_clean(root)
    if card not in state["cards"]:
        phase.start(card)
        state = phase.here()
        git(root, "add", "-A", "--", str(phase.project.board(state["module"])))
        git(root, "commit", "-q", "-m", f"Start {card} for parallel work", "--",
            str(phase.project.board(state["module"])))
    if find_card(phase.project, card)[1] not in phase.project.workflow["active"]:
        raise ValueError(f"{card} must be active.")
    require_clean(root)
    # Installed kits also run in projects without a tracked ignore rule.
    if subprocess.run(["git", "check-ignore", "-q", ".worktrees/"], cwd=root).returncode == 1:
        exclude = common_directory(root) / "info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        with exclude.open("a", encoding="utf-8") as stream:
            stream.write("\n/.worktrees/\n")
    git(root, "check-ignore", "-q", ".worktrees/")
    base = git(root, "rev-parse", "HEAD")
    state["owner"] = str(root)
    state.setdefault("worktrees", {})[card] = dict(branch=branch, path=str(path), base=base, verified=None)
    state["verified"] = None
    phase.save(state)
    # A failed checkout must still block publication until recovered or cancelled.
    git(root, "worktree", "add", "-q", "-b", branch, str(path), base)
    print(f"{card} | {branch} | {path}")
    return 0


def pending(project, state):
    for card, entry in state.get("worktrees", {}).items():
        stage = find_card(project, card)[1]
        if entry.get("integrated"):
            if not is_ancestor(project.root, entry["integrated"], "HEAD"):
                raise ValueError(f"Restore the integration of {card} before continuing.")
        elif stage not in project.frozen - {project.workflow["completed"]}:
            yield card


def check_scope(project, state, entry, head):
    root = project.root
    base = git(root, "merge-base", "refs/heads/" + state["branch"], head)
    if head == base or not is_ancestor(root, entry["base"], base):
        raise ValueError("Commit the Card work on top of its release base.")
    if git(root, "rev-list", "--merges", f"{base}..{head}"):
        raise ValueError("Keep Card work linear. Rebase onto the release to resolve conflicts.")
    if git(root, "diff", "--name-only", base, head, "--",
           *records(root), str(settings_path(root))):
        raise ValueError("Only the release may change Cards, journal or settings.")


def integrate(phase, card):
    state = phase.here()
    if card not in list(pending(phase.project, state)):
        raise ValueError(f"No pending worktree for {card}.")
    entry = state["worktrees"][card]
    root = checkout(entry)
    require_clean(phase.root)
    require_clean(root)
    head = git(root, "rev-parse", "HEAD")
    if head != entry["verified"]:
        raise ValueError(f"Run check in {root} for the current revision.")
    state["verified"] = None
    phase.save(state)
    if not is_ancestor(phase.root, head, "HEAD"):
        check_scope(phase.project, state, entry, head)
        try:
            git(phase.root, "merge", "--no-ff", "-m", f"Integrate {card}", head)
        except subprocess.CalledProcessError:
            if (Path(git(phase.root, "rev-parse", "--absolute-git-dir")) / "MERGE_HEAD").exists():
                git(phase.root, "merge", "--abort")
            raise ValueError(f"Merge failed. Reconcile {card} in its worktree and run check again.") from None
    entry["integrated"] = head
    phase.save(state)
    print(f"Integrated {card} at {head}.")
    return 0
