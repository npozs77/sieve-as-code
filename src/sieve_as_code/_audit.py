"""Append-only JSONL audit log; names and counts only (NFR-SAFE.2)."""

import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sieve_as_code._model import SieveAsCodeError

Scalar = str | int | bool | None


MODULE = "sieve-as-code"


def _append(
    audit_log: Path,
    kind: str,
    outcome: str,
    detail: Mapping[str, Scalar],
    action: str | None = None,
) -> None:
    """BR-9 to BR-12: validate, then append exactly one line. Unit 1 BR-16."""
    if not isinstance(outcome, str) or not outcome.strip():
        raise ValueError("audit outcome must be a non-blank string")
    for key, value in detail.items():
        if not isinstance(key, str) or not isinstance(value, str | int | None):
            raise ValueError(f"audit detail {key!r} must be a str, int, bool or None")
    # RVQ-Q42: runs are ordered against snapshot times, which have microseconds.
    timestamp = datetime.now(UTC).isoformat(timespec="microseconds")
    record: dict[str, Any] = {
        "ts": timestamp.replace("+00:00", "Z"),
        "kind": kind,
        "module": MODULE,
    }
    if action is not None:
        record["action"] = action
    record |= {"outcome": outcome, "detail": dict(detail)}
    line = (json.dumps(record) + "\n").encode()
    try:
        audit_log.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(audit_log, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except OSError as exc:
        raise SieveAsCodeError(
            f"cannot write audit log {audit_log}: {exc.strerror or exc}"
        ) from exc


def record_write(
    audit_log: Path, action: str, outcome: str, detail: Mapping[str, Scalar]
) -> None:
    """Append a `write` record (a change made to Proton). FR-APPLY.6."""
    _append(audit_log, "write", outcome, detail, action)


def record_check(audit_log: Path, outcome: str, detail: Mapping[str, Scalar]) -> None:
    """Append a `check` record (a read-only run or refusal). FR-PLAN.4."""
    _append(audit_log, "check", outcome, detail)


def writes(audit_log: Path) -> list[tuple[str, dict[str, Any]]]:
    """Time and detail of each readable `write` record, oldest first."""
    try:
        lines = audit_log.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    found: list[tuple[str, dict[str, Any]]] = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or record.get("kind") != "write":
            continue
        timestamp, detail = record.get("ts"), record.get("detail")
        if isinstance(timestamp, str) and isinstance(detail, dict):
            found.append((timestamp, detail))
    return found


def find_write(audit_log: Path, key: str, value: str) -> dict[str, Any] | None:
    """The detail of the last readable `write` record whose `key` is `value`."""
    matches = (d for _, d in reversed(writes(audit_log)) if d.get(key) == value)
    return next(matches, None)
