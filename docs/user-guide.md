# User guide

Manage Proton Mail Sieve filters as files: see what will change, apply it, and go back if needed. The [README](../README.md) has the overview; this is the reference.

> **Use at your own risk.** The tool changes the filters of a real mailbox through an unofficial client, and a retroactive run can move years of mail with no way to cancel it. It is provided as is, without warranty (see [`LICENSE`](../LICENSE)). Read every plan, keep the backups, and try it first on an account you can afford to break.

## Contents

[Install](#install) · [First run](#first-run) · [Everyday use](#everyday-use) · [Declared files](#declared-files) · [Commands](#commands) · [Backup and restore](#backup-and-restore) · [Filters on existing mail](#filters-on-existing-mail) · [Accounts](#accounts) · [Configuration](#configuration) · [Python API](#python-api) · [Troubleshooting](#troubleshooting)

## Install

You need:

- Linux or macOS, and Python 3.12 or newer.
- [`proton-cli`](https://github.com/roman-16/proton-cli) 5.7.0 or newer (the `proton` command). 5.7.0 is the tested version. An older one is unsupported: it prints a warning and continues, unless `SIEVE_AS_CODE_STRICT_VERSION=1` makes that an error.

Install the command from the release tag with [`uv`](https://docs.astral.sh/uv/). The package is not on PyPI yet:

```sh
uv tool install git+https://github.com/npozs77/sieve-as-code@v0.1.1
sieve-as-code --version
```

`pip install git+https://github.com/npozs77/sieve-as-code@v0.1.1` in a virtual environment works too, and is the way to use the [Python API](#python-api) in your own project. To work on the code, see the [developer guide](developer-guide.md#setup).

## First run

An *account* is a `proton` profile name. The examples use `personal`.

```sh
proton --profile personal account login     # once per account
proton --profile personal account get       # check: session valid, unlocked
export SIEVE_AS_CODE_ACCOUNT=personal

sieve-as-code backup                        # keep a copy of what you have now
sieve-as-code import                        # live filters -> local files
sieve-as-code plan                          # expect: outcome: clean
```

`backup` and `import` change nothing in Proton. Your filters are now in `~/.config/sieve-as-code/personal/`. Putting that directory under version control gives you a history of your filters. Filter scripts often contain addresses, so keep such a repository private.

## Everyday use

1. Edit the files.
2. `sieve-as-code plan` and read every line.
3. `sieve-as-code apply --yes`.
4. `sieve-as-code plan` again. It should say `outcome: clean`.

If you also edit filters in Proton's web interface, `plan` shows the difference. To keep the web version, run `import --force`, which overwrites the differing local files. To keep your files, run `apply --yes`.

## Declared files

```
~/.config/sieve-as-code/<account>/
├── filters/<any name>.yaml    one filter per file
├── order.yaml                 order in which Proton runs the filters
└── account.id                 written by the tool
```

An example with two filters. `filters/receipts.yaml`:

```yaml
name: receipts
raw_sieve: |-
  require ["fileinto"];
  if header :contains "subject" "receipt" { fileinto "Receipts"; }
```

`filters/newsletters.yaml`:

```yaml
name: newsletters
raw_sieve: |-
  require ["fileinto"];
  if address :domain "from" "news.example" { fileinto "Newsletters"; }
enabled: false   # optional, default true
```

`order.yaml` lists the filter names in the order Proton runs the filters on mail, here `receipts` before `newsletters`:

```yaml
sequence:
  - receipts
  - newsletters
```

Rules:

- A filter is identified by `name`, not by its file name. **A rename is a delete plus a create.**
- Only the keys `name`, `raw_sieve` and `enabled` are allowed. Filter files must end in `.yaml`.
- Names must be unique, and `order.yaml` must list every filter exactly once.
- The script is your Sieve, sent to Proton as written.
- When the tool writes a file, it turns tabs into spaces and removes trailing whitespace. Comparisons ignore these differences too.
- When the tool names a file, it replaces `/`, `\` and a leading `.` with `_`, and adds ` (1)`, ` (2)` and so on if two names would collide, including names that differ only by case.

`sieve-as-code check` lists every problem in your files at once, one per line as `<file>: <field>: <problem>`, with no call to Proton; `plan`, `apply`, `import` and `apply-retroactive` run it first. It checks for unbalanced braces or brackets, unterminated strings or comments, and these commands or tags used without their `require`:

| Used | Needs |
|------|-------|
| `fileinto`, `reject`, `ereject`, `vacation`, `include` | the extension of the same name |
| `set` | `variables` |
| `addflag`, `setflag`, `removeflag` | `imap4flags` |
| `:copy`, `:regex` | `copy`, `regex` |

This is not a full Sieve check: Proton has the last word. In every filter, enabled or not, each `fileinto` target must also be a plain quoted string. After an unterminated string, comment or `text:` block the rest of that script is not judged.

## Commands

Every command accepts `--account NAME` and prints the account and its fingerprint first (a short code that identifies the Proton account). `sieve-as-code COMMAND --help` lists the options.

| Command | What it does | Changes |
|---------|--------------|---------|
| `discover` | Prints your live filters in the file format | nothing |
| `import [NAME] [--force]` | Writes live filters, or one of them, to local files | local files |
| `import --sieve FILE... [--force]` | Turns `.sieve` files into filter files, named after each file | local files |
| `check` | Validates your files offline and lists every problem; prints no account line, only the problems | nothing |
| `plan` | Shows how Proton differs from your files | nothing |
| `apply [--yes] [--allow-delete]` | Makes Proton match your files | **Proton** |
| `backup [--keep-days N] [--keep-last N]` | Saves a snapshot of the live filters | local state |
| `backup-diff A B` | Shows what changed from snapshot A to snapshot B; works offline | nothing |
| `restore [BACKUP] [--yes]` | Returns Proton to a snapshot (default: the latest) | **Proton** |
| `apply-retroactive NAME` | Runs one filter on mail you already have | **your mail** |
| `retroactive-status [FILTER\|SNAPSHOT]` | Lists recent retroactive runs, or shows one | nothing |
| `retroactive-audit` | Counts the messages each enabled filter would change | nothing |

"Nothing" means no change to Proton or your filter files. Commands may still write to the local audit log.

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Refused or failed, or `plan` found differences |
| 2 | Wrong usage or invalid input |
| 130 | Interrupted |

`plan` exits 1 when Proton differs from your files, so a script can use it to detect changes. `check` exits 1 when it lists issues. Every command that reads your files (`plan`, `apply`, `import`, `apply-retroactive`) runs the same check first and, when it finds issues, stops before it calls Proton and exits 2 with the same lines. `backup-diff` exits 0 even when the snapshots differ.

### import

If importing would change an existing local filter or move an entry in your order, nothing is written. For each affected filter, the command shows the script differences (lines marked `-` are in your file, `+` in the incoming version) and any change to `enabled`, plus the order differences if entries move. Run it again with `--force` to accept them. When there is nothing to write, it prints `no changes`.

Filters that exist only in your files are never deleted. Importing a `.sieve` file over an existing filter keeps that filter's `enabled` setting.

### plan and apply

| Line in a plan | Meaning |
|----------------|---------|
| `missing folder:` / `missing label:` | An enabled filter files into something that does not exist yet; `apply` creates it |
| `create:` | A new filter, followed by its script |
| `content:` | The script changes, followed by the differences |
| `enabled:` | The filter is switched on or off |
| `live-only:` | Enabled in Proton but not in your files |
| `reorder:` | The order changes, shown as differences between the two lists of names; always a single entry. A moved filter appears as a removed and an added line |
| `warning:` | The filter uses `vnd.proton.expire`, which makes mail expire |
| `info:` | A filter only in Proton that is already disabled; left alone |
| `renamed:` | Several live filters share a name and are shown numbered (`name`, `name (1)`), the lowest Proton id keeping the plain name, whatever their order; Proton is not renamed |

Without `--yes`, `apply` prints the plan and writes nothing. With it:

1. A snapshot is taken and checked.
2. Changes are written in order: folders and labels, new filters, scripts, on/off changes, live-only filters, order.
3. At the first failure it stops, and reports what was done, what failed and what was not attempted. **There is no automatic rollback**; use `restore`.

A live-only filter is **disabled**, and shown as `disable:` in the plan. With `--allow-delete` it is deleted (`delete:`). This applies to enabled ones only: filters that are already disabled are left in place. Your declared filters run first, in your order.

## Backup and restore

`apply` and `restore` take a snapshot before they write. `backup` takes one when you ask. If nothing has changed since the latest snapshot, no new file is written.

Snapshots are in `~/.local/state/sieve-as-code/<account>/backups/`, readable only by you. They contain your full scripts. A snapshot that was altered or damaged, or that belongs to another Proton account, is refused.

```sh
sieve-as-code restore                      # preview a restore to the latest snapshot
sieve-as-code restore <name or path>       # preview a restore to a chosen one
sieve-as-code restore <name or path> --yes
```

**Restore deletes every filter that is not in the snapshot**, including disabled ones. Each deletion appears as `delete:` in the preview. It does not remove folders or labels. Afterwards it reads Proton again and succeeds only if the filters match the snapshot. It changes Proton only: your local files stay as they are, so check them with `plan`.

Nothing is pruned unless you set a limit, with the options or the [variables](#configuration). `--keep-last N` keeps the N newest snapshots and `--keep-days N` keeps those from the last N days. With both, a snapshot kept by either one stays. The newest is always kept. Only `backup` prunes.

## Filters on existing mail

A filter normally acts once, when mail arrives. `apply-retroactive NAME` runs one filter that is live and enabled in Proton over **mail already in the mailbox**.

- **The whole filter runs.** Every rule applies to every message, so a script with several rules or with `expire` can change far more than you meant. Put what you want to run in its own small filter.
- **The live version runs**, not your local file. The preview warns when they differ.
- **It cannot be cancelled** and may take hours, depending on your mailbox size and Proton's servers.

### The preview

Before asking for confirmation, the command lists each message the run would act on: date, sender, subject, current folder and the actions that would change it, with the [counts](#how-messages-are-counted) first. Messages in Spam are listed too, with `Spam` as their folder, unless the filter starts with [Proton's spam guard](#what-can-be-previewed) containing `return;`; then they are left out and counted. If nothing would change, the command stops there. Work that earlier runs still have to do is shown [separately](#parallel-runs).

To run it, type the filter name and a reason. The reason is saved in the audit log, so leave out anything private. A confirmed run saves each previewed message ID with its planned actions, including folder and label names, as a snapshot. It is kept for at least 10 days; older ones are removed at a later run.

### What can be previewed

| Supported | Details |
|-----------|---------|
| Commands | `require`, `if` / `elsif` / `else`, `stop` and `return` (both end this filter's preview), `fileinto "..."` with no options, `expire "day" "N"` |
| Flags | `addflag`, `setflag`, `removeflag` with `\Seen` or `\Flagged`. Any other flag name is evaluated but changes nothing in Proton; the messages it runs on are counted as no-ops, never as changes |
| Logic | `true`, `false`, `not`, `allof`, `anyof` |
| Tests | `address` and `header` on `from`, `to` and `subject`, with `:is` (the default), `:contains` or `:matches`, and `:comparator` |
| Comparators | `i;ascii-casemap` (the default) and `i;octet` (exact, case-sensitive) are exact. `i;unicode-casemap` is read as a case-insensitive match and marked **approximate**. Any other comparator is not previewable |
| Contact groups | `header :list "from" ":addrbook:personal?label=NAME"`: the group's members are read with `proton contacts groups get` and compared with the sender address, ignoring case. Exact for the moment of the preview. A group `proton` cannot read, or any other `:list` form, makes the filter not previewable |
| Address parts | `:all`, `:localpart`, `:domain` (`address` only) |
| Proton's spam guard | The generated block at the start of a script. With `return;` the preview leaves Spam out; with an empty block, or without the guard, it includes Spam. Verified live on `proton-cli` 5.7.0 for mail moved to Spam with `proton mail messages move`: see [the matrix](#spam-and-the-guard-what-was-verified). Mail Proton itself classed as spam is untested, so a preview where Spam decides the outcome is marked **approximate** |

Limits: a `to` test cannot use `:matches` with `*`, `?` or `\` (a `:matches` key without them is read as `:is`), and a filter can use at most 10 different `to` values; `:localpart` and `:domain` work on `to` but give an upper bound, as the search matches the key anywhere in the address. They are answered by Proton's own recipient search, so such previews are marked **approximate**. That search can lag behind recent moves: right after mail has moved, such a preview may list too few messages, so wait a few minutes before relying on it. Each `fileinto` target must exist.

Anything else, including `keep`, makes the filter **not previewable**, with the reason shown. The tool never guesses. You can still run such a filter, but you get no preview and no snapshot. Status lists the run with its progress unknown.

### Spam and the guard: what was verified

Each cell is a retroactive run of a throwaway filter on a message in Spam, compared with what the preview predicted. Account: a test account; `proton-cli` 5.7.0.

| Spam guard | Star | Move (`fileinto`) | Expire |
|------------|------|-------------------|--------|
| with `return;` | left alone | left alone | left alone |
| empty block | changed | changed | changed |
| none | changed | changed | changed |

All nine agree with the preview. Not tested: mail Proton itself classed as spam (it cannot be arranged without receiving spam, and the listing does not tell it from mail moved by hand), and any other `proton-cli` version. The suite is `tests/live/test_spam_matrix.py`; the [release checklist](operations/deployment.md) repeats it when the tested version moves.

### How messages are counted

The preview, `apply-retroactive` and `retroactive-audit` use one rule. Every message the filter acts on falls into exactly one group:

| Group | Meaning |
|-------|---------|
| would change | An action not yet in place: a move, label, read, star or expiry |
| already there | The filter acts on the message and everything it would do is in place. Counted, not listed |

Two more counts are shown apart: **drafts** (entries that are drafts, included in the groups above) and **no-op flags** (messages a flag action with a name other than `\Seen` or `\Flagged` ran on). Messages in Spam are evaluated unless the filter's spam guard returns (see above); a tool that always leaves Spam out counts fewer. `retroactive-audit` and the preview both leave out what [earlier runs](#parallel-runs) still have pending; the audit shows that number apart as `pending from earlier runs`.

### Parallel runs

You can start a run while others are unfinished. Proton offers no way to ask whether a run is active, and the tool never blocks a run on a guess.

When you preview a filter again, the tool leaves out each action that an earlier run of the same filter **was accepted for and still has pending**:

```
Receipts: 5 messages with new changes
12 more are fully covered by earlier runs
  earlier run 2026-01-15 10:00 UTC  accepted, 12 still pending  (<snapshot>.json)
note: the run still applies the whole filter to all your mail
```

- A message stays listed if it has an action no earlier run covers, for example one you added to the filter since. Only those actions are shown.
- A run that failed, or has no recorded result, covers nothing.
- The tool assumes an accepted run will finish. If one has stalled, you can still run the filter, even when the preview shows nothing new.
- This changes only what is shown and tracked. Proton always runs the whole filter, and removing an action from your filter does not cancel it in an earlier run.
- Only runs saved by this tool, for this account, are counted.

### Checking progress

```sh
sieve-as-code retroactive-status              # runs of the last 24 hours
sieve-as-code retroactive-status Receipts     # only that filter's
sieve-as-code retroactive-status <snapshot>   # one run with its messages, any age
```

The list is numbered. In a terminal you can type a number to see that run, or press Enter to finish; in a script, pass the snapshot name. A run of a filter without a preview shows `progress unknown (no preview)`: it is known only from the audit log. The 24-hour limit applies to this list only; a preview still counts older accepted runs, and names their snapshots. Runs started elsewhere are not listed.

Each run's saved actions are compared with your mailbox as it is now, so editing the filter later does not change what an earlier run tracks. A run shows as `accepted` (`proton` reported success, not that the run finished), `failed`, or `result not recorded`.

| Count | Meaning |
|-------|---------|
| `done` | Messages whose saved actions are all in place |
| `pending` | Messages with an action not yet in place. This does not prove a run is still working on them |
| `gone` | Messages no longer listed |
| `cannot be checked` | A saved folder or label no longer exists, or the run's start time is unknown |

An `expire` action is checked like the others: it is in place when the message expires on or after the run's day plus the filter's days. Snapshots from earlier development versions did not save actions and are listed as not trackable. New matching mail appears in a preview, not in a run's status.

`retroactive-audit` counts an `expire` action as in place when the message expires on or before the filter's days from now, so mail that expired on arrival audits clean; the preview and a run still set the expiry to exactly the filter's days from now. It shows, for each enabled filter, the [counts](#how-messages-are-counted): would change, already there, and drafts, no-op flag messages and messages pending from earlier runs in brackets. Like a preview, it needs a retained snapshot with an `accepted` result to know about an earlier run. It runs nothing.

## Accounts

Each command works on exactly one account, chosen by `--account`, then `SIEVE_AS_CODE_ACCOUNT`, then `default`. Each account has its own files, snapshots and audit log. A name cannot contain `/`, `\` or `..`, or start with `.`.

On first use, the account's fingerprint is saved in `account.id`. If the profile is later signed in to a different Proton account, commands that connect to Proton stop. Delete `account.id` only if you mean to switch that name to the new account.

The audit log, `~/.local/state/sieve-as-code/<account>/audit.log` (or the file in `SIEVE_AS_CODE_AUDIT_LOG`), records writes, checks and refusals. It does not record scripts, senders or subjects. It holds filter names and the reasons you type. Plans and previews printed on screen **do** show scripts, senders and subjects, so take care when sharing output.

## Configuration

Set these as environment variables. The tool does not read a `.env` file by itself; [`.env.example`](../.env.example) is a template for your shell, `direnv` or `uv run --env-file`.

| Variable | Default | Meaning |
|----------|---------|---------|
| `SIEVE_AS_CODE_FILTERS_DIR` | `$XDG_CONFIG_HOME/sieve-as-code`, else `~/.config/sieve-as-code` | Root of your filter files |
| `SIEVE_AS_CODE_STATE_DIR` | `$XDG_STATE_HOME/sieve-as-code`, else `~/.local/state/sieve-as-code` | Root of snapshots and audit logs |
| `SIEVE_AS_CODE_ACCOUNT` | `default` | Account used when `--account` is not given |
| `SIEVE_AS_CODE_PROTON_CLI` | `proton` | Name or path of the `proton` program |
| `SIEVE_AS_CODE_KEEP_DAYS` | unset | Snapshot pruning by age |
| `SIEVE_AS_CODE_KEEP_LAST` | unset | Snapshot pruning by count |
| `SIEVE_AS_CODE_STRICT_VERSION` | unset | `1` makes a `proton-cli` older than the tested version, or one whose version cannot be read, an error (exit 1) before any command runs. Anything else keeps the warning |
| `SIEVE_AS_CODE_AUDIT_LOG` | unset | Absolute path of one audit-log file used instead of `<state root>/<account>/audit.log`. Every account run with it appends to that file, and lines carry no account name, so set one file per account if you need them apart. A relative path or a directory is rejected (exit 2) |

Each account gets its own directory under both roots.

## Python API

```python
import sieve_as_code as sac

result = sac.plan(account="personal")
if result.outcome == "drift":
    report = sac.apply(account="personal", confirmed=True)
    print(report.ok)
```

`sieve_as_code.__all__` is the whole public API; everything else is internal. The first argument is the subject where there is one; pass the rest by keyword. `account=None` works as in the command line. Nothing prompts you.

| Function | Result |
|----------|--------|
| `discover()`, `load_declared()` | `FilterSet` |
| `validate_declared(declared)` | `None`, or raises `ValidationError` |
| `check_declared()` | `CheckReport` (`issues`, `clean`); offline |
| `plan()`, `backup_diff(a, b)` | `PlanResult` |
| `apply(confirmed=, allow_delete=)` | `ApplyReport` |
| `restore(ref=None, confirmed=)` | `RestoreReport` |
| `import_live(name=None, force=)`, `import_sieve_files(sources, force=)` | `ImportReport` |
| `backup(keep_days=, keep_last=)` | `Snapshot` |
| `retroactive_preview(name)` | `RetroPreview` |
| `apply_retroactive(name, confirmed_name=, reason=)` | `RetroReport` |
| `retroactive_status(ref=None)` | `RetroStatusReport` |
| `retroactive_audit()` | `RetroAudit` |

A `ValidationError` for your files carries every problem in `error.issues`. A refused or partly failed write does not raise: check `report.ok`. Other errors raise a subclass of `SieveAsCodeError`, such as `ValidationError`, `ClientError` or `BackupError`.

Versions follow semantic versioning. Until 1.0 the API and command options may still change, with an entry in the [changelog](../CHANGELOG.md).

## Troubleshooting

| Message | What to do |
|---------|------------|
| `cannot find ... proton` | Install `proton-cli`, or set `SIEVE_AS_CODE_PROTON_CLI` |
| `not signed in or refused` | Run the `account login` command shown in the message |
| `now belongs to a different Proton account` | Check which account the profile is signed in to; see [Accounts](#accounts) |
| `filters directory ... not found` | Run `import` first, and check the account name |
| `'sequence' is missing filter` / `lists unknown filter` | Make `order.yaml` match your filter files |
| `needs require "..."` | Add the `require` line to that script |
| `Proton will not have another filter running` | Your plan's active-filter limit is reached. The new filter can exist anyway, turned off: check with `plan` before trying again |
| `checksum mismatch` | The snapshot was changed or damaged; use another one |
| A retroactive run `failed` | The message is the one from `proton`. See [Checking progress](#checking-progress) before trying again |
| `proton ... is older than the tested` | A warning only; upgrading `proton-cli` is recommended. With `SIEVE_AS_CODE_STRICT_VERSION=1` it is an error |
