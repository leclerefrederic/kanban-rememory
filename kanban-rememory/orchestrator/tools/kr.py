"""Kanban Rememory: the module boards and concurrent release phases."""

import argparse
from pathlib import Path
import re
import subprocess
import sys

from kanban import board, issues, worktrees
from kanban.markdown import card_id
from kanban.phase import Phase
from kanban.project import git, load_project
from kanban.validation import validate

ROOT = Path(__file__).resolve().parents[3]


def card(value):
    value = value.upper()
    if not re.fullmatch(r"CARD-[0-9]{8}", value):
        raise argparse.ArgumentTypeError("expected a Card ID such as CARD-00000001")
    return value


def split(argv):
    """Separate the kr arguments from the check commands; each command follows its own --."""
    if "--" not in argv:
        return argv, []
    index = argv.index("--")
    commands = [[]]
    for item in argv[index + 1:]:
        if item == "--":
            commands.append([])
        else:
            commands[-1].append(item)
    return argv[:index], [command for command in commands if command]


def suggest(phase):
    project = phase.project
    if project.backlog == "github":
        for issue, reserved in issues.backlog(project.root):
            if not reserved:
                return issue
    else:
        taken = {task for _, state in phase.phases() for task in state["cards"]}
        for path in board.cards(project, project.workflow["stages"][0]):
            if card_id(path) not in taken and not board.card_blocker(path):
                return f"{card_id(path)} | {path.relative_to(project.root)}"
    return "no available backlog item"


def doctor(project):
    failed = validate(project)
    for name, args in (("main", ["show-ref", "--verify", "--quiet", "refs/heads/main"]),
                       ("origin/main", ["ls-remote", "--exit-code", "origin", "refs/heads/main"])):
        result = subprocess.run(["git", *args], cwd=project.root, capture_output=True)
        if result.returncode:
            print(f"Cannot read {name}. Check the branch and repository access.")
            failed = 1
        else:
            print(f"{name}: OK")
    if not failed:
        probe = subprocess.run(["git", "push", "--dry-run", "--no-verify", "--atomic", "origin",
                                "HEAD:refs/heads/main"], cwd=project.root, capture_output=True)
        if probe.returncode:
            if any(term in probe.stderr.lower() for term in (b"403", b"denied", b"authentication failed")):
                print("Git push access denied. Check the Git account and its write permissions on origin.")
            else:
                print("Git push dry run failed. Check write access, atomic push support and main history.")
            failed = 1
        else:
            print("Git push dry run: OK (server rules can still reject a real push)")
    if project.backlog == "github":
        next(issues.backlog(project.root), None)
        print("GitHub backlog: readable")
    return failed


def main(argv=None, root=ROOT):
    argv, commands = split(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("show", help="open phases and the current board")
    show.add_argument("--module")
    sub.add_parser("resume", help="read the current phase or suggest the next backlog item")
    transfer = sub.add_parser("transfer", help="hand off the phase or recover it with user approval")
    transfer.add_argument("generation", help="phase and transfer count from show")
    target = transfer.add_mutually_exclusive_group(required=True)
    target.add_argument("--to", help="recipient fingerprint from show")
    target.add_argument("--recover", metavar="APPROVAL", help="user approval to take over here")
    sub.add_parser("doctor", help="check the project, main branches and configured backlog access")
    sub.add_parser("versions", help="the published release tags, newest first, and the current version")
    sub.add_parser("validate", help="check the records and documents of this checkout")
    path = sub.add_parser("path", help="the current file of a Card")
    path.add_argument("card", type=card)
    new = sub.add_parser("new", help="create a backlog Card")
    new.add_argument("title")
    new.add_argument("--module", default="misc")
    new.add_argument("--body", action="store_true", help="read the Card body, below its title, from stdin")
    move = sub.add_parser("move", help="move a Card to another stage")
    move.add_argument("card", type=card)
    move.add_argument("stage")
    start = sub.add_parser("start", help="open the phase with a Card, or add its next Card")
    source = start.add_mutually_exclusive_group(required=True)
    source.add_argument("card", nargs="?", type=card)
    source.add_argument("--issue", type=int, help="reserve and start a GitHub issue by number")
    start.add_argument("--module", help="target module for --issue (default misc)")
    where = start.add_mutually_exclusive_group()
    where.add_argument("--main", action="store_true", help="first Card: deliver directly on main")
    where.add_argument("--release", action="store_true", help="first Card: deliver on a release branch, tagged when published")
    start.add_argument("--bump", choices=("patch", "minor", "major"), help="version step: patch on main, minor in a release")
    sub.add_parser("worktree", help="assign a release Card to a local checkout").add_argument("card", type=card)
    sub.add_parser("integrate", help="merge a verified Card into the release").add_argument("card", type=card)
    check = sub.add_parser("check", help="verify this Card or phase, running each command given after --")
    check.add_argument("card", nargs="?", type=card, help="from the release, check this Card in its worktree")
    publish = sub.add_parser("publish", help="after approval: close the Cards, commit, push to origin/main, end the phase")
    publish.add_argument("--summary", help="one line for the journal and the delivery alert")
    publish.add_argument("--approval", help="the user's approval, quoted")
    publish.add_argument("--revision", help="approved SHA, required for concurrent phases")
    publish.add_argument("--target", action="append", help="external target requiring delivery evidence (repeatable)")
    publish.add_argument("--notify", metavar="CHAT", help="chat to return to in the Remy delivery alert (default: the project name)")
    publish.add_argument("--language", choices=("en", "fr"), default="en", help="language of the alert labels")
    production = sub.add_parser("confirm-production", help="close reserved issues after approved, completed production delivery")
    production.add_argument("tag", help="published tag, e.g. v1.2.3")
    production.add_argument("--target", help="delivered target from the approved phase")
    production.add_argument("--approval", help="production approval for legacy pending tags only")
    production.add_argument("--evidence", required=True, help="confirmation of completed production delivery")
    args = parser.parse_args(argv)
    if commands and args.command != "check":
        parser.error("Only check takes commands after --.")
    try:
        project = load_project(root)
        if args.command == "doctor":
            return doctor(project)
        phase = Phase(project)
        if args.command in ("show", "resume"):
            phase.overview()
            state = phase.state()
            if args.command == "resume" and state and state["owner"] == str(root):
                phase.here()
            if state and state.get("worktrees"):
                project = load_project(Path(state["owner"]))
                worktrees.describe(project, state)
                phase = Phase(project)
            if args.command == "resume":
                if not state:
                    print("Phase: none in this checkout")
                    print(f"Next: {suggest(phase)}")
                    return 0
                print(f"Current phase: {state['branch']} | HEAD: {git(project.root, 'rev-parse', 'HEAD')}")
                print(f"Last verified revision: {state['verified'] or 'unknown'}")
                board.resume(project, state)
                print(f"Next: {phase.next_action()}")
                return 0
            if args.module:
                project.board(args.module)
            board.show(project, args.module, state, phase.next_action())
            if project.backlog == "github" and not args.module:
                try:
                    rows = list(issues.backlog(root))
                except ValueError as error:
                    print(error, file=sys.stderr)
                else:
                    print(f"GitHub backlog: {len(rows)} open")
                    for issue, reserved in rows:
                        print("  " + issue + (" | reserved" if reserved else ""))
            return 0
        if args.command == "versions":
            print(f"Current version: {project.version}")
            print(git(root, "for-each-ref", "--sort=-version:refname", "--format=%(refname:short) | %(creatordate:short) | "
                      "%(contents:subject)", "refs/tags/v*") or "No release tag yet.")
            return 0
        if args.command == "validate":
            return validate(project)
        if args.command == "check":
            if args.card:
                entry = phase.here().get("worktrees", {}).get(args.card)
                if not entry or entry.get("integrated"):
                    raise ValueError(f"No pending worktree for {args.card}.")
                local = Phase(load_project(worktrees.checkout(entry)))
                if local.common != phase.common:
                    raise ValueError(f"Restore the worktree for {args.card} in this repository.")
                phase = local
            return phase.check(commands)
        body = sys.stdin.read() if args.command == "new" and args.body else None
        with worktrees.locked(phase.lock):
            if args.command == "transfer":
                return phase.transfer(args.generation, args.to, args.recover)
            if args.command in ("new", "start", "move", "worktree", "integrate") and (phase.state() or {}).get("delivery"):
                raise ValueError("Delivery is in progress. Resume publish for the approved revision.")
            if args.command == "start":
                if phase.state():
                    phase.here()
                elif not phase.session:
                    raise ValueError("Set a unique KR_SESSION_ID for this session before starting.")
            if args.command == "new" or (args.command == "start" and args.issue is not None):
                roots = set(phase.checkouts().values()) - {root}
                other_boards = (path / project.directory / "modules" for path in roots)
            if args.command == "confirm-production":
                return phase.confirm_production(args.tag, args.approval, args.evidence, args.target)
            if args.command == "worktree":
                return worktrees.create(phase, args.card)
            if args.command == "integrate":
                return worktrees.integrate(phase, args.card)
            if args.command == "path":
                print(board.find_card(project, args.card)[2].relative_to(root))
            elif args.command == "new":
                phase.guard_write()
                board.new(project, args.title, args.module, body, other_boards)
            elif args.command == "move":
                board.move(project, args.card, args.stage, phase.guard_move)
            elif args.command == "start":
                mode = "main" if args.main else "release" if args.release else None
                part = args.bump or ("patch" if args.main else "minor")
                if args.issue is not None:
                    return issues.start(phase, args.issue, args.module or "misc", mode, part, other_boards)
                if args.module:
                    parser.error("--module requires --issue with start.")
                return phase.start(args.card, mode, part)
            else:
                return phase.publish(args.summary, args.approval, args.notify, args.language, args.revision, args.target)
            return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
