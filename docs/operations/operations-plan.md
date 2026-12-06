# Operations plan

`sieve-as-code` runs on the user's machine: there is no service, telemetry or central monitoring. Each topic is documented once; this page points to it and holds the readiness checklist.

## Where to look

| Topic | Document |
|-------|----------|
| Releasing, and handling a bad release | [Releasing](deployment.md) |
| Audit log (the only log) | [Accounts](../user-guide.md#accounts); format in [architecture](../architecture.md#state-on-disk) |
| Detecting drift (`plan` exit codes) | [Exit codes](../user-guide.md#exit-codes) |
| A command refused with a list of file problems | `sieve-as-code check`: [Commands](../user-guide.md#commands), [Declared files](../user-guide.md#declared-files) |
| Restoring filters | [Backup and restore](../user-guide.md#backup-and-restore) |
| A retroactive run failed, or several overlap | [Parallel runs](../user-guide.md#parallel-runs), [Checking progress](../user-guide.md#checking-progress) |
| Switching the Proton account behind a profile | [Accounts](../user-guide.md#accounts) |
| Error messages | [Troubleshooting](../user-guide.md#troubleshooting) |
| A new `proton-cli` version | [Developer guide](../developer-guide.md#a-new-proton-cli-version) |

`proton-cli` is unofficial and is the main outside risk: it or Proton can change without notice.

## Readiness for the first release

| Item | State |
|------|-------|
| Backup before writes, verified restore | Built; covered by unit tests and the live suite |
| Local audit log | Built; covered by unit tests; lines carry `module` and `action` |
| Offline `check` before any Proton call | Built; covered by unit tests |
| User, architecture and developer guides | Written |
| Live and two-account suites on the release commit | Live suite and the two-account isolation tests (read-only; the write round trip skipped) passed on the offline-check code (`a42f785`); the write round trip was not rerun; repeat all on the release commit |
| TestPyPI trial | To do |
| Version 0.1.0; changelog date | Version done; add the date when releasing |
| README ready to be the PyPI page | Done; confirm the rendering in the TestPyPI trial |
| sdist contents decided | Done |
| How Proton treats overlapping runs | Observed: runs accepted while earlier ones were pending. One "another action is in progress" refusal seen, trigger unknown; handle errors when seen again |
| Release published and verified | To do |
