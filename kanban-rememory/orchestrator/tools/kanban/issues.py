"""GitHub issue intake, reserved across clones by a unique repository label."""

import json
import re
import subprocess
import sys
from textwrap import indent

from . import board
from .markdown import card_id
from .project import git


def repository(root):
    url = git(root, "remote", "get-url", "origin")
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                         r"([\w.-]+/[\w.-]+?)(?:\.git)?/?", url)
    if not match:
        raise ValueError("Issue intake requires a github.com origin (SSH or HTTPS).")
    return match[1]


def api(root, repo, method, path, **fields):
    command = ["gh", "api", "--hostname", "github.com", "-X", method, f"repos/{repo}/{path}"]
    if fields:
        command += ["--input", "-"]
    result = subprocess.run(command, cwd=root, input=json.dumps(fields), text=True, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"GitHub {method} {path} failed.")
    if method == "GET":
        return json.loads(result.stdout)


def backlog(root):
    """Read open issues oldest first. GitHub counts pull requests in each page."""
    try:
        repo = repository(root)
        page = 1
        while True:
            path = f"issues?state=open&sort=created&direction=asc&per_page=100&page={page}"
            rows = api(root, repo, "GET", path)
            for row in rows:
                if "pull_request" in row:
                    continue
                number = row["number"]
                reserved = any(label["name"] == f"kr-reserved-{number}" for label in row["labels"])
                title = "".join(c if c.isprintable() else " " for c in row["title"])
                yield f"#{number} | {title}", reserved
            if len(rows) < 100:
                return
            page += 1
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise ValueError(f"GitHub backlog unavailable. Check origin and gh access: {error}") from error


def release(root, repo, number, *, strict=False):
    try:
        api(root, repo, "DELETE", f"labels/kr-reserved-{number}")
    except (OSError, ValueError) as error:
        if strict:
            if "HTTP 404" in str(error):
                return
            raise
        print(f"Remove label kr-reserved-{number} in {repo} manually: {error}", file=sys.stderr)


def start(phase, number, module, mode, part, other_boards):
    if phase.project.backlog != "github" or number < 1:
        raise ValueError('Use a positive issue number with "backlog": "github".')
    root = phase.root
    phase.project.board(module)
    if phase.state() is None and not mode:
        raise ValueError("Choose --main or --release before reserving an issue.")
    repo = repository(root)
    label = f"kr-reserved-{number}"
    endpoint = f"issues/{number}"
    try:
        api(root, repo, "POST", "labels", name=label, color="d4c5f9", description=f"KR reservation for issue #{number}")
    except ValueError as error:
        if "422" in str(error) or "already_exists" in str(error):
            raise ValueError(f"Cannot reserve {repo}#{number}. Check existing reservation {label}.") from error
        raise
    path = None
    try:
        issue = api(root, repo, "GET", endpoint)
        if "pull_request" in issue or issue.get("state") != "open":
            raise ValueError(f"Expected an open issue at {repo}#{number}.")
        api(root, repo, "POST", endpoint + "/labels", labels=[label])
        # Keep external Markdown out of KR's history and local link validation.
        snapshot = indent(issue.get("body") or "", "> ")
        body = (f"GitHub [#{number}](https://github.com/{repo}/issues/{number})\n\n"
                f"````markdown\n{snapshot}\n````\n\n## History")
        path = board.new(phase.project, issue["title"], module, body, other_boards)
        return phase.start(card_id(path), mode, part, issue=(repo, number))
    except Exception:
        if path:
            path.unlink(missing_ok=True)
        release(root, repo, number)
        raise


def finish(root, repo, number, card, tag):
    endpoint = f"issues/{number}"
    if api(root, repo, "GET", endpoint)["state"] == "open":
        message = f"{card} delivered in {tag}."
        comments = api(root, repo, "GET", endpoint + "/comments?per_page=100")
        if not any(comment["body"] == message for comment in comments):
            api(root, repo, "POST", endpoint + "/comments", body=message)
        api(root, repo, "PATCH", endpoint, state="closed", state_reason="completed")
    release(root, repo, number, strict=True)
