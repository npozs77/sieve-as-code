# Operations plan

`sieve-as-code` runs on the user's machine: there is no service, telemetry or central monitoring. Each topic is documented once; this page points to it and holds the readiness checklist.

## Where to look

| Topic | Document |
|-------|----------|
| Releasing, and handling a bad release | [Releasing](deployment.md) |
| Audit log (the only log) | [Accounts](../user-guide.md#accounts); format in [architecture](../architecture.md#state-on-disk) |
| Detecting drift (`plan` exit codes) | [Exit codes](../user-guide.md#exit-codes) |
| Restoring filters | [Backup and restore](../user-guide.md#backup-and-restore) |
| A retroactive run is refused or not confirmed | [While it runs](../user-guide.md#while-it-runs) |
| Switching the Proton account behind a profile | [Accounts](../user-guide.md#accounts) |
| Error messages | [Troubleshooting](../user-guide.md#troubleshooting) |
| A new `proton-cli` version | [Developer guide](../developer-guide.md#a-new-proton-cli-version) |

`proton-cli` is unofficial and is the main outside risk: it or Proton can change without notice.

## Readiness for the first release

| Item | State |
|------|-------|
| Backup before writes, verified restore | Built; covered by unit tests and the live suite |
| Local audit log | Built; covered by unit tests |
| User, architecture and developer guides | Written |
| Live and two-account suites on the release commit | Passed on `38fa1ca`; repeat on the release commit |
| TestPyPI trial | To do |
| Version 0.1.0 and dated changelog | Done |
| README ready to be the PyPI page | Done; confirm the rendering in the TestPyPI trial |
| sdist contents decided | Done |
| A second run during an active one, checked on a real account on the release code | Accepted gap (Gate 6); check at the next real retroactive run |
| Release published and verified | To do |
