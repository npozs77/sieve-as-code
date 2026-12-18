# Requirement Verification Questions

Maturity: MVP. Source: `concept.md`. All questions answered.

## Functional

### Q1. Declarative source layout
One YAML file per filter plus an order file. Filter fields?
- A) `name`, `raw_sieve`, optional `enabled` only
- B) A plus optional `description`/`tags` metadata
- C) Other

[Suggested]: A
[Justification]: Concept "Scope/In": "`name`, `raw_sieve`, optional `enabled`; order in a separate file."
[Answer]: A — Matches the concept's declarative model; any other key is a load error.

### Q2. Filter identity and rename
- A) Identity is `name`; rename = delete + create (documented)
- B) Identity is a stable local `id`; rename is an update

[Suggested]: A
[Justification]: Concept Model: "identity is `name`"; Roadmap 7: "a rename is a delete plus a create."
[Answer]: A — Identity is `name` alone; duplicate names are rejected on load.

### Q3. Plan scope
What must `plan` report?
- A) Filter create/update/delete, order change (one entry), and folders/labels to create
- B) A only for filters; targets handled silently in `apply`
- C) Other

[Suggested]: A
[Justification]: Concept Model "Targets": "listed by `plan` and created by `apply` before any filter write."
[Answer]: A — Plan entries: creates, content changes, enabled changes, deletes, one reorder entry, missing targets.

### Q4. Live-only filters (exist in Proton, not locally)
- A) `plan` shows them as deletes; `apply` deletes them (MVP), override flag deferred
- B) `apply` refuses to delete live-only filters without an explicit flag from day one
- C) `plan` shows them; `apply` never deletes them

[Suggested]: B
[Justification]: Roadmap 6 ("Refuse to drop live-only filters without an explicit override") and the concept's "mistakes land on the real mailbox" stance; pulling it into MVP is cheap and safer than A. Roadmap 5 (disable instead of delete) stays post-MVP.
[Answer]: B — A live-only filter is never deleted by default: `plan` shows it, `apply` refuses to drop it without an explicit override (Roadmap 6). See Q17 for disable-instead-of-delete.

### Q5. `import` behaviour
- A) Write one YAML per live filter plus the order file into an empty/new directory; refuse to overwrite existing files
- B) A, with overwrite behind `--force`
- C) Also read other tools' `.sieve` files (Roadmap 8) in MVP

[Suggested]: A
[Justification]: Safety Patterns rule "check existence before overwriting"; Roadmap 8 is explicitly later.
[Answer]: B — Import refuses to overwrite differing local files unless `--force`, showing the local-vs-live diff; local-only filters are never deleted.

### Q6. Backup and restore
- A) Snapshot JSON (content, `enabled`, order) auto-written before every write; `restore` takes a snapshot path, shows a plan, requires `--yes`, then verifies by re-reading live state
- B) A, plus checksums and format version (Roadmap 4) in MVP
- C) Other

[Suggested]: B
[Justification]: A matches Safety defaults ("`restore` returns to one and verifies"). B adds a format version field only; cheap now, painful to retrofit.  Checksums/backup diff stay post-MVP unless you say otherwise.
[Answer]: B — Format version and per-backup checksum verified on read, plus backup-to-backup diff (Roadmap 4), in MVP.

### Q7. Retroactive run (`filters apply`)
- A) In MVP: preview of affected messages (Sieve subset), Spam excluded, typed filter name + reason, not cancellable, plus status/audit reports
- B) Deferred to post-MVP

[Suggested]: A
[Justification]: Concept Scope/In lists "Retroactive runs ... behind a preview and a typed confirmation, plus status and audit reports."
[Answer]: A — Preview, typed filter name + reason, Spam excluded, saved preview snapshot (10-day retention), status and audit reports.

### Q8. Unpreviewable filters in a retroactive run
When a filter uses Sieve outside the supported subset:
- A) Report "not previewable"; refuse to run unless the user passes an explicit extra flag
- B) Report "not previewable" and allow the typed confirmation to proceed
- C) Refuse always

[Suggested]: B
[Justification]: Concept Constraints: "reported as not previewable, never guessed"; the typed confirmation already gates the run. Pick A if you want a second barrier.
[Answer]: B — An unsupported preview is reported as not previewable, never guessed, and the typed confirmation still gates the run.

## Non-functional

### Q9. `proton-cli` version policy
- A) Hard-fail at startup outside the tested range (documented)
- B) Warn outside the range, proceed for read-only commands, hard-fail for writes
- C) Warn only

[Suggested]: B
[Justification]: Concept Constraints: "State the tested version range; check the version at startup." Read-only `discover`/`plan` carry no write risk.
[Answer]: C — Tested version range documented; outside it, warn on stderr (detected vs tested) and continue, never hard-fail on version. Unparseable output or a rejected command still fails loudly as a `proton-cli` error. Unreadable version: warn and continue.

### Q10. Audit log
- A) Append-only local file, one line per check/write: timestamp, command, filter names, counts, outcome; never Sieve content
- B) A, with stdout/stderr of `proton-cli` captured as well

[Suggested]: A
[Justification]: Concept Scope/In: "names and counts, never Sieve content"; raw CLI output could leak content.
[Answer]: A — JSONL: timestamp, kind (write|check), outcome (clean|drift|invalid), detail with names and counts. Never Sieve content.

### Q11. Configuration and secrets
- A) Env vars only (path to `proton-cli`, filters dir, backup dir, audit log path); no secrets handled — session lives in `proton-cli`
- B) Env vars plus a config file

[Suggested]: A
[Justification]: quality-simplicity rule "No config systems for <10 values"; Concept Constraints: `proton-cli` "stores a session on disk", so this tool holds no credentials.
[Answer]: A — No `.env` loader (Q22). Paths come from environment variables; no credentials are held (the session lives in `proton-cli`). Variable names to be set in requirements.

### Q12. Python version and packaging
- A) Python 3.12+, `uv`, `pyproject.toml`, console script entry point, pinned deps
- B) Python 3.11+, plain pip/venv
- C) Other (state version)

[Suggested]: A
[Justification]: Concept Open items: "Python version and packaging (`uv`)." Python conventions require pinned versions and a venv.
[Answer]: A — Python >=3.12 (supported until 2028-10-31); tested on 3.12–3.14. uv, pytest, Hypothesis, pinned deps.

### Q13. Package and CLI names
- A) Package `sieve_as_code`, CLI `sieve-as-code`
- B) Package `sieve_as_code`, short CLI alias as well
- C) Other (state names)

[Suggested]: A
[Justification]: Concept Open items lists names as undecided; `sac` is taken (Homebrew Seismic Analysis Code, PyPI Semantic Audio Companion); `sieve-as-code` is free on PyPI.
[Answer]: A — Package `sieve_as_code`, CLI `sieve-as-code` (`sac` is taken on Homebrew and PyPI).

### Q14. Library surface
Profile says `cli` + `library`. What is the public library API?
- A) Documented functions for load/validate, plan, apply, backup, restore (the CLI is a thin wrapper)
- B) Library is internal only; only the CLI is a supported interface
- C) Other

[Suggested]: A
[Justification]: Profile `artifact_type: [cli, library]`; programs import the package at a pinned version (FR-CLI.2).
[Answer]: A — Documented functions for load/validate, plan, apply, import, backup, restore are the supported API; the CLI wraps them.

### Q15. Test strategy
- A) pytest + Hypothesis for parsing/validation/plan logic; `proton-cli` mocked at the subprocess boundary only; no live-account tests in CI
- B) A, plus an opt-in live-account smoke test run manually

[Suggested]: A
[Justification]: Concept: "no staging account"; python-conventions make Hypothesis the default for business logic; testing rules allow mocking external boundaries only.
[Answer]: A — pytest + Hypothesis; `proton-cli` reached only through one subprocess-boundary module. Optional manual smoke test against a free account (Q18).

### Q16. Repo specs (concept open item)
Where do the SDD specs live for this public repo?
- A) `docs/` committed in this repo (lean)
- B) `docs/` kept untracked/private; only code and README published

[Suggested]: A
[Justification]: Concept Open items asks for lean, public specs here.
[Answer]: A — `docs/` committed in this repo.

## Scope

### Q17. Roadmap items in MVP
Concept Roadmap 2–8 are all feasible now and cheaper to design in than to retrofit. Include them?
- A) All of 2–8: per-filter size limit check in validation (2); plan flags destructive Proton extensions such as `vnd.proton.expire` (3); backup checksums, version, backup diff (4); live-only filters disabled instead of deleted, deletion only via explicit override with a verified backup (5, 6); rename documented as delete + create (7); `import` reads plain `.sieve` files (8)
- B) A minus item 8 (`.sieve` import) and item 5
- C) Other

[Suggested]: A
[Justification]: Items 2, 3, 4, 6, 7 are validation, plan output, or format decisions that change data shapes if added later. Item 5 uses the existing enable/disable operations. Item 8 is the largest; it is an import path only and does not affect the core model. Roadmap 1 (extraction) is the build itself, not a requirement.
[Answer]: A — Roadmap 2–8 all in MVP.

### Q18. Multiple accounts
The tool must manage filters for several Proton accounts (for example a Duo/family plan). How is an account identified and kept apart?
- A) Account = `proton-cli` profile; one account per command via `--account`/env; per-account directories under two root env vars; per-account audit log; snapshots record the account
- B) A single config file listing accounts and their paths
- C) One run may act on several accounts (`--all`)

[Suggested]: A
[Justification]: `proton-cli` already isolates sessions by `--profile`, so the tool adds no credential handling. Directories by convention avoid a config file (quality-simplicity: fewer than 10 values). One account per command keeps every confirmation unambiguous; `--all` multiplies the blast radius and can be added later without breaking A.
[Answer]: A — as suggested. A free account is usable for manual smoke tests (Q15 option B); its one-filter limit means it cannot exercise reorder.

### Q19. Live testing with throwaway filters
Live behaviour cannot be faked. How is it tested?
- A) Opt-in smoke suite that creates and deletes throwaway filters on a chosen account; no runtime staging inside the tool
- B) A, and `apply` also stages every write against a disposable filter first
- C) No live tests

[Suggested]: A
[Justification]: Throwaway filters are the established way to test against Proton. Staging inside `apply` only proves the subprocess call fires, adds extra writes to a real mailbox on every run, and cannot validate the real change (a retroactive run especially). The suite can also measure the per-filter size limit (FR-DECL.6).
[Answer]: A — as suggested.

### Q20. Binding files and snapshots to the real Proton account
A profile name is a local label; `proton account login` can attach a different Proton account to it. How are files and snapshots bound to the right mailbox?
- A) Profile name only
- B) Fingerprint of the Proton account `id`, stored in a marker file and in snapshots; mismatch refuses
- C) Store the email

[Suggested]: B
[Justification]: The `id` is opaque and stable; a 12-hex SHA-256 prefix reveals nothing and still catches a re-pointed profile. Storing the email would put personal data into a committed directory.
[Answer]: B — as suggested. The marker is created on first use (trust on first use).

### Q21. Live-only filters, restore and reorder
How do live-only filters (present in Proton, absent locally) behave across plan, apply, restore and reorder?
- A) Apply disables them (FR-APPLY.5); an already-disabled one is informational in `plan`; restore deletes filters created after the backup after writing its own pre-restore snapshot; reorder compares only filters present on both sides and names the declared filters, leaving the rest after them
- B) Treat them as drift every run
- C) Restore also only disables

[Suggested]: A
[Justification]: A keeps a second `apply` a no-op (NFR-REL.1) and lets restore reach an empty diff (FR-BAK.4). Reorder semantics are `proton-cli`'s own: "Name the filters that should run first, in order; the rest keep the order they are in."
[Answer]: A — as suggested.

### Q22. `.env` loader
- A) No loader; ship `.env.example`; users load it with `direnv`, `uv run --env-file`, systemd or their shell
- B) Built-in loader reading a `.env` file

[Suggested]: A
[Justification]: Every environment already has a loader; a built-in one needs a lookup location that can silently change which account or directory a write targets, plus parsing edge cases.
[Answer]: A — as suggested.

### Q23. Retroactive run when declared differs from live
- A) Warn in the preview that the run uses the live script; do not block
- B) Refuse until `apply` has made live match declared
- C) Say nothing

[Suggested]: A
[Justification]: The run acts on the live script, and the preview is built from it, so the preview is accurate; the typed confirmation already gates the run. Blocking would stop a deliberate run of a live filter while other filters are drifting.
[Answer]: A — as suggested.

### Q24. Default directories and platforms
- A) Defaults follow XDG: filters under `$XDG_CONFIG_HOME/sieve-as-code` (else `~/.config/sieve-as-code`), state under `$XDG_STATE_HOME/sieve-as-code` (else `~/.local/state/sieve-as-code`); the env vars override; Linux and macOS only, Windows unsupported
- B) No default; the env vars are required
- C) One default root under `~/.local/share`

[Suggested]: A
[Justification]: XDG is the Linux convention (also used by gh and uv on macOS) and splits user-authored files (config) from generated ones (state), in a few stdlib lines with no `platformdirs` dependency (NFR-DEP.1).
[Answer]: A — as suggested; Windows unsupported.

### Q25. Proton's diagnostic in error messages
- A) A terminal error includes the first line of `proton`'s stderr (capped at 200 characters); the audit log and logs never do
- B) Error messages never include `proton` output

[Suggested]: A
[Justification]: That line is `proton`'s only reason for rejecting a script (FR-APPLY.4) and the only way an operator can fix it; a cap limits length, not content, so the safeguard is where it goes: the terminal, never a file.
[Answer]: A — as suggested.

### Q26. Plan-time Sieve structure check
- A) `plan` and `apply` validate script structure locally (certain errors only); Proton stays the authority
- B) Scripts stay opaque; Proton's rejection at write time is the only check

[Suggested]: B
[Justification]: Live check against `proton` 4.3.0: all bad scripts (missing brace, missing `require`, unknown extension) fail only at create with `[HTTP 400] 2001: Invalid filter representation` and no detail, and `--dry-run` accepts them, so a bad file means a half-applied run (FR-APPLY.4). A full Sieve grammar would duplicate Proton's, so the local check is limited to errors that are certain, never rejecting what it cannot prove wrong.
[Answer]: A — the user expects `plan` to report format issues, as `terraform plan` does.

### Q27. Live filters that share a name
- A) Number them like downloaded files (`x`, `x (1)`, `x (2)`) in discover, plan, backup and import, and report each rename
- B) Treat duplicates as an error everywhere

[Suggested]: B
[Justification]: Live test with two throwaway filters: Proton accepts two filters with one name, so duplicates can arise outside this tool. An error would also stop `backup`, and with it `apply` and `restore`, which depend on a snapshot first (FR-BAK.1, FR-BAK.4). `proton-cli` has no rename, so a live rename would be delete plus create (FR-DECL.4); numbering only changes how the tool names them.
[Answer]: A — the user chose download-style numbering with the renames reported.

### Q28. Matching and kind of `fileinto` targets
- A) Case-insensitive; folders match by full path, labels by name; `/` or a missing parent of one means folder, otherwise label
- B) Exact match on names and paths; kind left to `apply`

[Suggested]: B
[Justification]: A live probe shows Proton accepts any `fileinto` target when a filter is created, so a wrong or mis-cased name fails silently. The existing account uses both folders (nested, by path) and labels, and a filter written `Order` works against the label `order`; exact matching would list it missing and `apply` would create a duplicate. A nested folder's bare name must not satisfy a plain target, since the script names the path.
[Answer]: A — the user confirmed, following the behaviour of the earlier tool.

### Q29. Shape of the public API
- A) Keyword-only, account-resolving functions; internals private; `__all__` is the only public surface; internal modules underscore-prefixed
- B) Expose `AccountPaths`, `connect` and the client as part of the API

[Suggested]: A
[Justification]: A library caller of `plan(paths, client)` would need `account_paths` and `connect` just to start, and those would become frozen API: the backend, the on-disk layout or the checks could never change without a breaking release. Keyword-only parameters, additive results and a single declared surface let the tool grow in 0.x and 1.x without breaking callers; the cheapest time to make modules private is before the first release.
[Answer]: A — the user agreed; the module rename happens in Unit 9.

### Q30. Identical backups and retention
Frequent scheduled backups of unchanged filters pile up identical files. What does `backup` do when nothing changed, and how are old snapshots removed?
- A) Skip when live equals the latest valid snapshot (also for the `apply` and `restore` snapshots); optional retention by newest N and/or days, configured by environment variables with CLI flags overriding, off by default
- B) Always write; the user deletes old files
- C) Prune by default

[Suggested]: A
[Justification]: Filters change rarely, so a skip keeps the history to real changes and makes "keep the last N" mean N distinct states; an identical snapshot is as good a restore point. Deleting is destructive, so it stays opt-in.
[Answer]: A — the user proposed it; the skip applies to the `apply` and `restore` snapshots too; retention by environment variables.

### Q31. Proton's generated spam guard in the retroactive preview
Real-account acceptance found that most filters the Proton web UI generates open with a guard (`if allof (environment :matches "vnd.proton.spam-threshold" "*", spamtest :value "ge" :comparator "i;ascii-numeric" "${1}") { return; }`), which the preview subset rejects, so those filters were reported not previewable (FR-RETRO.2). What does the preview do with it?
- A) Recognise exactly that guard at the start of the script, with a `return;` block or an empty block, and ignore it; every other use of `environment`, `spamtest` or `return` stays unsupported
- B) Leave it unsupported
- C) Support `environment`, `spamtest` and `return` in general

[Suggested]: A
[Justification]: The preview already excludes Spam (Unit 8 BR-4), so the guard cannot change which messages are listed, and an empty block changes nothing at all. Matching the exact shape keeps "never guessed" intact; general support (C) is a larger evaluator for no observed need.
[Answer]: A — found by running `retroactive-audit` on a real account; the user approved the change (Gate 3).

### Q32. What `plan` shows and how it exits
The first plan output listed changed filters by name only and `plan` exited 0 on drift. The tool it replaces printed each script change as a diff and exited non-zero when anything differed. Which behaviour does `plan` have?
- A) Feature parity: show the script of each created filter and a unified diff of each content change (also in the `apply` and `restore` plans), and exit 1 on drift
- B) Names only, exit 0 on drift, with a later `--check` option
- C) Diff only; keep exit 0

[Suggested]: A
[Justification]: A write cannot be reviewed before `--yes` without seeing what changes, and an unattended run needs a failing exit on drift without an extra option. Script text goes to the terminal only; the audit log stays free of it (NFR-SAFE.2).
[Answer]: A — the user asked for feature parity in 0.1.0 and approved the change (Gate 3).

### Q33. Defect: the restore plan hid deletions
Found by running `restore` on a real account (Unit 9 acceptance). `restore --yes` deletes every live filter the backup lacks, but the plan it showed carried the plain diff: a filter created after the backup and disabled appeared only as `info: … live-only and disabled` under `outcome: clean`, and an enabled one as `live-only`, a name that does not say what happens. FR-BAK.4 requires the deletions to be shown in the plan. What does the plan show?
- A) The report carries the plan that will run: every deletion is an entry, `informational` is empty, and the CLI names the action: `delete: NAME` in `restore`, `disable: NAME` (`delete: NAME` with `--allow-delete`) in `apply`
- B) Keep the diff and add a warning line
- C) Leave as is

[Suggested]: A
[Justification]: A restore that deletes what the plan calls clean can destroy a filter the user only disabled after the backup. Showing the executed plan makes the output the single source of what will happen (NFR-SAFE.1).
[Answer]: A — a gap (the product missed what FR-BAK.4 already says), fixed in Unit 6 `restore` and Unit 9 rendering; approved with Gate 6.

### Q34. A second retroactive run while one is in progress
Found on a real account: a run over a whole mailbox (about 12,400 messages) took a long time, and a second run during it waited inside `proton`, which kept retrying, and then failed with a raw HTTP 409. How long a run takes depends on the mailbox and on Proton's load, so no duration is promised. `proton-cli` offers no "is a run active" query. What does the tool do?
- A) The preview states Proton's status. A run is refused at once when the newest retroactive snapshot is under 24 hours old and still has messages pending, and an HTTP 409 is reported plainly. No queue
- B) Queue the run and start it when Proton is free
- C) Leave the raw error

[Suggested]: A
[Justification]: "Recent snapshot with pending messages" is a good signal, not proof, so the 409 message stays as the fallback and the window bounds a wrong refusal. A queue would run on a changed mailbox with a stale confirmation, against the typed-confirmation rule (NFR-SAFE.1); a later `--wait` that re-shows the preview and asks again is a roadmap candidate.
[Answer]: A — the user asked for the check to be part of the preview and approved the change (Gate 3).

### Q35. Defect: a refused import showed no differences
Found while checking the user guide against the code. FR-DISC.2 requires a refused `import` to print the local-vs-live diff. It printed only the names of changed filters, and nothing when the refusal was for the order, so the user could not see what `--force` would overwrite. What does `import` print?
- A) For each changed filter, a unified diff of the script and the new `enabled` value; for a moved order entry, the old and new sequence. Printed whether the import is refused or forced
- B) Keep names only and weaken FR-DISC.2

[Suggested]: A
[Justification]: `--force` overwrites local edits, so what it overwrites must be visible first. Script text on the terminal is already accepted (RVQ-Q32); errors and the audit log stay free of it (NFR-SAFE.2).
[Answer]: A — a gap (the product missed what FR-DISC.2 already says), fixed in Unit 7 and Unit 9; user: "we can go with your recommendation".

### Q36. Readable order changes, and an import with nothing to do
Found on a real account: an order change printed both full sequences, one line each, so two swapped names among 11 filters were hard to find; and an `import` with nothing to write printed only the account line. How should both read?
- A) An order change is a unified diff of the two sequences, like a script change, still one entry (FR-PLAN.2), in every command that shows one; an `import` that writes nothing says `no changes`
- B) Leave both as they are

[Suggested]: A
[Justification]: The diff shows what moved, in the form the user already reads for scripts; silence does not tell success from a skipped step.
[Answer]: A — the user asked to fix both now and approved the change (Gate 3).

### Q37. Defect: the busy check stated what it could not know
Found on a real account. During a run started outside this tool the preview said `ready`. A confirmed second attempt got no answer, and the next preview then reported that attempt as an earlier run in progress, because its snapshot is saved before the call (it would have blocked the filter for up to 24 hours had nothing else been running). `proton-cli` offers no "is a run active" query, so neither verdict of Q34 can be known. What does the tool report?
- A) Recorded facts only: no verdict and no blocking; the preview says it cannot be known, shows the last attempt's recorded result (accepted, refused, not confirmed, not recorded) with how many of its messages still match, and points to `retroactive-status`
- B) Keep the check and delete the snapshot after a refusal
- C) Remove the feature, keeping only the error messages

[Suggested]: A
[Justification]: A clear refusal is only one way an attempt fails; after a timeout the outcome is unknown, so B still guesses. Proton is the one that knows whether it accepts a run. Replaces the choice of Q34.
[Answer]: A — the user asked to keep to what is known and approved the change (Gate 3).

### Q38. Parallel retroactive runs
Observed on a real account: retroactive runs ran in parallel, and runs were accepted while earlier ones still had messages pending, so the expectation in Q34 and Q37 that Proton refuses a second run is withdrawn; one refusal was seen once, with an unknown trigger. A second run of the same filter listed the first one's pending messages again, there with fewer actions each, and only the latest run's status was reachable without naming a snapshot. How does the tool handle runs?
- A) Parallel runs are normal and an accepted run is assumed to finish. The preview leaves out each action an accepted earlier run of the filter still has pending; snapshots keep the planned actions; status covers every saved run. A run with nothing new stays possible. No special handling of errors until they are seen again
- B) The same, excluding whole messages by id
- C) Keep one tracked run

[Suggested]: A
[Justification]: Excluding by id hides an action added to the filter between two runs. Blocking a run with nothing new would trap the user behind a stalled one. `filters apply` always runs the whole filter, so exclusion changes only what is shown and tracked. Replaces Q37 where it speaks of a refusal; its no-verdict choice stands.
[Answer]: A — the user asked for the redesign and approved the change (Gate 3).

### Q39. Which runs does status list?
With several runs saved, listing all of them buries the current ones; a run of a filter the preview cannot evaluate saves no snapshot and was not listed at all; and a filter using `return` outside the spam guard, seen on a real account, was not previewable. What does `retroactive-status` show?
- A) Runs of the last 24 hours, all or one filter's, numbered, with a number prompt on a terminal; a snapshot name opens any run. Runs without a preview come from the audit log with unknown progress. The preview supports `return`, which in one filter evaluated alone ends it as `stop` does
- B) Every saved snapshot

[Suggested]: A
[Justification]: Runs older than a day are rarely checked. The audit log is the only record of an unpreviewed run. Preview coverage (Q38) keeps no 24-hour limit, or a run unfinished after a day would stop counting.
[Answer]: A — the user asked for the filter, the 24-hour list and the choice, and approved the change (Gate 3).

### Q40. Defect: a filter id starting with a dash could not be updated or deleted
Found in a live test on a test account. Proton's ids are random and can start with `-`; `proton` then reads that id and everything after it as arguments. The client put `--sieve -` and `--yes` after the id, so for such a filter a content change in `apply`, and a delete in `restore` or `apply --allow-delete`, failed without changing it. How is this fixed?
- A) Pass flags before the id: `update --sieve - ID`, `delete --yes ID`
- B) Reject ids that start with `-`

[Suggested]: A
[Justification]: The ids are valid and Proton chooses them, so B would leave filters the tool itself created unmanageable. A needs no special case.
[Answer]: A — a gap (the product missed what FR-APPLY already says), fixed in Unit 2; user: "fix it".

### Q41. Defect: with almost-all-mail on, Spam and Trash dropped out of the message listing
Found in a live test on a test account with `proton-cli` 5.6.0: with the account's `almost-all-mail` setting on, `messages list --folder all` leaves Spam and Trash out (5.0.0 and later, per its release notes). The preview and audit then miss Trash messages, which FR-RETRO.1 covers, `retroactive-status` reports messages now in Trash or Spam as gone, and the spam count reads 0. Recipient searches (`--to`) behave the same. How is the whole mailbox read?
- A) Always list `all`, `spam` and `trash` and merge by id, for plain listings and recipient searches
- B) Read the setting and add the two folders only when it is on
- C) Ask the user to turn the setting off

[Suggested]: A
[Justification]: A needs no setting read and no version switch. With the setting off the extra rows are duplicates, which merging removes. B depends on a read that `proton-cli` 4.3.0 does not offer as a command; C changes what the user sees in Proton. Limits: the three reads are not one snapshot, and Proton's recipient search was seen to lag a move (current again 2 minutes later in one test), so a preview right after mail moves may list too little.
[Answer]: A — the user asked for the fix and approved the change (Gate 3).

### Q42. Defect: two runs could be listed in the wrong order
`retroactive-status` lists a previewed run by its snapshot time, which keeps microseconds, and an unpreviewed run by its audit-log time, which was cut to milliseconds. An unpreviewed run starting within a millisecond after a previewed one could be listed before it, against Unit 9 BR-20 (oldest first). It showed as a test that failed now and then. How is this fixed?
- A) Audit times keep microseconds
- B) Cut snapshot times to milliseconds when ordering, and choose a rule for ties

[Suggested]: A
[Justification]: A compares both times as recorded and needs no tie rule. Unit 1 BR-9 asks for ISO 8601, which allows it, and older log lines still read.
[Answer]: A — a gap, fixed in Unit 1; user: "fix what we can and obvious".

### Q43. Change: the reason shown for a failure, and how long to wait for a retroactive apply
`proton` can print a warning before its `Error:` line, and the client showed only the first line, so the warning could hide the reason. It also retries a busy `filters apply` for about a minute (from its source), longer than the client's 30 s wait; an earlier live test saw the client give up first, so the run was recorded `failed` without Proton's answer. What changes?
- A) Show the `Error:` line, else the first line; wait up to 120 s for `filters apply` only
- B) Show all of stderr; raise the wait for every command

[Suggested]: A
[Justification]: A keeps one capped line (NFR-SAFE.2) and slows no other command. B could print more of `proton`'s output than needed and would delay every report of a hung command. A timeout still does not show whether Proton accepted a run.
[Answer]: A — approved (Gate 3).

### Q44. Change: Spam messages in the retroactive preview
Replaces the "Spam excluded" part of Q7. Live on a test account with `proton-cli` 5.6.0, on messages moved to Spam by hand: a run of a filter without Proton's spam guard changed the Spam message, which the preview had left out; a run of a filter with the guard left it unchanged. The run cannot be cancelled. What does the preview do with Spam?
- A) Leave it out only for a filter whose guard contains `return;`; otherwise, including a guard with an empty block, evaluate and list it
- B) Keep leaving it out and warn that the run may change it
- C) Always evaluate it, marking those a guard may skip

[Suggested]: A
[Justification]: A shows what the run was seen to do. An empty block stops nothing, read from the script; it was not tested live, and listing too much is the safer error. B hides which messages would change. C would save actions that a guarded run was seen not to carry out, which would then stay pending. Untested: mail that Proton itself classed as spam, and moving or expiry actions on Spam.
[Answer]: A — approved (Gate 3).

### Q45. Change: the tested minimum `proton-cli` version
Replaces the version in Q9; its warn-and-continue behaviour stays. A tool that will use this library requires `proton-cli` 5.7.0 or newer, for the fix of roman-16/proton-cli#31 (Pass listings left out vaults they could not read, without saying so). This library does not use Pass. On a test account with 5.7.0, the live smoke suite passed, and so did a retroactive preview and run, without the spam guard, of a star action on a message moved to Spam by hand. What is the tested minimum?
- A) 5.7.0, checked against no other version; an older one is unsupported, warns and continues
- B) 5.7.0, and refuse an older one
- C) Keep 4.3.0 and test both lines

[Suggested]: A
[Justification]: A supports one version line, the one in use. B blocks work for a fix this library does not depend on; a consumer can enforce its own floor. C costs a second round of live tests for no consumer.
[Answer]: A — approved (Gate 3).

### Q46. Change: offline check, all issues in one run, and the audit-log fields
Validation raises on the first fault, and `plan`/`apply` open a session (`proton-cli` calls) before they validate. A consumer of this library also needs one offline command that lists every problem, and an audit log that a tool merging logs from several programs can group by program and action. Four decisions:
1. Where does the check run? A) a `check` command plus first step of plan, apply, import and apply-retroactive, before the session; B) `check` only.
2. Is a `fileinto` target that is not one plain quoted string an error at load? Today only `plan` rejects it, and only for enabled filters. A) yes, for every filter, at load (narrows FR-DECL.7's "never rejects what it cannot prove wrong"); B) no, keep it a plan-time error for enabled filters.
3. What does a failing pre-check exit with? A) 2, as every `ValidationError` today; B) 1.
4. Audit-log shape? A) keep `ts`, `kind`, `outcome`, `detail`; add `module` (`sieve-as-code`) to every line and `action` (the command: `apply`, `restore`, `backup`, `prune`, `apply-retroactive`) to `write` lines only; B) rename `outcome` to `action`; C) no change.

[Suggested]: 1 A, 2 A, 3 A, 4 A
[Justification]: 1 A removes the case of a session opened for files that cannot be applied. 2 A: `plan` already refuses such a target, so the check would otherwise pass files that `plan` then rejects; A moves that refusal into the offline check. The cost is that a disabled filter with such a target is now rejected too. 3 A: `check` is the only command whose job is to report issues, so it alone uses 1; other commands keep their error contract. 4 A is additive: existing lines and `writes()` readers keep working, and a reader that sorts by `ts` and ignores unknown fields can group by `module` and `action`. B would change the meaning of stored lines; C leaves logs ungroupable. Our `ts` has microseconds and our `check` outcomes include `refused`, `audited` and `unchanged`; a merging reader must not validate them.
[Answer]: 1 A, 2 A, 3 A, 4 A — approved (Gate 1).

### Q47. Change: sturdier check output
A review of the check against a stricter reader found four gaps in it: a repeated YAML key is silently merged (last value wins); a filter file with a blank `name` makes the order check report its entry as an unknown filter, a second, misleading issue; a key that is pasted text is echoed whole; and the leak test planted its marker in too few places. What changes?
- A) Report a repeated key; skip the name-based order checks with one line when a file has no usable name; show a key outside `[A-Za-z0-9._-]{1,64}` as `<key>`; test with a marker planted in every value kind
- B) A, and also name order entries by position and use dotted field paths for nested keys
- C) No change

[Suggested]: A
[Justification]: A fixes real mistakes (a copy-pasted `name:` line, a cascading false issue) and closes the one path where arbitrary file text could reach the output. B's positions are harder to act on than the names FR-CHK.4 already allows, and no declared file has nested keys. C leaves them.
[Answer]: A — approved (Gate 3).

### Q48. Change: preview parity and one way of counting
A host project replacing its own previewer found five filters this library cannot preview, and counts that differ on filters with `expire` or `to` tests. Read-only on one real account (17 enabled filters): the host previewed 13, this library 8. Every count difference (four filters, 2 to 494 messages) is exactly the messages whose only remaining action is `expire`: BR-13 never counts them, the host always does; with expiry counted as a change this library gives the host's numbers. The listing does not show expiry, so neither can know whether a message already expires. The constructs: `header :list` on from (contact group), a `:comparator` argument (`i;unicode-casemap` in the wild), a flag action on a non-system name (a no-op in Proton), and a `to` test with `:domain` (the host reads it through the recipient search; this library refused every part but `:all`). The ROADMAP's claim that `:list` is impossible is wrong: group members come from a separate call.
1. Expire-only messages. A) list them in the preview and count them apart from visible changes; the audit shows both counts; B) keep BR-13 (never counted); C) count them as changes, as the host does.
2. Comparator. A) `i;ascii-casemap` and `i;octet` exact, `i;unicode-casemap` as case-insensitive and approximate, others not previewable; B) every comparator as case-insensitive, approximate (the host's way); C) not previewable.
3. `to` with `:localpart`/`:domain`. A) evaluate by recipient search, approximate (an upper bound: a search hit need not match the part); B) keep not previewable.
4. Drafts. A) leave drafts in the entries and report their number as its own count in the audit; B) leave them out of the entries.

[Suggested]: 1 A, 2 A, 3 A, 4 A
[Justification]: 1 A: a run sets expiry on messages that look "done", so reading 0 or 136 where 40 or 630 messages are acted on understates the run behind a typed confirmation; C would call unchanged messages "changes" with no way to know. 2 A is exact where the data allow it; B calls a case-sensitive test case-insensitive. 3 A matches the host and the existing approximate `to` search; B keeps one more filter unpreviewable. 4 A shows the number the host shows without a claim about what Proton does to drafts.
[Answer]: 1 A, 2 A, 3 A, 4 A — approved (Gate 1).

### Q49. Change: host-integration settings (issue #12)
A program that wraps the CLI repeats two things in its own adapter: a version check that refuses an older `proton-cli`, and a choice of where the audit log goes. Both would be opt-in, default unchanged. Settings are environment variables (FR-CLI.3).
1. Strict version mode. A) `SIEVE_AS_CODE_STRICT_VERSION=1`: a version below the tested one, or one that cannot be read, is a `ClientError` (exit 1) before any command; unset, empty or anything else keeps warn-and-continue; B) the same, but an unreadable version still only warns; C) not built.
2. Audit-log location. A) `SIEVE_AS_CODE_AUDIT_LOG=FILE`: one file used by every account run with it, parent directory created as today; unset keeps `<state root>/<account>/audit.log`; B) per-year rotation `audit-YYYY.log` in the state directory; C) not built.
3. Validation of the path. A) a relative path, or one that is a directory, is a `ValidationError` (exit 2) naming the variable; B) any non-empty value is used as given.

[Suggested]: 1 A, 2 A, 3 A
[Justification]: 1 A: a host that must not run against an older version also must not run against an unknown one, and a refusal that cannot be read is the same risk. 2 A is the smaller surface: a host that wants yearly files sets the variable per run, whereas B fixes one rotation rule for everyone. Lines carry no account name, so one file for several accounts cannot be told apart; the host sets one file per account if it needs that. 3 A: a relative path would depend on the working directory, which differs between a scheduler and a shell.
[Answer]: 1 A, 2 A, 3 A — approved (Gate 1).
