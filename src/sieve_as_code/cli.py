"""The `sieve-as-code` command: argparse dispatch over the public API (FR-CLI.1)."""

import argparse
import difflib
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import sieve_as_code as api
from sieve_as_code._apply import ApplyReport
from sieve_as_code._declared import render
from sieve_as_code._importer import ImportReport
from sieve_as_code._model import SieveAsCodeError, ValidationError
from sieve_as_code._plan import PlanEntry, PlanResult, Reorder
from sieve_as_code._restore import RestoreReport
from sieve_as_code._retroactive import (
    RetroPreview,
    RetroReport,
    RetroStatus,
    RetroStatusReport,
    UnpreviewedRun,
    is_snapshot_ref,
)
from sieve_as_code._settings import account_paths, resolve_account

Handler = Callable[[argparse.Namespace], int]


def _identity(account: str | None) -> str:
    """BR-10: the account name, with the fingerprint `connect` recorded, if any."""
    paths = account_paths(resolve_account(account))
    try:
        fingerprint = paths.account_marker.read_text().strip()
    except OSError:
        fingerprint = ""
    suffix = f" (fingerprint {fingerprint})" if fingerprint else ""
    return f"{paths.account}{suffix}"


def _show(args: argparse.Namespace, lines: Sequence[str]) -> None:
    """BR-10: print the account line, then the result lines."""
    print(f"account: {_identity(args.account)}")
    for line in lines:
        print(line)


def _diff_lines(
    before: Sequence[str], after: Sequence[str], old: str, new: str
) -> list[str]:
    """BR-11: an indented unified diff of two lists of lines."""
    diff = difflib.unified_diff(
        before, after, fromfile=old, tofile=new, lineterm="", n=2
    )
    return [f"    {line}" for line in diff]


def _reorder_lines(reorder: Reorder, old: str, new: str) -> list[str]:
    """BR-11: the one order change, showing what moved."""
    return ["reorder:", *_diff_lines(reorder.old, reorder.new, old, new)]


def _script_lines(entry: PlanEntry, old: str, new: str) -> list[str]:
    """BR-11: a created filter's script, or a unified diff of a content change."""
    if entry.kind == "create" and entry.after is not None:
        return [f"    + {line}" for line in entry.after.split("\n")]
    if entry.kind == "content" and entry.before is not None and entry.after is not None:
        before, after = entry.before.split("\n"), entry.after.split("\n")
        return _diff_lines(before, after, old, new)
    return []


def _plan_lines(
    result: PlanResult,
    old: str = "live",
    new: str = "declared",
    live_only: str | None = None,
) -> list[str]:
    """BR-7, BR-11: plan entries in apply order, with their script changes.

    `live_only` names what the command does with a live-only filter (BR-8).
    """
    lines = [
        f"missing {item.kind}: {item.name} (used by {', '.join(item.used_by)})"
        for item in result.missing_targets
    ]
    for entry in result.entries:
        if entry.kind == "live-only" and live_only:
            lines.append(f"{live_only}: {entry.name}")
            continue
        state = "" if entry.enabled is None else f" -> enabled={entry.enabled}"
        lines.append(f"{entry.kind}: {entry.name}{state}")
        lines += _script_lines(entry, old, new)
    if result.reorder:
        lines += _reorder_lines(result.reorder, old, new)
    lines += [f"warning: {f.name} uses {f.extension}" for f in result.flags]
    lines += [
        f"info: {name} is live-only and disabled" for name in result.informational
    ]
    lines += [f"renamed: {r.original} -> {r.name}" for r in result.renamed]
    return [*lines, f"outcome: {result.outcome}"]


def _apply_lines(
    report: ApplyReport,
    old: str = "live",
    new: str = "declared",
    live_only: str | None = None,
) -> list[str]:
    """BR-8: the plan, then what was written, failed and not attempted."""
    lines = _plan_lines(report.plan, old, new, live_only)
    if report.refused:
        lines.append("nothing written; re-run with --yes")
    if report.snapshot:
        lines.append(f"snapshot: {report.snapshot.path}")
    lines += [f"done: {a.kind} {a.name}" for a in report.succeeded]
    if report.failed:
        failed = report.failed
        lines.append(
            f"failed: {failed.action.kind} {failed.action.name}: {failed.reason}"
        )
    lines += [f"not attempted: {a.kind} {a.name}" for a in report.not_attempted]
    if report.audit_error:
        lines.append(f"error: audit log not written: {report.audit_error}")
    return lines


def _restore_lines(report: RestoreReport) -> list[str]:
    """BR-7: the apply lines plus a remaining diff when restore did not converge."""
    lines = _apply_lines(report, "live", "backup", "delete")
    if report.remaining is not None and report.failed is None and not report.ok:
        lines += [
            "remaining differences from the backup:",
            *_plan_lines(report.remaining, "live", "backup", "delete"),
        ]
    return lines


_RESULTS = {"accepted": "accepted", "failed": "failed", None: "result not recorded"}


def _covered_lines(preview: RetroPreview) -> list[str]:
    """BR-9: what earlier runs of the filter still cover."""
    if not preview.earlier:
        return []
    lines = []
    if preview.covered:
        lines.append(f"{preview.covered} more are fully covered by earlier runs")
    lines += [
        f"  earlier run {run.started:%Y-%m-%d %H:%M} UTC  accepted, "
        f"{run.pending} still pending  ({run.snapshot.name})"
        for run in preview.earlier
    ]
    lines.append("note: the run still applies the whole filter to all your mail")
    if preview.covered and not preview.entries:
        lines.append("nothing new; you can still run the filter")
    return lines


def _split_lines(preview: RetroPreview) -> list[str]:
    """Unit 9 BR-23: visible, expiry-only and already-there counts, and no-ops."""
    lines = [
        f"{preview.visible} would change, {preview.expiry_only} only get an expiry "
        f"the listing cannot show, {preview.already} already there"
    ]
    if preview.drafts:
        lines.append(f"of the changes, {preview.drafts} are drafts")
    if preview.noop_flags:
        lines.append(
            f"{preview.noop_flags} messages hit a flag action that changes nothing"
        )
    return lines


def _preview_lines(preview: RetroPreview) -> list[str]:
    """BR-9, BR-11: what the run would change; entries as FR-RETRO.1 requires."""
    if not preview.previewable:
        return [f"{preview.filter}: not previewable: {preview.reason}"]
    what = "with new changes" if preview.earlier else "would change"
    lines = [f"{preview.filter}: {len(preview.entries)} messages {what}"]
    lines += _covered_lines(preview)
    lines += _split_lines(preview)
    if "recipient search" in preview.approximate_by:
        lines.append("note: recipient matches rely on Proton's search (approximate)")
    if "spam handling" in preview.approximate_by:
        lines.append(
            "note: Proton's handling of mail it classed as spam is untested; "
            "Spam messages may be counted wrongly (approximate)"
        )
    if "comparator" in preview.approximate_by:
        lines.append("note: a unicode comparator is read as a case-insensitive match")
    if preview.declared_differs:
        lines.append("warning: the declared file differs from live; the run uses live")
    if preview.spam_excluded:
        lines.append(
            f"spam excluded by the filter's spam guard: {preview.spam_excluded}"
        )
    lines += [
        f"  {e.date}  {e.sender}  {e.subject}  [{e.location}]  {', '.join(e.actions)}"
        for e in preview.entries
    ]
    return lines


def _retro_lines(report: RetroReport) -> list[str]:
    """BR-9: outcome of a confirmed or refused run."""
    if report.refused:
        return ["not confirmed; nothing changed"]
    lines = []
    if report.failed:
        lines.append(f"failed: {report.failed}")
    elif report.started:
        lines.append("started: Proton is running the filter on existing mail")
    lines.append(f"snapshot: {report.snapshot or 'none (filter not previewable)'}")
    if report.audit_error:
        lines.append(f"error: audit log not written: {report.audit_error}")
    if report.prune_error:
        lines.append(f"warning: old snapshots not removed: {report.prune_error}")
    return lines


def _discover(args: argparse.Namespace) -> int:
    """BR-12: print the live filters in the declared format; write nothing."""
    live = api.discover(account=args.account)
    paths = account_paths(resolve_account(args.account))
    lines: list[str] = []
    for path, text in render(live.filters, live.order, paths).items():
        lines += [f"# {path.name}", text.rstrip("\n")]
    lines += [f"renamed: {r.original} -> {r.name}" for r in live.renames]
    _show(args, lines)
    return 0


def _check(args: argparse.Namespace) -> int:
    """Unit 9 BR-21: issue lines only; exit 0 when clean, 1 with issues."""
    report = api.check_declared(account=args.account)
    for line in report.issues:
        print(line)
    return 0 if report.clean else 1


def _plan(args: argparse.Namespace) -> int:
    """BR-7: exit 1 on drift, 0 when clean."""
    result = api.plan(account=args.account)
    _show(args, _plan_lines(result))
    return 0 if result.outcome == "clean" else 1


def _apply(args: argparse.Namespace) -> int:
    """BR-8: write only with `--yes`."""
    report = api.apply(
        account=args.account, confirmed=args.yes, allow_delete=args.allow_delete
    )
    verb = "delete" if args.allow_delete else "disable"
    _show(args, _apply_lines(report, live_only=verb))
    return 0 if report.ok else 1


def _import_lines(report: ImportReport, source: str) -> list[str]:
    """BR-13: what differs from the local files, and what was written."""
    lines = [f"new: {name}" for name in report.new]
    for name in report.changed:
        lines.append(f"changed: {name}")
        for entry in report.differences:
            if entry.name != name:
                continue
            if entry.kind == "enabled":
                lines.append(f"    enabled -> {entry.enabled}")
            lines += _script_lines(entry, "local", source)
    if report.reorder:
        lines += _reorder_lines(report.reorder, "local", source)
    lines += [f"preserved (local only): {name}" for name in report.preserved]
    lines += [f"renamed: {r.original} -> {r.name}" for r in report.renamed]
    lines += [f"wrote: {path}" for path in report.written]
    if report.refused:
        lines.append("nothing written; re-run with --force")
    elif not report.written:
        lines.append("no changes")
    return lines


def _import(args: argparse.Namespace) -> int:
    """BR-13: import live filters or `.sieve` files."""
    if args.sieve and args.name:
        raise ValidationError("NAME and --sieve cannot be combined")
    if args.sieve:
        sources = [Path(item) for item in args.sieve]
        report = api.import_sieve_files(sources, account=args.account, force=args.force)
    else:
        report = api.import_live(args.name, account=args.account, force=args.force)
    _show(args, _import_lines(report, "sieve file" if args.sieve else "live"))
    return 0 if report.ok else 1


def _backup(args: argparse.Namespace) -> int:
    """BR-5: snapshot, then prune."""
    snapshot = api.backup(
        account=args.account, keep_days=args.keep_days, keep_last=args.keep_last
    )
    lines = [f"snapshot: {snapshot.path}"]
    if snapshot.unchanged:
        lines.append("no change since this snapshot")
    if snapshot.pruned:
        lines.append(f"pruned: {len(snapshot.pruned)} old snapshots")
    _show(args, lines)
    if snapshot.prune_error:
        print(f"warning: prune failed: {snapshot.prune_error}", file=sys.stderr)
    return 0


def _backup_diff(args: argparse.Namespace) -> int:
    """BR-7: differences between two snapshots are output."""
    result = api.backup_diff(args.a, args.b, account=args.account)
    _show(args, _plan_lines(result, Path(args.a).name, Path(args.b).name))
    return 0


def _restore(args: argparse.Namespace) -> int:
    """BR-8: roll back only with `--yes`."""
    report = api.restore(args.backup, account=args.account, confirmed=args.yes)
    _show(args, _restore_lines(report))
    return 0 if report.ok else 1


def _ask(prompt: str) -> str:
    """BR-9: one typed answer; end of input is an empty answer."""
    try:
        return input(prompt)
    except EOFError:
        return ""


def _apply_retroactive(args: argparse.Namespace) -> int:
    """BR-9: preview, typed confirmation, run."""
    preview = api.retroactive_preview(args.name, account=args.account)
    intro = (
        f"Preview of `apply-retroactive {args.name}`: the existing messages this "
        "filter would change. Read-only; nothing runs until you confirm."
    )
    unknown = (
        "Proton can't tell us whether a run is active; `retroactive-status` lists "
        "this tool's recent runs."
    )
    _show(args, [intro, unknown, *_preview_lines(preview)])
    if preview.previewable and not preview.entries and not preview.covered:
        print("nothing to do")
        return 0
    who = _identity(args.account)
    print(f"This cannot be cancelled once started (account {who}).")
    typed = _ask(f"Type the filter name {args.name!r} to run it: ")
    reason = _ask("Reason: ")
    report = api.apply_retroactive(
        args.name, confirmed_name=typed, reason=reason, account=args.account
    )
    for line in _retro_lines(report):
        print(line)
    return 0 if report.ok else 1


def _summary(run: RetroStatus) -> str:
    """BR-9: one run on one line."""
    started = f"{run.started:%Y-%m-%d %H:%M} UTC" if run.started else "start unknown"
    counts = f"{run.done} done, {len(run.pending)} pending"
    if run.gone:
        counts += f", {len(run.gone)} gone"
    if run.unchecked:
        counts += f", {len(run.unchecked)} cannot be checked"
    return f"{started}  {run.filter}  {_RESULTS[run.result]}  {counts}"


def _detail_lines(run: RetroStatus) -> list[str]:
    """BR-9: one run with its messages."""
    lines = [_summary(run)]
    if run.script_changed:
        lines.append("note: the filter script changed or the filter is gone")
    lines += [
        f"  pending {e.message_id}  {e.date}  {e.sender}  {e.subject}  "
        f"{', '.join(e.actions)}"
        for e in run.pending
    ]
    lines += [f"  gone {key}" for key in run.gone]
    lines += [f"  cannot be checked {key}" for key in run.unchecked]
    return lines


def _unpreviewed_summary(run: UnpreviewedRun) -> str:
    return (
        f"{run.started:%Y-%m-%d %H:%M} UTC  {run.filter}  {_RESULTS[run.result]}  "
        "progress unknown (no preview)"
    )


def _run_list(report: RetroStatusReport) -> list[tuple[str, list[str]]]:
    """BR-20: each listed run's line and its details, oldest first."""
    rows = [
        (run.started, f"{_summary(run)}  {run.snapshot.name}", _detail_lines(run))
        for run in report.runs
    ]
    for item in report.unpreviewed:
        line = _unpreviewed_summary(item)
        detail = [line, f"reason given: {item.reason}", "no snapshot was saved"]
        rows.append((item.started, f"{line}  -", detail))
    rows.sort(key=lambda row: (row[0] is None, str(row[0])))
    return [(line, detail) for _, line, detail in rows]


def _list_lines(
    report: RetroStatusReport, name: str | None, rows: list[tuple[str, list[str]]]
) -> list[str]:
    """BR-20: the numbered list."""
    of = f" of {name!r}" if name else ""
    if rows:
        lines = [f"runs{of} started in the last 24 hours:"]
        lines += [f"{number}  {line}" for number, (line, _) in enumerate(rows, 1)]
    else:
        lines = [f"no runs{of} in the last 24 hours"]
    lines += [f"not trackable: {item.reason}" for item in report.skipped]
    if report.older:
        lines.append(f"{report.older} older runs not shown")
    return lines


def _expiry_lines(report: RetroStatusReport) -> list[str]:
    if any(run.expiry_unchecked for run in report.runs):
        return ["note: expiry cannot be checked from the mailbox listing"]
    return []


def _chosen(rows: list[tuple[str, list[str]]]) -> list[str]:
    """BR-20: on a terminal, the details of the number typed, if any."""
    if not rows or not sys.stdin.isatty():
        return []
    answer = _ask("Number for details (Enter to finish): ").strip()
    if not answer:
        return []
    numbers = {str(number): detail for number, (_, detail) in enumerate(rows, 1)}
    if answer not in numbers:
        raise ValidationError(f"no run number {answer!r} in the list")
    return numbers[answer]


def _retroactive_status(args: argparse.Namespace) -> int:
    """BR-7: pending messages are output."""
    report = api.retroactive_status(args.ref, account=args.account)
    if args.ref is not None and is_snapshot_ref(args.ref):
        lines = [line for run in report.runs for line in _detail_lines(run)]
        _show(args, [*lines, *_expiry_lines(report)])
        return 0
    rows = _run_list(report)
    _show(args, [*_list_lines(report, args.ref, rows), *_expiry_lines(report)])
    for line in _chosen(rows):
        print(line)
    return 0


def _retroactive_audit(args: argparse.Namespace) -> int:
    """BR-7: per enabled filter, how many messages a run would change."""
    lines = []
    for row in api.retroactive_audit(account=args.account).rows:
        notes = [row.note] if row.note else []
        if row.changes is None:
            count = "not previewable"
        else:
            count = (
                f"{row.visible} would change, {row.expiry_only} expiry only, "
                f"{row.already} already there"
            )
            notes += [f"{row.covered} pending from earlier runs"] * bool(row.covered)
            notes += [f"{row.drafts} drafts"] * bool(row.drafts)
            notes += [f"{row.noop_flags} no-op flag messages"] * bool(row.noop_flags)
        lines.append(
            f"{row.name}: {count}" + (f" ({'; '.join(notes)})" if notes else "")
        )
    _show(args, lines)
    return 0


def _whole_number(text: str) -> int:
    """BR-14: argparse type for `--keep-days` and `--keep-last`."""
    if not (text.isascii() and text.isdigit() and int(text) >= 1):
        raise argparse.ArgumentTypeError("must be a whole number of 1 or more")
    return int(text)


def _add_commands(sub: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    """BR-14: one subparser per command, each with `--account`."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--account", help="proton-cli profile (default: env, else 'default')"
    )

    def add(name: str, handler: Handler, text: str) -> argparse.ArgumentParser:
        parser = sub.add_parser(name, parents=[common], help=text, description=text)
        parser.set_defaults(handler=handler)
        return parser

    add("discover", _discover, "print live filters in the declared format")
    add("check", _check, "validate declared files offline; lists every issue")
    add("plan", _plan, "diff declared against live; changes nothing")
    add("apply", _apply, "write the plan to Proton after a snapshot")
    p = add("import", _import, "write live filters or .sieve files to declared files")
    p.add_argument("name", nargs="?", help="import only this live filter")
    p.add_argument("--sieve", nargs="+", metavar="FILE", help="import .sieve files")
    p.add_argument("--force", action="store_true", help="overwrite differing files")
    p = add("backup", _backup, "snapshot live filters")
    p.add_argument("--keep-days", type=_whole_number, help="keep snapshots this young")
    p.add_argument("--keep-last", type=_whole_number, help="keep the newest N")
    p = add("backup-diff", _backup_diff, "compare two snapshots")
    p.add_argument("a")
    p.add_argument("b")
    p = add("restore", _restore, "return live filters to a snapshot")
    p.add_argument("backup", nargs="?", help="path or name; default: latest")
    p = add("apply-retroactive", _apply_retroactive, "run a filter on existing mail")
    p.add_argument("name")
    p = add("retroactive-status", _retroactive_status, "progress of saved runs")
    p.add_argument(
        "ref",
        nargs="?",
        metavar="FILTER|SNAPSHOT",
        help="a filter's recent runs, or one snapshot; default: all recent runs",
    )
    add("retroactive-audit", _retroactive_audit, "count messages each filter changes")
    for name in ("apply", "restore"):
        sub.choices[name].add_argument(
            "--yes", action="store_true", help="confirm writes"
        )
    sub.choices["apply"].add_argument(
        "--allow-delete", action="store_true", help="delete live-only filters"
    )


def _parser() -> argparse.ArgumentParser:
    """The top-level parser with `--version` and every command."""
    parser = argparse.ArgumentParser(
        prog="sieve-as-code", description="Proton Mail Sieve filters as code."
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {api.__version__}"
    )
    _add_commands(parser.add_subparsers(dest="command", metavar="COMMAND"))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the exit code (BR-6, BR-15)."""
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 0
    if args.command is None:
        parser.print_help(sys.stderr)
        return 2
    try:
        return int(args.handler(args))
    except ValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except SieveAsCodeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
