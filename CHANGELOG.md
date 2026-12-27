# Changelog

Format: [Keep a Changelog](https://keepachangelog.com). Semver, provisional until 1.0: the 0.x API and CLI options may still change, with an entry here.

## 0.1.1 - 2026-12-27

### Changed

- Expiry is now checked like every other retroactive action (#20). The listing's `expires` field is read; a filter that sets `expire N day` counts a message as changing unless it already expires on the day N days from now, whatever it had (none, shorter or longer). `retroactive-status` reads such an action as done or pending against the run's own day instead of "cannot be checked". The "expiry only" count and note are gone; Python API: `visible` and `expiry_only` are removed from `RetroPreview` and `AuditRow`, `expiry_unchecked` from `RetroStatus`; `MailMessage` gains `expires`. `retroactive-audit` counts an expiry as in place when it is on or before the filter's days from now, so earlier expiries audit clean; the preview and a run use the exact day. A filter without `expire` never reads or changes expiry.

### Fixed

- `retroactive-audit` no longer counts messages that an accepted earlier run still has pending as "would change", the rule `apply-retroactive`'s preview already used (#19). They are shown apart as `N pending from earlier runs`. Python API: `AuditRow` gains `covered`. Without a retained snapshot the output is unchanged; the audit-log line is unchanged.

## 0.1.0 - 2026-12-18

First release.

Proton Mail Sieve filters as code on top of `proton-cli`: declare, plan, apply, back up, restore. Needs `proton-cli` 5.7.0 or newer; the live smoke suite passed on 5.7.0. Tested with Python 3.12, 3.13 and 3.14.

### Commands

- `discover`: print live filters in the declared format. Filters sharing a name are shown as `name`, `name (1)`, …, numbered by Proton's filter id so a name stays with one filter when the order changes; nothing in Proton is renamed. `import`, `plan`, `apply` and `restore` work on such an account: `import` writes both, `plan` after it is clean, `apply` and `restore` change only the filter whose id they name.
- `check`: validate the declared files and the order file offline: no `proton-cli` call, no session, no audit line. Lists every problem, one per line as `<file>: <field>: <problem>`, and nothing else (a repeated YAML key is an issue; a key that is not plain letters, digits, `.`, `_`, `-` shows as `<key>`; a filter file with no usable name skips the order checks that name filters, with one note); exits 0 when clean, 1 with issues. `plan`, `apply`, `import` and `apply-retroactive` run the same check first, before any `proton-cli` call or write, and stop with the same lines (exit 2; `import` and `apply-retroactive` skip an absent filters directory or order file).
- `plan`: diff declared against live without changing anything. Lists missing folders and labels, creates (with their script), content changes (as a unified diff), `enabled` changes, one reorder (shown as a diff of the order, in every command that shows one), and enabled live-only filters; the `apply` and `restore` plans show the same and name what happens to each live-only filter (`disable:`, `delete:`). Exits 1 on drift, 0 when clean. Flags destructive extensions such as `vnd.proton.expire`. The outcome (`clean`, `drift`) is audit-logged.
- `apply [--yes] [--allow-delete]`: shows the plan and refuses to write without `--yes`. Snapshots first, writes only what differs, and stops at the first failure with a report of succeeded, failed and not attempted. Live-only filters are disabled, not deleted, unless `--allow-delete`. A repeat `apply` with no changes writes nothing.
- `import [NAME] [--force]` and `import --sieve FILE…`: write live filters or plain `.sieve` files into the declared files. For differing local files it shows the script, `enabled` and order differences, and refuses without `--force`; it says `no changes` when there is nothing to write. Local-only filters are never deleted.
- `backup [--keep-days N] [--keep-last N]`: snapshot the live filters on demand; writes nothing when live state equals the latest snapshot. Optional pruning by newest N and/or age, from the flags or `SIEVE_AS_CODE_KEEP_LAST` and `SIEVE_AS_CODE_KEEP_DAYS`; the newest snapshot is never removed.
- `backup-diff A B`: the plan-style difference between two snapshots.
- `restore [BACKUP] [--yes]`: returns live filters to a snapshot (default: latest). Takes a snapshot of the current state first and aborts if that fails, deletes filters created after the backup, re-reads live state and succeeds only when it equals the backup.
- `apply-retroactive NAME`: runs one filter on existing mail. Prints a read-only preview first (counts by kind and, per message, date, sender, subject, location and the actions that would change it; a message whose only action left is `expire` is listed with that action; Spam is left out only for a filter whose spam guard returns). Parallel runs are supported: actions that accepted earlier runs of the filter still have pending are left out and those runs named; the run still applies the whole filter and is never blocked on this. It requires the typed filter name and a reason. A confirmed run saves each message's planned actions as a snapshot (10-day retention) and is audit-logged with name, reason and result.
- `retroactive-status [FILTER|SNAPSHOT]`: lists the runs of the last 24 hours, all or one filter's, numbered, with a number prompt on a terminal; runs without a preview show unknown progress. A snapshot name shows one run of any age with its messages: done, pending, gone and what cannot be checked (expiry is never verifiable), against the actions the run saved.
- `retroactive-audit`: per enabled filter, how many existing messages a run would change, with notes for approximate and not-previewable filters. It counts as `apply-retroactive` does: would change, expiry only (the listing cannot show expiry, so a message with only `expire` left is counted apart, not dropped), already there, and drafts and flag no-ops. Python API: `AuditRow` gains `visible`, `expiry_only`, `already`, `drafts`, `noop_flags`; `changes` is now every entry, expiry-only ones included; `RetroPreview` gains `already`, `noop_flags`, `approximate_by` and the derived `visible`, `expiry_only`, `drafts`; `Entry` gains `draft`. The audit-log line is unchanged.
- Every command takes `--account NAME` and prints the account and its fingerprint first. Exit codes: 0 success, 1 refused, failed or a diff remains, 2 usage or validation error, 130 interrupted.

### Host integration

- Two optional environment variables, both off by default: `SIEVE_AS_CODE_STRICT_VERSION=1` turns the warning for a `proton-cli` below 5.7.0, or with an unreadable version, into an error (exit 1) before any command; `SIEVE_AS_CODE_AUDIT_LOG=/abs/file` replaces `<STATE_DIR>/<account>/audit.log` for every account (absolute file path required, else exit 2). Nothing else changes: audit lines keep their fields.

### Safety

- No write to Proton without a plan and `--yes` (or the typed confirmation).
- Snapshots are versioned, checksummed, owner-only and never overwrite an existing file; reading verifies version and checksum.
- Account guard: each account has a fingerprint (first 12 hex characters of a SHA-256 of the Proton account id, never the email). A profile signed in to a different account stops every command, and `restore`, `backup-diff` and `retroactive-status` refuse a foreign snapshot.
- Audit log per account: append-only JSON lines with timestamp, kind, `module` (`sieve-as-code`), outcome and detail, plus `action` (the command) on write lines; names and counts only, never scripts, senders or subjects (the terminal plans do show scripts).
- Scripts reach `proton-cli` on stdin only; sessions are checked before every command and nothing prompts interactively. A `proton-cli` older than the tested 5.7.0 is unsupported: it warns on stderr and continues.
- Error messages carry only one line of `proton`'s diagnostic (its `Error:` line, else the first), capped at 200 characters. A retroactive run waits up to 120 seconds for `proton`, other commands 30 (message listings 120).

### Declared files

- One YAML file per filter (`name`, `raw_sieve`, optional `enabled`) plus an order file; all are validated before any plan or write, with errors naming the file and field.
- Structural checks on scripts: unbalanced braces or brackets, unterminated strings or comments, and extension commands used without `require`, and a `fileinto` target that is not one plain quoted string. Every problem is reported in one run, never the script text. Proton stays the authority on everything else.
- Per account: `<SIEVE_AS_CODE_FILTERS_DIR>/<account>/filters/*.yaml` and `order.yaml`; state in `<SIEVE_AS_CODE_STATE_DIR>/<account>/` (`backups/`, `retroactive/`, `audit.log`). Account names with a path separator, `..` or a leading `.` are rejected.
- Configuration by environment variables only (`.env.example` lists them); there is no `.env` loader.

### Retroactive preview

- Evaluates `address` and `header` tests on from, to and subject (with `:comparator`: `i;ascii-casemap` and `i;octet` exact, `i;unicode-casemap` approximate), `header :list "from"` against a contact group (members read with `proton contacts groups get`, exact), `fileinto`, the `\Seen` and `\Flagged` flags, other flag names as no-ops that change nothing, `expire`, `stop` and `return`, and Proton's generated spam guard. Anything else is reported as not previewable, never guessed, and the typed confirmation still gates the run.
- Recipient (`to`) tests are answered by Proton's recipient search, so those results are marked approximate; `:is` and `:contains` with `:all`, `:localpart` or `:domain`, and `:matches` without wildcards; at most 10 distinct `to` keys per filter.
- One counting rule for `apply-retroactive` and `retroactive-audit`: would change, expiry only, already there; drafts and flag no-ops apart. Before this, a message with only `expire` left was not counted (an expire-only filter showed 0), and a flag with another name made a filter not previewable. A tool that counts `expire` as a change, or leaves Spam out, gets different totals for the same mailbox.

### Python API

- `sieve_as_code.__all__` is the whole public surface: 15 functions (`discover`, `plan`, `apply`, `import_live`, `import_sieve_files`, `backup`, `backup_diff`, `restore`, `retroactive_preview`, `apply_retroactive`, `retroactive_status`, `retroactive_audit`, `load_declared`, `validate_declared`, `check_declared`), frozen result dataclasses and the errors `SieveAsCodeError`, `ValidationError`, `ClientError`, `BackupError`.
- Subjects are positional, everything else keyword-only; each function resolves the account, connects and checks it. Paths and the client are not part of the API. Results only gain fields with defaults.

### Documentation

- User guide, architecture, developer guide and release checklist in `docs/` on GitHub.

### Testing

- Unit tests (including property-based tests) with line coverage enforced; `proton-cli` is faked only at its subprocess boundary.
- Opt-in live smoke suite (`make live`, needs `SIEVE_AS_CODE_LIVE_TEST=1` and `SIEVE_AS_CODE_ACCOUNT`) using only throwaway filters named `sieve-as-code-test-*`, and opt-in two-account isolation tests (`make integration`).

### Known limitations

- Depends on the unofficial `proton-cli`; `--dry-run` is never trusted as proof a push will succeed.
- A rename is a delete plus a create: identity is the filter `name`.
- No automatic rollback; `restore` is the way back.
- The preview models one filter in isolation (as `filters apply NAME` runs it) and not the combined effect of all filters on a new message; other header names, `exists`, wildcard `:matches` on `to`, a comparator other than the three above, and an unreadable contact group make a filter not previewable.
- Retroactive runs cannot be cancelled once started.
- How a run treats Spam was verified live on `proton-cli` 5.7.0 for mail moved to Spam by hand, for each guard (`return;`, empty block, none) and each action (star, move, expire): a returning guard leaves Spam alone, anything else changes it, as the preview says. Mail Proton itself classed as spam is untested, so a preview where Spam decides the outcome is marked approximate (`spam handling`).
- At a plan's active-filter limit `proton` reports a create as failed although the filter can exist, turned off (seen on a free plan with `proton-cli` 5.6.0).
- A preview of a filter with a `to` test relies on Proton's recipient search, which can lag behind recent moves and then list too few messages.
