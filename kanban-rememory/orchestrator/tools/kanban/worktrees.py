"""Local Card checkouts. Only the release checkout changes the board or merges."""

from contextlib import contextmanager
import os
from pathlib import Path
import subprocess

from .board import find_card
from .project import git, load_project, settings_path, modules_path, journal_path


def records(root):
    return (f"{modules_path(root).as_posix()}/", f"{journal_path(root).as_posix()}/")


def is_ancestor(root, ancestor, revision):
    result = subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, revision], cwd=root)
    if result.returncode not in (0, 1):
        result.check_returncode()
    return result.returncode == 0


def require_clean(root):
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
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


def describe(state):
    project = load_project(Path(state["owner"]))
    for card, entry in state["worktrees"].items():
        if find_card(project, card)[1] in project.frozen - {project.workflow["completed"]}:
            status = "cancelled"
        elif entry.get("integrated"):
            status = "integrated " + entry["integrated"]
        else:
            try:
                root = checkout(entry)
                head = git(root, "rev-parse", "HEAD")
                status = "verified" if entry["verified"] == head else "unchecked"
                if git(root, "status", "--porcelain"):
                    status = "dirty"
                status += " " + head
            except (OSError, ValueError, subprocess.CalledProcessError):
                status = "missing or wrong branch"
        print(f"  {card} | {entry['branch']} | {status} | {entry['path']}")
    return project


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
    path = root.with_name(f"{root.name}-card-{number}")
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
