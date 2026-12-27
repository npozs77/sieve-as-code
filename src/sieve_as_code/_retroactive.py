"""Preview, gated run, snapshots, status and audit of retroactive runs (FR-RETRO)."""

import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, get_args

from sieve_as_code._apply import check_client
from sieve_as_code._audit import find_write, record_check, record_write, writes
from sieve_as_code._backup import (
    SNAPSHOT_TIME,
    checksum,
    create_exclusive,
    snapshot_candidates,
)
from sieve_as_code._client import MailTarget, ProtonClient
from sieve_as_code._declared import load_local, normalize_whitespace
from sieve_as_code._live import discover
from sieve_as_code._model import (
    BackupError,
    ClientError,
    Filter,
    SieveAsCodeError,
    UnsupportedSieve,
    ValidationError,
)
from sieve_as_code._settings import AccountPaths
from sieve_as_code._sieve_eval import (
    CompiledScript,
    MailMessage,
    Outcome,
    compile_script,
    evaluate,
)

_SPAM = "4"
_DRAFTS = frozenset({"1", "8"})  # Unit 11 BR-5: All Drafts, Drafts
_STARRED = "10"
_SYSTEM_FOLDERS = {
    "4": "Spam",
    "3": "Trash",
    "6": "Archive",
    "0": "Inbox",
    "7": "Sent",
    "8": "Drafts",
}
_SYSTEM_TARGETS = {"inbox": "0", "archive": "6", "trash": "3", "spam": "4"}
_RETENTION = timedelta(days=10)
_RECENT = timedelta(hours=24)  # BR-26
_COMMAND = "apply-retroactive"
_FORMAT = 2  # BR-21
_UNTRACKABLE_FORMAT = 1
_EXPIRE = "expire "
_KEYS = {
    "format",
    "created",
    "account",
    "fingerprint",
    "filter",
    "script_sha256",
    "messages",
    "checksum",
}


@dataclass(frozen=True)
class Entry:
    """One message the filter would change. BR-14."""

    message_id: str
    date: str
    sender: str
    subject: str
    location: str
    actions: tuple[str, ...]
    draft: bool = False


AttemptResult = Literal["accepted", "failed"]


@dataclass(frozen=True)
class EarlierRun:
    """An accepted earlier run of the same filter with messages pending. BR-31."""

    snapshot: Path
    started: datetime
    pending: int


@dataclass(frozen=True)
class RetroPreview:
    """What `filters apply` would change for one filter. BR-11, BR-14, BR-15."""

    filter: str
    previewable: bool
    reason: str | None
    approximate: bool
    entries: tuple[Entry, ...]
    spam_excluded: int
    declared_differs: bool
    covered: int = 0  # BR-31: messages whose every action an earlier run covers
    earlier: tuple[EarlierRun, ...] = ()
    already: int = 0  # Unit 8 BR-38: acted on, nothing left to change
    noop_flags: int = 0  # Unit 8 BR-37: messages a non-system flag action ran on
    approximate_by: tuple[str, ...] = ()  # why `approximate` is true

    @property
    def drafts(self) -> int:
        """Unit 11 BR-5: entries that are drafts."""
        return sum(e.draft for e in self.entries)


@dataclass(frozen=True)
class RetroReport:
    """Outcome of `run`; `started` means Proton accepted the command. BR-17 to BR-25."""

    preview: RetroPreview
    refused: bool = False
    started: bool = False
    snapshot: Path | None = None
    failed: str | None = None
    audit_error: str | None = None
    prune_error: str | None = None

    @property
    def ok(self) -> bool:
        """BR-25: not refused, not failed, audit written."""
        return not self.refused and self.failed is None and self.audit_error is None


@dataclass(frozen=True)
class RetroStatus:
    """One run's saved actions compared with the mailbox now. BR-27."""

    filter: str
    snapshot: Path
    started: datetime | None
    result: AttemptResult | None  # None: the audit log does not say
    done: int
    pending: tuple[Entry, ...]  # each with the actions still missing
    gone: tuple[str, ...]  # ids no longer listed
    unchecked: tuple[str, ...]  # ids whose actions the listing cannot show
    script_changed: bool


@dataclass(frozen=True)
class SkippedSnapshot:
    """A snapshot file that cannot be tracked, and why. BR-26."""

    snapshot: Path
    reason: str


@dataclass(frozen=True)
class UnpreviewedRun:
    """A run of a filter without a preview, as the audit log has it. BR-33."""

    filter: str
    started: datetime
    result: AttemptResult | None
    reason: str


@dataclass(frozen=True)
class RetroStatusReport:
    """The runs asked for, oldest first. BR-26, BR-27, BR-33."""

    runs: tuple[RetroStatus, ...]
    skipped: tuple[SkippedSnapshot, ...] = ()
    unpreviewed: tuple[UnpreviewedRun, ...] = ()
    older: int = 0  # runs over 24 hours old, not listed


@dataclass(frozen=True)
class AuditRow:
    """One enabled filter in `audit_all`; `changes` is None when not previewable."""

    name: str
    changes: int | None  # every entry (Unit 8 BR-38)
    note: str | None
    already: int = 0
    drafts: int = 0
    noop_flags: int = 0
    covered: int = 0  # Unit 8 BR-40: messages accepted earlier runs still have pending


@dataclass(frozen=True)
class RetroAudit:
    """Per-filter retroactive effect. BR-28."""

    rows: tuple[AuditRow, ...]


@dataclass(frozen=True)
class _Target:
    kind: Literal["folder", "label"]
    id: str
    name: str


def _message(row: dict[str, Any]) -> MailMessage:
    """BR-3: one `messages list` row, or a ClientError for any other shape."""
    try:
        # BR-3: Proton omits `from_name` for a sender without a display name.
        text = [row[key] for key in ("id", "subject", "from_address")]
        text.insert(2, row.get("from_name", ""))
        number = [row["time"], row["unread"]]
        labels = row["labels"]
        expires = row.get("expires") or None  # Unit 8 BR-41: absent, null or 0
        valid = (
            all(isinstance(value, str) for value in text)
            and all(isinstance(value, int) for value in number)
            and isinstance(labels, list)
            and all(isinstance(label, str) for label in labels)
            and (expires is None or type(expires) is int)
        )
    except KeyError:
        valid = False
    if not valid:
        raise ClientError("unexpected proton output for `mail messages list`")
    return MailMessage(
        text[0],
        text[1],
        text[2],
        text[3],
        number[0],
        bool(number[1]),
        frozenset(labels),
        expires=expires,
    )


@dataclass
class _Mail:
    """One read of the mailbox, shared by every filter evaluated against it."""

    client: ProtonClient
    messages: tuple[MailMessage, ...]
    folders: dict[str, MailTarget]
    labels: dict[str, MailTarget]
    searched: dict[str, frozenset[str]] = field(default_factory=dict)
    groups: dict[str, frozenset[str] | None] = field(default_factory=dict)
    now: datetime = field(default_factory=lambda: datetime.now(UTC))
    audit: bool = False  # Unit 8 BR-42: an earlier expiry is in place

    def members(self, name: str) -> frozenset[str] | None:
        """Unit 11 BR-3, BR-4: case-folded group members; None when `proton` refuses."""
        if name not in self.groups:
            try:
                addresses = self.client.contact_group(name)
                self.groups[name] = frozenset(a.casefold() for a in addresses)
            except ClientError as exc:
                if exc.exit_code is None:
                    raise
                self.groups[name] = None
        return self.groups[name]

    def recipients(self, key: str) -> frozenset[str]:
        """BR-10: ids of the messages Proton matches to recipient `key`."""
        if key not in self.searched:
            rows = self.client.list_messages(to=key)
            self.searched[key] = frozenset(_message(row).id for row in rows)
        return self.searched[key]


def _read_mail(client: ProtonClient) -> _Mail:
    """BR-3: folders, labels and the whole listing, read-only."""
    folders = {t.path.casefold(): t for t in client.list_folders()}
    labels = {t.name.casefold(): t for t in client.list_labels()}
    messages = tuple(_message(row) for row in client.list_messages())
    return _Mail(client, messages, folders, labels)


def _location(message: MailMessage, mail: _Mail) -> tuple[str, str]:
    """BR-5: the message's folder id and display name."""
    for folder_id, name in _SYSTEM_FOLDERS.items():
        if folder_id in message.labels:
            return folder_id, name
    for folder in mail.folders.values():
        if folder.id in message.labels:
            return folder.id, folder.path
    return "", "unknown"


def _resolve(name: str, mail: _Mail) -> _Target | None:
    """BR-9: a `fileinto` target as a system folder, custom folder or label."""
    key = name.casefold()
    if key in _SYSTEM_TARGETS:
        folder_id = _SYSTEM_TARGETS[key]
        return _Target("folder", folder_id, _SYSTEM_FOLDERS[folder_id])
    if key in mail.folders:
        return _Target("folder", mail.folders[key].id, mail.folders[key].path)
    if key in mail.labels:
        return _Target("label", mail.labels[key].id, mail.labels[key].name)
    return None


def _prepare(
    script: str, mail: _Mail
) -> tuple[CompiledScript, dict[str, _Target]] | str:
    """BR-6, BR-9, BR-11: the compiled script and its targets, or the reason."""
    try:
        compiled = compile_script(script)
    except UnsupportedSieve as exc:
        return f"{exc.construct} at line {exc.line}"
    targets: dict[str, _Target] = {}
    for name in compiled.mailboxes:
        target = _resolve(name, mail)
        if target is None:
            return f"target '{name}' does not exist"
        targets[name.casefold()] = target
    for group in compiled.groups:
        found = mail.members(group)
        if found is None:
            return "contact group not readable"
        compiled.members[group] = found
    return compiled, targets


def _date(seconds: int) -> str:
    try:
        return datetime.fromtimestamp(seconds, UTC).date().isoformat()
    except (OverflowError, OSError, ValueError):
        return "unknown"


def _expiry_needed(action: str, message: MailMessage, mail: _Mail) -> bool:
    """Unit 8 BR-41: `expire N day` is missing unless the expiry is on day + N.

    BR-42: the audit also accepts an earlier expiry.
    """
    target = (mail.now + timedelta(days=int(action.split()[1]))).date()
    seen = None if message.expires is None else _day(message.expires)
    if seen is None:
        return True
    return seen > target if mail.audit else seen != target


def _day(seconds: int) -> date | None:
    try:
        return datetime.fromtimestamp(seconds, UTC).date()
    except (OverflowError, OSError, ValueError):
        return None


def _needed(action: str, message: MailMessage, mail: _Mail) -> bool | None:
    """BR-14: whether `action` would change `message`; None if that cannot be seen."""
    if action.startswith(_EXPIRE):
        return _expiry_needed(action, message, mail)
    kind, _, name = action.partition(": ")
    if kind == "read":
        return message.unread
    if kind == "star":
        return _STARRED not in message.labels
    key = name.casefold()
    if kind == "label":
        label = mail.labels.get(key)
        return None if label is None else label.id not in message.labels
    folder = mail.folders.get(key)  # what remains is `move`
    target = _SYSTEM_TARGETS.get(key) or (folder.id if folder else None)
    if target == _SPAM:
        return _SPAM not in message.labels
    return None if target is None else target != _location(message, mail)[0]


def _as_entry(message: MailMessage, mail: _Mail, actions: tuple[str, ...]) -> Entry:
    sender, when = message.from_address, _date(message.time)
    location = _location(message, mail)[1]
    draft = bool(_DRAFTS & message.labels)
    return Entry(message.id, when, sender, message.subject, location, actions, draft)


def _actions(outcome: Outcome, targets: dict[str, _Target]) -> list[str]:
    """BR-12 to BR-14: every action the script ends with for one message."""
    actions: list[str] = []
    for name in outcome.files:
        target = targets[name.casefold()]
        verb = "move" if target.kind == "folder" else "label"
        actions.append(f"{verb}: {target.name}")
    if "\\seen" in outcome.flags:
        actions.append("read")
    if "\\flagged" in outcome.flags:
        actions.append("star")
    if outcome.expire_days is not None:
        actions.append(f"{_EXPIRE}{outcome.expire_days} day")
    return actions


def _entry(message: MailMessage, actions: list[str], mail: _Mail) -> Entry | None:
    """Unit 8 BR-14, BR-38: the entry when an action would change the message."""
    states = [(action, _needed(action, message, mail)) for action in actions]
    if not any(state for _, state in states):
        return None
    changing = tuple(action for action, state in states if state is not False)
    return _as_entry(message, mail, changing)


def _build(mail: _Mail, live: Filter, differs: bool) -> RetroPreview:
    """BR-4 to BR-15 for one filter over one mailbox read."""
    prepared = _prepare(live.raw_sieve, mail)
    if isinstance(prepared, str):
        return RetroPreview(live.name, False, prepared, False, (), 0, differs)
    compiled, targets = prepared
    found = {key: mail.recipients(key) for key in compiled.recipient_keys}
    spam = already = noops = 0
    listed: list[tuple[int, str, Entry]] = []
    for message in mail.messages:
        if compiled.excludes_spam and _SPAM in message.labels:
            spam += 1
            continue
        keys = frozenset(key for key, ids in found.items() if message.id in ids)
        keyed = replace(message, to_keys=keys)
        outcome = evaluate(compiled, keyed)
        noops += outcome.noop_flags
        actions = _actions(outcome, targets)
        entry = _entry(keyed, actions, mail) if actions else None
        if entry is not None:
            listed.append((message.time, message.id, entry))
        already += bool(actions) and entry is None
    listed.sort(key=lambda item: (-item[0], item[1]))
    entries = tuple(item[2] for item in listed)
    spam_in_play = spam > 0 or any(e.location == "Spam" for e in entries)  # BR-39
    by = (
        *(("recipient search",) if found else ()),
        *(("comparator",) * compiled.approximate),
        *(("spam handling",) * spam_in_play),
    )
    return RetroPreview(
        live.name,
        True,
        None,
        bool(by),
        entries,
        spam,
        differs,
        already=already,
        noop_flags=noops,
        approximate_by=by,
    )


def _live_filter(client: ProtonClient, name: str) -> Filter:
    """BR-2: the enabled live filter called `name`."""
    found = next((f for f in discover(client).filters if f.name == name), None)
    if found is None:
        raise ValidationError(f"no live filter named {name!r}")
    if not found.enabled:
        raise ValidationError(f"filter {name!r} is disabled; enable it first")
    return found


def _declared_differs(paths: AccountPaths, live: Filter) -> bool:
    """BR-15: the declared filter of that name differs from live."""
    loaded, _ = load_local(paths)
    want = next((f for f in loaded.values() if f.name == live.name), None)
    return want is not None and (
        normalize_whitespace(want.raw_sieve) != normalize_whitespace(live.raw_sieve)
        or want.enabled != live.enabled
    )


def _preview(
    paths: AccountPaths, client: ProtonClient, name: str
) -> tuple[RetroPreview, Filter]:
    check_client(paths, client)
    live = _live_filter(client, name)
    differs = _declared_differs(paths, live)
    mail = _read_mail(client)
    shown = _build(mail, live, differs)
    return _without_covered(paths, client, mail, shown), live


def preview(paths: AccountPaths, client: ProtonClient, name: str) -> RetroPreview:
    """Read-only preview of what `filters apply` would change. BR-1 to BR-16."""
    return _preview(paths, client, name)[0]


def _save_snapshot(
    paths: AccountPaths, client: ProtonClient, live: Filter, shown: RetroPreview
) -> Path:
    """BR-20, BR-21: the preview's planned actions, owner-only, before the run."""
    now = datetime.now(UTC)
    script = normalize_whitespace(live.raw_sieve).encode()
    document: dict[str, Any] = {
        "format": _FORMAT,
        "created": now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "account": paths.account,
        "fingerprint": client.fingerprint,
        "filter": live.name,
        "script_sha256": hashlib.sha256(script).hexdigest(),
        "messages": {e.message_id: list(e.actions) for e in shown.entries},
    }
    document["checksum"] = checksum(document)
    path = paths.retroactive_dir / now.strftime(SNAPSHOT_TIME)
    create_exclusive(path, json.dumps(document, indent=2) + "\n")
    return path


def _prune(paths: AccountPaths, newest: Path) -> str | None:
    """BR-24: delete snapshots over 10 days old; the error text, if any."""
    files = snapshot_candidates(paths.retroactive_dir)
    now = datetime.now(UTC)
    doomed = [n for n, t in files if now - t > _RETENTION and n != newest.name]
    removed, error = 0, None
    for name in doomed:
        target = paths.retroactive_dir / name
        try:
            target.unlink()
        except OSError as exc:
            error = f"cannot remove {target}: {exc.strerror or exc}"
            break
        removed += 1
    if removed:
        counts = {"removed": removed, "kept": len(files) - removed}
        try:
            record_write(paths.audit_log, "prune", "prune", counts)
        except SieveAsCodeError as exc:
            error = error or str(exc)
    return error


def _result(error: ClientError | None) -> AttemptResult:
    """BR-23: `proton` reported success, or it did not."""
    return "accepted" if error is None else "failed"


def _audit_run(
    paths: AccountPaths, report: RetroReport, reason: str, error: ClientError | None
) -> RetroReport:
    """BR-23: one `write` line; a failing write is kept with the report."""
    detail: dict[str, str | int | None] = {
        "command": _COMMAND,
        "name": report.preview.filter,
        "reason": reason,
        "messages": len(report.preview.entries) if report.preview.previewable else None,
        "snapshot": report.snapshot.name if report.snapshot else None,
        "result": _result(error),
    }
    if error is not None:
        detail["exit_code"] = error.exit_code
    outcome = "started" if report.started else "failed"
    try:
        record_write(paths.audit_log, _COMMAND, outcome, detail)
    except SieveAsCodeError as exc:
        return replace(report, audit_error=str(exc))
    return report


def run(
    paths: AccountPaths,
    client: ProtonClient,
    name: str,
    confirmed_name: str,
    reason: str,
) -> RetroReport:
    """Start `filters apply` behind a typed confirmation. BR-17 to BR-25."""
    shown, live = _preview(paths, client, name)
    if shown.previewable and not shown.entries and not shown.covered:  # BR-17
        return RetroReport(shown)
    if confirmed_name != name or not reason.strip():
        record_check(paths.audit_log, "refused", {"command": _COMMAND, "name": name})
        return RetroReport(shown, refused=True)
    snapshot = _save_snapshot(paths, client, live, shown) if shown.previewable else None
    error: ClientError | None = None
    try:
        client.apply_retroactively(live.live_id or "")
    except ClientError as exc:
        error = exc
    report = RetroReport(
        shown,
        started=error is None,
        snapshot=snapshot,
        failed=str(error) if error else None,
    )
    report = _audit_run(paths, report, reason, error)
    if snapshot is not None:
        report = replace(report, prune_error=_prune(paths, snapshot))
    return report


@dataclass(frozen=True)
class _Stored:
    path: Path
    filter: str
    script_sha256: str
    messages: dict[str, tuple[str, ...]]  # id -> planned actions
    started: datetime | None  # the run's start, from the file name


def _snapshot_path(ref: str | Path, directory: Path) -> Path:
    """BR-26: an existing file, or a name in the retroactive directory."""
    if Path(ref).is_file():
        return Path(ref)
    name = str(ref) if str(ref).endswith(".json") else f"{ref}.json"
    if not (directory / name).is_file():
        raise BackupError(f"no retroactive snapshot {ref} in {directory}")
    return directory / name


def _read_snapshot(ref: str | Path, paths: AccountPaths, fingerprint: str) -> _Stored:
    """BR-26: resolve and verify a snapshot as Unit 5 BR-10 does."""
    path = _snapshot_path(ref, paths.retroactive_dir)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        reason = exc.strerror if isinstance(exc, OSError) else "not valid JSON"
        raise BackupError(f"cannot read {path}: {reason or exc}") from None
    if not isinstance(document, dict):
        raise BackupError(f"{path}: not a snapshot")
    if document.get("format") == _UNTRACKABLE_FORMAT:
        raise BackupError(f"{path}: older format without actions; not trackable")
    if document.get("format") != _FORMAT:
        raise BackupError(f"{path}: unsupported snapshot format")
    if set(document) != _KEYS:
        raise BackupError(f"{path}: unexpected or missing fields")
    if document["checksum"] != checksum(document):
        raise BackupError(f"{path}: checksum mismatch; the file was altered or damaged")
    planned = document["messages"]
    texts = [document["filter"], document["script_sha256"], document["fingerprint"]]
    if not (all(isinstance(text, str) for text in texts) and _is_plan(planned)):
        raise BackupError(f"{path}: fields have the wrong type")
    if document["fingerprint"] != fingerprint:
        raise BackupError(f"{path}: belongs to a different Proton account")
    messages = {key: tuple(actions) for key, actions in planned.items()}
    return _Stored(path, texts[0], texts[1], messages, _started(path))


def _is_plan(value: object) -> bool:
    """BR-21: message ids mapped to lists of action strings."""
    return isinstance(value, dict) and all(
        isinstance(actions, list) and all(isinstance(a, str) for a in actions)
        for actions in value.values()
    )


def _started(path: Path) -> datetime | None:
    """BR-27: the start time in a snapshot's file name, if it has one."""
    try:
        return datetime.strptime(path.name, SNAPSHOT_TIME).replace(tzinfo=UTC)
    except ValueError:
        return None


def _as_result(value: object) -> AttemptResult | None:
    return next((known for known in get_args(AttemptResult) if known == value), None)


def _recorded_result(audit_log: Path, snapshot: str) -> AttemptResult | None:
    """BR-23: the result the audit log holds for the attempt behind `snapshot`."""
    detail = find_write(audit_log, "snapshot", snapshot)
    return _as_result(detail.get("result") if detail else None)


@dataclass(frozen=True)
class _Progress:
    done: int
    pending: dict[str, tuple[str, ...]]  # id -> actions not yet there
    gone: tuple[str, ...]
    unchecked: tuple[str, ...]


def _tracked(
    action: str, message: MailMessage, mail: _Mail, started: datetime | None
) -> bool | None:
    """Unit 8 BR-27: a saved action still to happen; an expiry later than the run's
    own counts as done, so a later run or a hand extension is not undone."""
    if not action.startswith(_EXPIRE):
        return _needed(action, message, mail)
    if started is None:
        return None
    target = (started + timedelta(days=int(action.split()[1]))).date()
    seen = None if message.expires is None else _day(message.expires)
    return seen is None or seen < target


def _track(stored: _Stored, listed: dict[str, MailMessage], mail: _Mail) -> _Progress:
    """BR-27: each message's saved actions against the mailbox now."""
    done, pending = 0, {}
    gone: list[str] = []
    unchecked: list[str] = []
    for key, planned in sorted(stored.messages.items()):
        message = listed.get(key)
        if message is None:
            gone.append(key)
            continue
        states = [(a, _tracked(a, message, mail, stored.started)) for a in planned]
        waiting = tuple(action for action, state in states if state)
        if waiting:
            pending[key] = waiting
        elif any(state is None for _, state in states):
            unchecked.append(key)
        else:
            done += 1
    return _Progress(done, pending, tuple(gone), tuple(unchecked))


def _claims(
    paths: AccountPaths, client: ProtonClient, mail: _Mail, name: str
) -> tuple[tuple[EarlierRun, ...], dict[str, set[str]]]:
    """BR-31: what accepted earlier runs of `name` still have to do."""
    listed = {message.id: message for message in mail.messages}
    runs: list[EarlierRun] = []
    claimed: dict[str, set[str]] = {}
    for file, started in sorted(snapshot_candidates(paths.retroactive_dir)):
        try:
            stored = _read_snapshot(
                paths.retroactive_dir / file, paths, client.fingerprint
            )
        except BackupError:
            continue
        if stored.filter != name:
            continue
        if _recorded_result(paths.audit_log, file) != "accepted":
            continue
        pending = _track(stored, listed, mail).pending
        if pending:
            runs.append(EarlierRun(stored.path, started, len(pending)))
        for key, actions in pending.items():
            claimed.setdefault(key, set()).update(actions)
    return tuple(runs), claimed


def _without_covered(
    paths: AccountPaths, client: ProtonClient, mail: _Mail, shown: RetroPreview
) -> RetroPreview:
    """BR-31: drop the actions earlier runs cover; never blocks a run."""
    if not shown.previewable:
        return shown
    runs, claimed = _claims(paths, client, mail, shown.filter)
    entries: list[Entry] = []
    for entry in shown.entries:
        done_elsewhere = claimed.get(entry.message_id, set())
        left = tuple(a for a in entry.actions if a not in done_elsewhere)
        if left:
            entries.append(replace(entry, actions=left))
    covered = len(shown.entries) - len(entries)
    return replace(shown, entries=tuple(entries), covered=covered, earlier=runs)


def _status_of(
    paths: AccountPaths, stored: _Stored, mail: _Mail, live: tuple[Filter, ...]
) -> RetroStatus:
    """BR-27: one run's status."""
    listed = {message.id: message for message in mail.messages}
    progress = _track(stored, listed, mail)
    pending = sorted(
        (listed[key] for key in progress.pending), key=lambda m: (-m.time, m.id)
    )
    script = next((f.raw_sieve for f in live if f.name == stored.filter), None)
    digest = script and hashlib.sha256(normalize_whitespace(script).encode())
    return RetroStatus(
        stored.filter,
        stored.path,
        stored.started,
        _recorded_result(paths.audit_log, stored.path.name),
        progress.done,
        tuple(_as_entry(m, mail, progress.pending[m.id]) for m in pending),
        progress.gone,
        progress.unchecked,
        not digest or digest.hexdigest() != stored.script_sha256,
    )


def is_snapshot_ref(ref: str | Path) -> bool:
    """BR-26: a path, a `.json` name or a snapshot time; else a filter name."""
    if isinstance(ref, Path) or ref.endswith(".json"):
        return True
    return _started(Path(f"{ref}.json")) is not None


def _is_recent(started: datetime | None) -> bool:
    return started is None or datetime.now(UTC) - started <= _RECENT


def _recent_snapshots(
    paths: AccountPaths, fingerprint: str, name: str | None
) -> tuple[list[_Stored], list[SkippedSnapshot], int]:
    """BR-26: usable and unusable snapshots to list, and how many are older."""
    directory = paths.retroactive_dir
    stored: list[_Stored] = []
    skipped: list[SkippedSnapshot] = []
    older = 0
    for path in sorted(directory.glob("*.json")) if directory.is_dir() else []:
        recent = _is_recent(_started(path))
        try:
            one = _read_snapshot(path, paths, fingerprint)
        except BackupError as exc:
            if recent and name is None:
                skipped.append(SkippedSnapshot(path, str(exc)))
            continue
        if name is not None and one.filter != name:
            continue
        if recent:
            stored.append(one)
        else:
            older += 1
    return stored, skipped, older


def _unpreviewed(
    audit_log: Path, name: str | None
) -> tuple[tuple[UnpreviewedRun, ...], int]:
    """BR-33: recent runs that had no preview, and how many are older."""
    runs: list[UnpreviewedRun] = []
    older = 0
    for timestamp, detail in writes(audit_log):
        without = "messages" in detail and detail["messages"] is None
        if detail.get("command") != _COMMAND or not without:
            continue
        filtered, reason = detail.get("name"), detail.get("reason")
        try:
            started = datetime.fromisoformat(timestamp).astimezone(UTC)
        except ValueError:
            continue
        if not isinstance(filtered, str) or name not in (None, filtered):
            continue
        if not _is_recent(started):
            older += 1
            continue
        result = _as_result(detail.get("result"))
        runs.append(UnpreviewedRun(filtered, started, result, str(reason)))
    return tuple(runs), older


def _statuses(
    paths: AccountPaths, client: ProtonClient, stored: list[_Stored]
) -> tuple[RetroStatus, ...]:
    """BR-27: each run against one read of the mailbox; none read for no runs."""
    if not stored:
        return ()
    live = discover(client).filters
    mail = _read_mail(client)
    return tuple(_status_of(paths, one, mail, live) for one in stored)


def status(
    paths: AccountPaths, client: ProtonClient, ref: str | Path | None = None
) -> RetroStatusReport:
    """One snapshot's run, or the recent runs of one filter or all. BR-26, BR-27."""
    check_client(paths, client)
    if ref is not None and is_snapshot_ref(ref):
        stored = _read_snapshot(ref, paths, client.fingerprint)
        return RetroStatusReport(_statuses(paths, client, [stored]))
    name = None if ref is None else str(ref)
    found, skipped, older = _recent_snapshots(paths, client.fingerprint, name)
    unpreviewed, more = _unpreviewed(paths.audit_log, name)
    runs = _statuses(paths, client, found)
    return RetroStatusReport(runs, tuple(skipped), unpreviewed, older + more)


def _row(shown: RetroPreview) -> AuditRow:
    if not shown.previewable:
        return AuditRow(shown.filter, None, f"not previewable: {shown.reason}")
    note = (
        f"approximate: {', '.join(shown.approximate_by)}" if shown.approximate else None
    )
    counts = (shown.already, shown.drafts)
    return AuditRow(
        shown.filter,
        len(shown.entries),
        note,
        *counts,
        shown.noop_flags,
        shown.covered,
    )


def audit_all(paths: AccountPaths, client: ProtonClient) -> RetroAudit:
    """How many existing messages a run of each enabled filter would change. BR-28."""
    check_client(paths, client)
    enabled = [f for f in discover(client).filters if f.enabled]
    mail = _read_mail(client) if enabled else None
    if mail:
        mail.audit = True
    rows = (
        tuple(
            _row(_without_covered(paths, client, mail, _build(mail, f, False)))
            for f in enabled
        )
        if mail
        else ()
    )
    detail = {
        "filters": len(rows),
        "not_previewable": sum(row.changes is None for row in rows),
        "approximate": sum(
            row.note is not None and row.note.startswith("approximate") for row in rows
        ),
    }
    record_check(paths.audit_log, "audited", detail)
    return RetroAudit(rows)
