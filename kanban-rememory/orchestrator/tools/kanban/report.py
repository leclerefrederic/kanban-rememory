"""Phase performance line: durations from the Card History, token totals from host session logs."""

from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from .markdown import moves

CLAUDE_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
CODEX_FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens")


def minutes(start, end):
    total = round((end - start).total_seconds() / 60)
    return "<1 min" if total < 1 else f"{total} min" if total < 60 else f"{total // 60} h {total % 60:02d} min"


def card_duration(card_text, active, completed):
    """From the first move into an active stage to the move into the completed stage."""
    recorded = moves(card_text)
    began = next((at for at, stage in recorded if stage in active), None)
    done = next((at for at, stage in recorded if stage == completed), None)
    return minutes(began, done) if began and done else None


def lines(path):
    try:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    entry = json.loads(line)
                    if isinstance(entry, dict):
                        yield entry
                except ValueError:
                    continue
    except (OSError, UnicodeError):
        return


def moment(value):
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at if at.tzinfo else None
    except (AttributeError, ValueError):
        return None


def fingerprint(identity):
    return sha256(identity.encode()).hexdigest()[:24]


def valid_usage(usage, fields):
    return (isinstance(usage, dict) and any(key in usage for key in fields)
            and all(type(usage.get(key, 0)) is int and usage.get(key, 0) >= 0 for key in fields))


def claude_events(roots, start, end, reason):
    home = Path(os.environ.get("KR_CLAUDE_HOME", Path.home() / ".claude")) / "projects"
    seen = {}
    for root in roots:
        for log in (home / re.sub(r"[^A-Za-z0-9]", "-", str(root))).glob("*.jsonl"):
            reason["Claude Code"] = "no usage recorded during phase"
            for index, entry in enumerate(lines(log)):
                message, when = entry.get("message"), moment(entry.get("timestamp"))
                if isinstance(message, dict) and valid_usage(message.get("usage"), CLAUDE_FIELDS) and when and start <= when <= end:
                    key = str(message.get("id") or (log.name, entry.get("uuid") or index))
                    seen[key] = when, root, entry.get("sessionId") or log.stem, message.get("model"), message["usage"]
    yield from seen.values()


def codex_events(roots, start, end, reason):
    home = Path(os.environ.get("KR_CODEX_HOME", Path.home() / ".codex")) / "sessions"
    wanted = {str(root): root for root in roots}
    for log in home.glob("*/*/*/rollout-*.jsonl"):
        previous, root, session, model = {}, None, None, None
        for entry in lines(log):
            payload = entry.get("payload")
            if not isinstance(payload, dict):
                continue
            if entry.get("type") == "session_meta":
                root = wanted.get(str(payload.get("cwd")))
                if root is None:
                    break
                session = payload.get("id")
                reason["Codex"] = "no usage recorded during phase"
            if entry.get("type") == "turn_context":
                model = payload.get("model")
            info = payload.get("info")
            if root is None or payload.get("type") != "token_count" or not isinstance(info, dict):
                continue
            usage, when = info.get("total_token_usage"), moment(entry.get("timestamp"))
            if not valid_usage(usage, CODEX_FIELDS) or not when:
                continue
            if start <= when <= end:
                delta = {key: usage[key] - previous.get(key, 0) for key in CODEX_FIELDS
                         if key in usage and (not previous or key in previous)}
                if any(delta.values()) and min(delta.values()) >= 0:
                    yield when, root, session, model, delta
            previous = usage


def tokens_text(name, usage, reason=""):
    if not usage:
        return f"Tokens ({name}): unavailable ({reason})."
    total = uncached = usage["input_tokens"]
    written = usage.get("cache_creation_input_tokens")
    if name == "Codex":
        read = usage["cached_input_tokens"]
        uncached = total - read if None not in (total, read) and total >= read else None
    else:
        read = usage["cache_read_input_tokens"]
        total = uncached + written + read if None not in (uncached, written, read) else None
    rate = f"{read / total:.2%}" if total and read is not None and read <= total else "n/a"
    models = ", ".join(sorted(usage["models"]))
    values = (("input", total), ("uncached input", uncached), ("cache read", read),
              ("cache write", written), ("output", usage["output_tokens"]))
    tokens = ", ".join(f"{label} " + (f"{value:,}".replace(",", " ") if value is not None else "n/a")
                       for label, value in values)
    return f"Tokens ({name}): {tokens}, cache rate {rate}, calls {usage['calls']}, models {models}."


def report(started, end, card_texts, active, completed, roots, state=None):
    """Replay session counters at stage boundaries. A move takes effect at its timestamp."""
    state = state or {}
    dedicated = {Path(entry["path"]): card for card, entry in state.get("worktrees", {}).items()}
    history = {card: moves(text) for card, text in card_texts}
    durations = "; ".join(f"{card} {card_duration(text, active, completed) or 'n/a'}" for card, text in card_texts)
    phase = [f"Duration: {minutes(started, end)} ({durations})."]
    details = {card: [] for card in history}
    details[None] = []
    reasons = {}
    for name, fields, events in (("Claude Code", CLAUDE_FIELDS, claude_events), ("Codex", CODEX_FIELDS, codex_events)):
        totals, buckets = {}, {}
        reasons[name] = "no matching session log"
        for when, root, session, model, usage in events(roots | dedicated.keys(), started, end, reasons):
            owner = state.get("session")
            for transfer in reversed(state.get("transfers", [])):
                if when < moment(transfer["at"]):
                    owner = transfer["from"]
            if root not in dedicated and owner and (not isinstance(session, str) or fingerprint(session) != owner):
                reasons[name] = "no usage for phase session"
                continue
            candidates = [card for card, stages in history.items()
                          if dedicated.get(root, card) == card and
                          next((stage for at, stage in reversed(stages) if at <= when), None) in active]
            target = candidates[0] if len(candidates) == 1 else None
            bucket = buckets.setdefault(target, {})
            if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,128}", model):
                model = "n/a"
            for counts in (totals, bucket):
                counts.setdefault("models", set()).add(model)
                counts["calls"] = counts.get("calls", 0) + 1
                for key in fields:
                    prior = counts.get(key, 0)
                    counts[key] = prior + usage[key] if prior is not None and key in usage else None
        phase.append(tokens_text(name, totals, reasons[name]))
        for card, usage in buckets.items():
            details[card].append(tokens_text(name, usage))
    rows = [f"- {card or 'Phase only'} — {' '.join(values) or 'No attributable usage.'}"
            for card, values in details.items() if card or values]
    return " ".join(phase) + ("\n\n" + "\n".join(rows) if rows else "")
