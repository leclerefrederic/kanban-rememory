"""One release per checkout, one approval per phase."""

from datetime import datetime
from hashlib import sha256
import json
import re
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

from . import issues, worktrees
from .board import add_history, card_blocker, cards, find_card, local, move
from .markdown import card_id
from .project import CONFIG, parse_settings, bump, settings_path, common_directory, git, load_project
from .worktrees import records, require_clean, is_ancestor
from .report import report
from .validation import validate


NO_ACTION = {"en": "No action required.", "fr": "Aucune action requise."}


def origin_main(root):
    try:
        git(root, "fetch", "--quiet", "origin", "main")
    except subprocess.CalledProcessError:
        raise ValueError("Could not fetch origin/main: check and publish compare with it.") from None
    return git(root, "rev-parse", "refs/remotes/origin/main")


def post_publish(root, command, verified, head, tag, delivered):
    if not command:
        return
    env = dict(KR_SHA=head, KR_VERSION=tag[1:], KR_CARDS=json.dumps(delivered))
    try:
        index = 0 if command[0].startswith("./") else 1
        script = root / command[index]
        if script.resolve() != script or not script.is_file():
            raise ValueError("Expected a regular project script without symlinks.")
        approved = subprocess.check_output(["git", "show", f"{verified}:{script.relative_to(root)}"], cwd=root)
        if script.read_bytes() != approved:
            raise ValueError("The script differs from the approved revision.")
        subprocess.run(command, cwd=root, env={**os.environ, **env}, check=True)
        return True
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Published {tag}. post_publish failed: {error}. Retry the script only with {env}", file=sys.stderr)


class Phase:
    def __init__(self, project):
        self.project = project
        self.root = project.root
        self.common = common_directory(self.root)
        identity = next((os.environ[key].strip() for key in
                         ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "KR_SESSION_ID")
                         if os.environ.get(key, "").strip()), None)
        self.session = sha256(identity.encode()).hexdigest()[:24] if identity else None
        self.lock = self.common / "kanban-rememory/phase.lock"

    @property
    def cancelled(self):
        """Terminal stages besides completion: their phase Cards are skipped at closure."""
        return self.project.frozen - {self.project.workflow["completed"]}

    def phases(self):
        for path in sorted(self.lock.parent.glob("phase*.json")):
            state = json.loads(path.read_text(encoding="utf-8"))
            if "owner" not in state:  # single-phase state from earlier kits
                state["owner"] = str(self.checkouts().get(state["branch"], self.common.parent))
            yield path, state

    def checkouts(self):
        result = {}
        for field in git(self.root, "worktree", "list", "--porcelain", "-z").split("\0"):
            if field.startswith("worktree "):
                root = Path(field[9:])
            elif field.startswith("branch refs/heads/"):
                result[field.removeprefix("branch refs/heads/")] = root
        return result

    def state(self):
        for path, state in self.phases():
            if state["owner"] == str(self.root) or any(
                    e["path"] == str(self.root) for e in state.get("worktrees", {}).values()):
                self.file = path
                return state
        return None

    @staticmethod
    def generation(state):
        return f"{state['cards'][0]}-{len(state.get('transfers', []))}"

    def owns(self, state):
        return bool(self.session and self.session == state.get("session"))

    def transfer(self, expected, to, approval):
        state = self.here(recover=approval is not None)
        if expected != self.generation(state):
            raise ValueError("Phase ownership changed. Run show again.")
        if approval is not None:
            if not approval.strip() or len(approval.splitlines()) != 1:
                raise ValueError("Give explicit user approval for recovery.")
            to = self.session
        if not to or not re.fullmatch("[0-9a-f]{24}", to) or to == state.get("session"):
            raise ValueError("Use a different session fingerprint from show. Set KR_SESSION_ID if unidentified.")
        state.setdefault("transfers", []).append({
            "at": self.project.now().isoformat(timespec="seconds"), "from": state.get("session"),
            "to": to, "recovery_approval": approval})
        state["session"] = to
        state.pop("check_id", None)
        self.save(state)
        print(f"Transferred {state['branch']} to {to}.")
        return 0

    def overview(self):
        print(f"Current session: {self.session or 'unknown (set KR_SESSION_ID)'}")
        for pending in sorted(self.lock.parent.glob("production-v*.json")):
            print(f"Awaiting production confirmation: {pending.stem.removeprefix('production-')}")
        for _, state in self.phases():
            root = Path(state["owner"])
            print(f"{state['branch']} | {state['module']} | {root} | {', '.join(state['cards'])}")
            status = "yours" if self.owns(state) else "occupied — stop and request transfer"
            print(f"Session: {state.get('session') or 'unknown'} | {status} | transfer {self.generation(state)}")
            try:
                project = load_project(root)
                if git(root, "branch", "--show-current") != state["branch"]:
                    raise ValueError(f"Restore {state['branch']} in {root}.")
                active = sum(len(cards(project, stage, state["module"])) for stage in project.workflow["active"])
                status = state["verified"] or "no"
                if delivery := state.get("delivery"):
                    print(f"  Approved: {status} | {delivery['tag']} | targets: {', '.join(delivery['targets']) or 'Git'}")
                elif status != "no" and (git(root, "rev-parse", "HEAD") != status or
                                       not is_ancestor(root, "refs/heads/main", status) or
                                       worktrees.dirty(root)):
                    status = "stale"
                print(f"  WIP: {active}/{project.workflow['wip_limit']} | verified: {status}")
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                print(f"  Unavailable: {error}")

    def save(self, state):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(state, indent=2) + "\n"
        descriptor, pending = tempfile.mkstemp(dir=self.file.parent, prefix=".phase-")
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(pending, self.file)

    def branch(self):
        try:
            return git(self.root, "symbolic-ref", "--quiet", "--short", "HEAD")
        except subprocess.CalledProcessError:
            raise ValueError("Check out the phase branch: HEAD is detached.") from None

    def here(self, *, recover=False):
        """The active phase, provided HEAD is on its branch."""
        state = self.state()
        if state is None:
            raise ValueError("No phase here. Run show and use its release directory, or start a phase.")
        if state["branch"] != self.branch() or state["owner"] != str(self.root):
            raise ValueError(f"The active phase runs on {state['branch']}: switch to it to change the records.")
        if not recover and not self.owns(state):
            raise ValueError("Phase occupied. Stop and request transfer. Run show for session details.")
        return state

    def next_action(self):
        """What the active phase waits for, or None without a phase."""
        state = self.state()
        if state is None:
            return None
        if state["branch"] != self.branch() or state["owner"] != str(self.root):
            return f"switch to {state['branch']}"
        if not self.owns(state):
            return "stop and request transfer"
        if delivery := state.get("delivery"):
            missing = [t for t in delivery["targets"] if t not in delivery["evidence"]]
            if missing and delivery.get("published"):
                return f"verify {delivery['tag']} delivery on " + ", ".join(missing)
            return "resume publish with the recorded approval"
        for stage in self.project.workflow["active"]:
            for path in cards(self.project, stage):
                card = card_id(path)
                if card not in state["cards"]:
                    return f"reconcile {card} active outside this phase"
                if card not in state.get("worktrees", {}) and (blocker := card_blocker(path)):
                    return f"resolve {card} blocker: {blocker}"
        if worktrees.dirty(self.root):
            return "commit the changes after review and any required approval"
        waiting = list(worktrees.pending(self.project, state))
        if waiting:
            return "wait for " + ", ".join(waiting) + " before the phase check"
        if not is_ancestor(self.root, "refs/heads/main", "HEAD"):
            return "merge local main, then run check"
        if (git(self.root, "branch", "-r", "--list", "origin/main") and
                not is_ancestor(self.root, "refs/remotes/origin/main", "HEAD")):
            return "merge origin/main, then run check"
        if state["verified"] == git(self.root, "rev-parse", "HEAD"):
            return "ask for approval, then publish"
        if state["verified"] and git(self.root, "log", "-1", "--format=%s").endswith(" with recorded merge approval"):
            return "review the closing commit and verify publication before continuing"
        return "run check"

    def guard_write(self):
        """Allow backlog intake on main even when releases are open."""
        if self.state() is not None:
            self.here()
        elif self.branch() != "main" and any(self.phases()):
            raise ValueError("Use main for the backlog or run show for the release directory.")

    def guard_owner(self, task_id):
        for _, other in self.phases():
            if task_id in other["cards"] and other["owner"] != str(self.root):
                raise ValueError(f"{task_id} belongs to {other['branch']} in {other['owner']}.")
        if self.branch() != "main":
            for name in git(self.root, "ls-tree", "-rz", "--name-only", "refs/heads/main",
                            "--", f"{self.project.directory}/modules").split("\0"):
                path = Path(name)
                if card_id(path) == task_id and path.parent.name in self.project.frozen:
                    raise ValueError(f"{task_id} is closed on main. Merge main first.")

    def guard_move(self, task_id, stage, destination):
        active = self.project.workflow["active"]
        if destination in active and stage not in active:
            raise ValueError(f"Begin a Card with: start {task_id}.")
        self.guard_write()
        self.guard_owner(task_id)
        state = self.state()
        entry = state and state.get("worktrees", {}).get(task_id)
        if entry and (entry.get("integrated") or destination == self.project.workflow["completed"]):
            raise ValueError("Only publish completes an integrated Card.")
        if (stage in active or destination in active) and (state is None or task_id not in state["cards"]):
            raise ValueError(f"{task_id} is not in the active phase.")

    def start(self, task_id, mode=None, part="patch", issue=None):
        """Open the phase with its first Card, or add the next Card, and move it to the first active stage.

        The first Card chooses where the phase works: on main, or on a release branch that is tagged when published.
        """
        module, _, _ = find_card(self.project, task_id)
        previous = self.state()
        self.guard_owner(task_id)
        if previous is None:
            if mode is None:
                raise ValueError("Choose where to work: --main, --release on a dedicated branch, or run show for open phases.")
            branch = self.branch()
            if (branch == "main") != (mode == "main"):
                raise ValueError("Work on main with --main from main; start a release on a dedicated branch.")
            for _, other in self.phases():
                if mode == "main" or other["branch"] in ("main", branch):
                    raise ValueError(f"Finish {other['branch']} first. Concurrent phases need separate release branches.")
            if any(cards(self.project, stage) for stage in self.project.workflow["active"]):
                raise ValueError("This checkout already contains active Cards. Start the release from main.")
            self.file = self.lock.with_name(f"phase-{task_id}.json")
            state = {"owner": str(self.root), "module": module, "cards": [task_id], "branch": branch, "mode": mode,
                     "bump": part, "session": self.session,
                     "started": self.project.now().isoformat(timespec="seconds"), "verified": None}
        else:
            if mode is not None:
                raise ValueError("The phase is already open: --main and --release only start a phase.")
            self.here()
            if module != previous["module"]:
                raise ValueError(f"The phase delivers {previous['module']} Cards; {task_id} belongs to {module}.")
            state = {**previous, "cards": [*previous["cards"], task_id]} if task_id not in previous["cards"] else previous
        if issue:
            state["issues"] = {**state.get("issues", {}), task_id: issue}
        self.save(state)
        try:
            move(self.project, task_id, self.project.workflow["active"][0], lambda *_: None)
        except (OSError, ValueError):
            if previous is None:
                self.file.unlink()
            else:
                self.save(previous)
            raise
        return 0

    def target(self):
        state = self.state()
        if state and self.branch() != state["branch"]:
            for card, entry in state.get("worktrees", {}).items():
                if entry["path"] == str(self.root) and entry["branch"] == self.branch():
                    project = load_project(Path(state["owner"]))
                    if card not in list(worktrees.pending(project, state)):
                        raise ValueError(f"{card} is no longer pending.")
                    return state, entry
        state = self.here()
        waiting = list(worktrees.pending(self.project, state))
        if waiting:
            raise ValueError("Integrate or cancel " + ", ".join(waiting))
        return state, state

    def check(self, commands):
        """Keep tests outside the lock. Re-read shared state before recording the result."""
        with worktrees.locked(self.lock):
            state, target = self.target()
            if state.get("delivery"):
                raise ValueError("Delivery is in progress. Resume publish for the approved revision.")
            token = target["check_id"] = uuid4().hex
            target["verified"] = None
            self.save(state)
            require_clean(self.root)
            head = git(self.root, "rev-parse", "HEAD")
            branch = self.branch()
            if target is not state:
                worktrees.check_scope(self.project, state, target, head)
            else:
                for stage in self.project.workflow["active"]:
                    for path in cards(self.project, stage):
                        if card_id(path) not in state["cards"]:
                            raise ValueError(f"{card_id(path)} is active outside this phase. Reconcile the board.")
        if target is state and not is_ancestor(self.root, origin_main(self.root), head):
            raise ValueError("Merge origin/main into the phase branch, then check again.")
        if target is state and not is_ancestor(self.root, "refs/heads/main", head):
            raise ValueError("Merge local main into the phase branch, then check again.")
        if validate(self.project):
            return 1
        workflows = sorted(path.name for path in (self.root / ".github/workflows").glob("*.y*ml"))
        print(f"CI workflows: {', '.join(workflows) or 'none'}", flush=True)
        for command in commands:
            print(f"$ {' '.join(command)}", flush=True)
            code = subprocess.call(command, cwd=self.root)
            if code:
                return code
        with worktrees.locked(self.lock):
            state, target = self.target()
            require_clean(self.root)
            if self.branch() != branch or git(self.root, "rev-parse", "HEAD") != head:
                raise ValueError("HEAD changed during the check.")
            if target is state and not is_ancestor(self.root, "refs/heads/main", head):
                raise ValueError("Local main moved during check. Merge main and check again.")
            if target.pop("check_id", None) != token:
                raise ValueError("A newer check superseded this one.")
            target["verified"] = head
            self.save(state)
        print(f"Verified revision: {head}")
        return 0

    def close(self, state, head, summary, approval):
        """Complete the phase Cards, write the approval on each and the journal milestone; return the closed IDs."""
        workflow = self.project.workflow
        completed = workflow["completed"]
        found = [(card, *find_card(self.project, card)[1:]) for card in state["cards"]]
        live = [(card, stage, path) for card, stage, path in found if stage not in self.cancelled]
        for card, stage, path in live:
            if stage != completed and completed not in workflow["transitions"].get(stage, []):
                raise ValueError(f"{card} cannot move from {stage} to {completed}.")
        now = self.project.now()
        paths = []
        for card, stage, path in live:
            if stage != completed:
                path = move(self.project, card, completed, lambda *_: None)
            add_history(path, f"{now.isoformat(timespec='seconds')} — Merge approved for the verified "
                              f"candidate `{head}`: “{approval}”.")
            paths.append((card, path))
        paths = paths or [(card, path) for card, _, path in found]  # every Card cancelled: link the first
        texts = [(card, path.read_text(encoding="utf-8")) for card, path in paths]
        performance = report(datetime.fromisoformat(state["started"]), now, texts, workflow["active"], completed,
                             {self.root, self.common.parent})
        journal = local(self.project.journal)
        listed = f"Phase Cards: {', '.join(state['cards'])}.\n\n" if len(state["cards"]) > 1 else ""
        link = Path(os.path.relpath(paths[0][1], journal)).as_posix()
        entry = (f"## {state['module']}/{state['cards'][0]}\n\n{summary}\n\n{listed}{performance}\n\n"
                 f"Verified revision: `{head}`. [Card](<{link}>).")
        day = journal / f"{now.date().isoformat()}.md"
        current = day.read_text(encoding="utf-8") if day.exists() else f"# {now.date()} ({workflow['timezone']})\n"
        title, _, rest = current.partition("\n")
        day.write_text(f"{title}\n\n{entry}\n\n{rest.strip()}".rstrip() + "\n", encoding="utf-8")
        return [card for card, _ in paths]

    def write_version(self, version):
        path = self.root / settings_path(self.root)
        data = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**data, "version": version}, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")

    def confirm_production(self, tag, approval, evidence, target=None):
        if target is not None:
            delivery = self.here().get("delivery", {})
            if (not delivery.get("published") or delivery["tag"] != tag or target not in delivery["targets"]
                    or (target == "post_publish" and not delivery.get("hook_started"))):
                raise ValueError("Expected a published tag and target from the approved phase.")
            if not evidence.strip() or len(evidence.splitlines()) != 1:
                raise ValueError("Provide evidence of completed deployment.")
            return self.publish(proof=(target, evidence))
        if not approval or not all(text.strip() and len(text.splitlines()) == 1 for text in (approval, evidence)):
            raise ValueError("Provide production approval and evidence of completed deployment.")
        self.file = self.lock.parent / f"production-{tag}.json"
        if self.file not in self.lock.parent.glob("production-v*.json"):
            raise ValueError("No pending production delivery for this tag in this clone.")
        pending = json.loads(self.file.read_text(encoding="utf-8"))
        ref = f"refs/tags/{tag}"
        if git(self.root, "ls-remote", "--refs", "origin", ref) != f"{pending['head']}\t{ref}":
            raise ValueError("The published tag differs from the pending delivery.")
        pending.update(approval=approval, evidence=evidence)
        self.save(pending)
        for card, (repo, number) in list(pending["issues"].items()):
            if issues.repository(self.root) != repo:
                raise ValueError("The repository differs from the published project.")
            issues.finish(self.root, repo, number, card, tag)
            del pending["issues"][card]
            self.save(pending)
        self.file.rename(self.lock.parent / f"confirmed-{tag}.json")
        print(f"Production confirmed for {tag}.")

    def push_version(self, head, tag, upstream):
        known = subprocess.run(["git", "rev-parse", "--quiet", "--verify", f"refs/tags/{tag}^{{commit}}"], cwd=self.root,
                               capture_output=True, text=True).stdout.strip()  # the closing commit's version names the publication
        if known and known != head:
            raise ValueError(f"Tag {tag} already marks another revision: fix version in kanban-rememory.json.")
        ref = f"refs/tags/{tag}"
        remote = git(self.root, "ls-remote", "--refs", "origin", ref)
        if remote and remote.split()[0] != head:
            raise ValueError(f"Remote tag {tag} already marks another revision.")
        if upstream != head or not remote:
            git(self.root, "push", "--quiet", "--atomic", "origin", "HEAD:refs/heads/main", f"HEAD:{ref}")
            if origin_main(self.root) != head or git(self.root, "ls-remote", "--refs", "origin", ref) != f"{head}\t{ref}":
                raise ValueError(f"Could not confirm origin/main and {tag}.")
        if not known:
            git(self.root, "tag", tag, head)

    def deliver(self, state, main, upstream, proof):
        """Publish the version first. Only the later records commit may close delivered Cards."""
        delivery = state["delivery"]
        head, tag = delivery["head"], delivery["tag"]
        ref = f"refs/tags/{tag}"
        if not delivery.get("published"):
            self.push_version(head, tag, upstream)
            delivery["published"] = True
            self.save(state)
        elif upstream != head or git(self.root, "ls-remote", "--refs", "origin", ref) != f"{head}\t{ref}":
            raise ValueError(f"Check origin/main and {tag} before resuming delivery.")
        evidence = delivery["evidence"]
        if proof:
            evidence.setdefault(*proof)
            self.save(state)
        if self.project.post_publish and "post_publish" not in evidence:
            if delivery.get("hook_started"):
                raise ValueError(f"Verify post_publish for {tag}, then confirm-production with --target post_publish.")
            if main and main != self.root:
                git(main, "merge", "--quiet", "--ff-only", head)
            delivery["hook_started"] = True
            self.save(state)
            live = [c for c in state["cards"] if find_card(self.project, c)[1] not in self.cancelled]
            if not post_publish(main or self.root, self.project.post_publish, state["verified"], head, tag, live):
                return False
            evidence["post_publish"] = "exit 0"
            self.save(state)
        missing = [target for target in delivery["targets"] if target not in evidence]
        if missing:
            print(f"Awaiting delivery evidence for {tag}: {', '.join(missing)}")
            return False
        return True

    def publish(self, summary=None, approval=None, notify=None, language="en", revision=None, targets=None, proof=None):
        """Close the verified Cards, commit, push to origin/main, return to an up-to-date main and end the phase."""
        if any(text is not None and (not text.strip() or "\n" in text or "\r" in text) for text in (summary, approval)):
            raise ValueError("Give --summary and --approval as nonempty single lines.")
        state = self.here()
        delivery = state.get("delivery")
        if delivery:
            if (targets is not None and targets != delivery["external"]) or (revision and revision != state["verified"]):
                raise ValueError("The approved revision and targets cannot change during delivery.")
            summary, approval = delivery["summary"], delivery["approval"]
            notify, language = delivery["notify"], delivery["language"]
        from notifications import active_services
        alerting = bool(notify or active_services(self.project))
        if alerting and not summary:
            raise ValueError("The delivery alert needs --summary: it is the text of the alert.")
        require_clean(self.root)
        waiting = list(worktrees.pending(self.project, state))
        if waiting:
            raise ValueError("Integrate or cancel " + ", ".join(waiting))
        head, verified = git(self.root, "rev-parse", "HEAD"), state["verified"]
        if not verified or not is_ancestor(self.root, verified, head):
            raise ValueError(f"HEAD {head} is not verified: run check, then ask for approval of that revision.")
        upstream = origin_main(self.root)
        if not is_ancestor(self.root, upstream, head):
            raise ValueError("origin/main moved: merge it, check again and ask for a new approval.")
        main = self.checkouts().get("main")
        if not is_ancestor(self.root, "refs/heads/main", head):
            raise ValueError("Local main moved: merge it, check again and ask for a new approval.")
        if main and main != self.root:
            require_clean(main)
        if delivery and head != delivery.get("closing", delivery["head"]):
            raise ValueError("The checkout differs from the approved delivery.")
        if head == verified:
            if (revision or sum(1 for _ in self.phases()) > 1) and revision != verified:
                raise ValueError(f"Approval for {state['branch']} requires --revision {verified}.")
            if not summary or not approval:
                raise ValueError("Give --summary and --approval to close the verified revision.")
            version = bump(self.project.version, state.get("bump", "patch"))
            ref = f"refs/tags/v{version}"
            if git(self.root, "ls-remote", "--refs", "origin", ref):
                raise ValueError(f"Remote tag v{version} already exists. Resolve the version conflict before publishing.")
            if git(self.root, "tag", "--list", f"v{version}"):
                raise ValueError(f"Local tag v{version} already exists. Resolve the version conflict before publishing.")
            if targets or self.project.post_publish or state.get("issues"):
                targets = targets or []
                if any(not t.strip() or t == "post_publish" or not t.isprintable() for t in targets):
                    raise ValueError("Use nonempty external target names other than post_publish.")
                self.write_version(version)
                git(self.root, "commit", "-qm", f"Publish v{version} for approved delivery", "--", str(settings_path(self.root)))
                head = git(self.root, "rev-parse", "HEAD")
                delivery = state["delivery"] = dict(head=head, tag=f"v{version}", approval=approval, summary=summary,
                    notify=notify, language=language, external=targets, evidence={},
                    targets=targets + (["post_publish"] if self.project.post_publish else []))
                self.save(state)
        if delivery and not delivery.get("closing"):
            expected = json.loads(git(self.root, "show", f"{verified}:{CONFIG}"))
            expected["version"] = delivery["tag"][1:]
            if (git(self.root, "diff", "--name-only", verified, head) != settings_path(self.root).as_posix()
                    or json.loads(git(self.root, "show", f"{head}:{CONFIG}")) != expected):
                raise ValueError("Only the release version may change before delivery.")
            if not self.deliver(state, main, upstream, proof):
                return 1 if self.project.post_publish and "post_publish" not in delivery["evidence"] else 0
            require_clean(self.root)
            if git(self.root, "rev-parse", "HEAD") != delivery["head"]:
                raise ValueError("HEAD changed during delivery.")
        if head == verified or (delivery and not delivery.get("closing")):
            closed = self.close(state, verified, summary, approval)
            if not delivery:
                self.write_version(version)
            git(self.root, "add", "--all", "--", *records(self.root), settings_path(self.root).as_posix())
            # The closing commit keeps the authorship trailers of the verified candidate.
            trailers = git(self.root, "log", "-1", "--format=%(trailers:key=Co-Authored-By)", verified)
            git(self.root, "commit", "--quiet", "-m",
                f"Close {', '.join(closed)} with recorded merge approval" + (f"\n\n{trailers}" if trailers else ""))
            head = git(self.root, "rev-parse", "HEAD")
            if delivery:
                delivery["closing"] = head
                self.save(state)
        allowed = records(self.root) + (settings_path(self.root).as_posix(),)
        outside = [path for path in git(self.root, "diff", "--name-only", verified, head).splitlines()
                   if not path.startswith(allowed)]
        if outside:
            raise ValueError(f"The closing commit may change only Cards and the journal: {', '.join(outside)}.")
        approved = parse_settings(self.root, git(self.root, "show", f"{verified}:{CONFIG}").encode())
        if approved.post_publish != self.project.post_publish:
            raise ValueError("post_publish differs from the approved revision.")
        delivered = []
        marker = f"candidate `{verified}`"
        for card in state["cards"]:
            _, stage, path = find_card(self.project, card)
            if stage not in self.cancelled:
                delivered.append(card)
            if stage not in self.cancelled and (stage != self.project.workflow["completed"]
                                                or marker not in path.read_text(encoding="utf-8")):
                raise ValueError(f"{card} lacks its closure: reset to the verified revision and publish again.")
        if not any(f"Verified revision: `{verified}`" in day.read_text(encoding="utf-8")
                   for day in self.project.journal.glob("*.md")):
            raise ValueError("The closing commit lacks the journal milestone.")
        if validate(self.project):
            raise ValueError("Fix the findings, amend the closing commit, then publish again.")
        tag = f"v{load_project(self.root).version}"
        if delivery:
            ref = f"refs/tags/{tag}"
            if git(self.root, "ls-remote", "--refs", "origin", ref) != f"{delivery['head']}\t{ref}":
                raise ValueError("The published tag differs from the approved delivery.")
            if origin_main(self.root) != head:
                git(self.root, "push", "--quiet", "origin", "HEAD:refs/heads/main")
                if origin_main(self.root) != head:
                    raise ValueError("Could not confirm delivery records on origin/main.")
        else:
            self.push_version(head, tag, upstream)
        for card, (repo, number) in list(state.get("issues", {}).items()):
            if issues.repository(self.root) != repo:
                raise ValueError("The repository differs from the published project.")
            if card in delivered:
                issues.finish(self.root, repo, number, card, tag)
            else:
                issues.release(self.root, repo, number, strict=True)
            del state["issues"][card]
            self.save(state)
        if delivery:
            self.file.with_name(f"confirmed-{tag}.json").write_text(json.dumps(
                dict(delivery, verified=verified, cards=delivered), indent=2), encoding="utf-8")
        worktrees.remove_completed(self.root, state)
        if state["branch"] != "main":
            if main is None:
                git(self.root, "switch", "--quiet", "main")
                main = self.root
            git(main, "merge", "--quiet", "--ff-only", head)

        published = delivery["head"] if delivery else head
        print(f"Published {published} on origin/main as {tag}"
              + "; main is up to date and the phase is over.")
        if alerting:
            alert = subprocess.run(
                [sys.executable, str(self.root / "kanban-rememory/orchestrator/tools/notifications.py"), "completed", "--card",
                 state["cards"][0], "--id", "delivery", "--text", summary, "--next-action", NO_ACTION[language],
                 "--chat-name", notify or self.project.name, "--language", language, "--send"],
                cwd=self.root, capture_output=True, text=True)
            print((alert.stdout + alert.stderr).strip())
        phase_file = self.file
        if state.get("transfers"):
            self.file = self.lock.parent / f"transfers-{tag}.json"
            self.save(state["transfers"])
        phase_file.unlink()
        print("Session auto-archive: " + ("enabled" if self.project.workflow.get("auto_archive", True) else "disabled"))
        if state["branch"] != "main":
            try:
                if main != self.root:
                    require_clean(self.root)
                    if git(self.root, "rev-parse", "HEAD") != head:
                        raise ValueError("the release revision changed")
                    if (self.root / ".git").is_file() and not git(
                            self.root, "ls-files", "--others", "--ignored", "--exclude-standard",
                            "--", ":(exclude,glob)**/__pycache__/**"):
                        git(main, "worktree", "remove", str(self.root))
                    else:
                        git(self.root, "switch", "--quiet", "--detach", head)
                        print(f"Kept release checkout at {self.root}.")
                git(main, "branch", "--quiet", "--delete", state["branch"])
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                print(f"Kept release checkout or branch at {self.root}: {error}")
        return 0
