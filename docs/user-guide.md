# User guide

Manage Proton Mail Sieve filters as files: see what will change, apply it, and go back if needed. The [README](../README.md) has the overview; this is the reference.

> **Use at your own risk.** The tool changes the filters of a real mailbox through an unofficial client, and a retroactive run can move years of mail with no way to cancel it. It is provided as is, without warranty (see [`LICENSE`](../LICENSE)). Read every plan, keep the backups, and try it first on an account you can afford to break.

## Contents

[Install](#install) · [First run](#first-run) · [Everyday use](#everyday-use) · [Declared files](#declared-files) · [Commands](#commands) · [Backup and restore](#backup-and-restore) · [Filters on existing mail](#filters-on-existing-mail) · [Accounts](#accounts) · [Configuration](#configuration) · [Python API](#python-api) · [Troubleshooting](#troubleshooting)

## Install

You need:

- Linux or macOS, and Python 3.12 or newer.
- [`proton-cli`](https://github.com/roman-16/proton-cli) 4.3.0 or newer (the `proton` command). 4.3.0 is the tested version. An older one prints a warning and continues.

Install the command from PyPI with [`uv`](https://docs.astral.sh/uv/):

```sh
uv tool install sieve-as-code
sieve-as-code --version
```

`pip install sieve-as-code` in a virtual environment works too, and is the way to use the [Python API](#python-api) in your own project. To work on the code, see the [developer guide](developer-guide.md#setup).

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

Before any plan or apply, the files are checked for unbalanced braces or brackets, unterminated strings or comments, and these commands or tags used without their `require`:

| Used | Needs |
|------|-------|
| `fileinto`, `reject`, `ereject`, `vacation`, `include` | the extension of the same name |
| `set` | `variables` |
| `addflag`, `setflag`, `removeflag` | `imap4flags` |
| `:copy`, `:regex` | `copy`, `regex` |

This is not a full Sieve check: Proton has the last word. In an enabled filter, each `fileinto` target must also be a plain quoted string.

## Commands

Every command accepts `--account NAME` and prints the account and its fingerprint first (a short code that identifies the Proton account). `sieve-as-code COMMAND --help` lists the options.

| Command | What it does | Changes |
|---------|--------------|---------|
| `discover` | Prints your live filters in the file format | nothing |
| `import [NAME] [--force]` | Writes live filters, or one of them, to local files | local files |
| `import --sieve FILE... [--force]` | Turns `.sieve` files into filter files, named after each file | local files |
| `plan` | Shows how Proton differs from your files | nothing |
| `apply [--yes] [--allow-delete]` | Makes Proton match your files | **Proton** |
| `backup [--keep-days N] [--keep-last N]` | Saves a snapshot of the live filters | local state |
| `backup-diff A B` | Shows what changed from snapshot A to snapshot B; works offline | nothing |
| `restore [BACKUP] [--yes]` | Returns Proton to a snapshot (default: the latest) | **Proton** |
| `apply-retroactive NAME` | Runs one filter on mail you already have | **your mail** |
| `retroactive-status [SNAPSHOT]` | Shows the progress of a retroactive run | nothing |
| `retroactive-audit` | Counts the messages each enabled filter would change | nothing |

"Nothing" means no change to Proton or your filter files. Commands may still write to the local audit log.

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Refused or failed, or `plan` found differences |
| 2 | Wrong usage or invalid input |
| 130 | Interrupted |

`plan` exits 1 when Proton differs from your files, so a script can use it to detect changes. `backup-diff` exits 0 even when the snapshots differ.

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
| `renamed:` | Several live filters share a name and are shown numbered; Proton is not renamed |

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

Before asking for confirmation, the command lists each message that would change: date, sender, subject, current folder and action. Spam is left out of the preview. If nothing would change, the command stops there.

To run it, type the filter name and a reason. The reason is saved in the audit log, so leave out anything private. A confirmed run saves the list of previewed message IDs as a snapshot, kept for at least 10 days; older ones are removed at a later run.

### What can be previewed

| Supported | Details |
|-----------|---------|
| Commands | `require`, `if` / `elsif` / `else`, `stop`, `fileinto "..."` with no options, `expire "day" "N"` |
| Flags | `addflag`, `setflag`, `removeflag` with `\Seen` or `\Flagged` |
| Logic | `true`, `false`, `not`, `allof`, `anyof` |
| Tests | `address` and `header` on `from`, `to` and `subject`, with `:is` (the default), `:contains` or `:matches` |
| Address parts | `:all`, `:localpart`, `:domain` (`address` only) |
| Proton's spam guard | The generated block at the start of a script is ignored |

Limits: `to` tests cannot use `:matches` or an address part, and a filter can use at most 10 different `to` values. They are answered by Proton's own recipient search, so such previews are marked **approximate**. Each `fileinto` target must exist.

Anything else, including `keep`, makes the filter **not previewable**, with the reason shown. The tool never guesses. You can still run such a filter, but you get no preview, no snapshot and no status.

### While it runs

Proton offers no way to ask whether a run is active, so the tool does not guess and does not block you. If a run is active, we expect Proton to refuse a second one; we have seen this, but it is not a documented guarantee.

While some messages of your newest snapshot still match, the preview also shows the last attempt: its filter, start time, recorded result and how many of its messages still match. A matching message does not prove that a run is active.

| Result of an attempt | Meaning |
|----------------------|---------|
| `accepted by Proton` | `proton` reported success. This does not mean the run has finished |
| `refused by Proton, not started` | Proton said another action was in progress |
| `not confirmed by Proton` | A timeout or another error: it may or may not have started |
| `result not recorded` | The audit log has no result for it |

Runs started by other tools or devices are not tracked.

`retroactive-status` compares the current mailbox with a snapshot saved by this tool. It is saved before Proton is asked, so after a refused or unconfirmed attempt, `pending` can list messages that no run is processing.

| Result | Meaning |
|--------|---------|
| `done` | Previewed messages that no longer need a change |
| `pending` | Previewed messages that still need it |
| `unexpected ... new` | A message that now matches but was not in the preview, such as new mail |
| `unexpected ... gone` | A previewed message that is no longer listed |

`retroactive-audit` shows, for each enabled filter, how many messages a run would change. It runs nothing.

## Accounts

Each command works on exactly one account, chosen by `--account`, then `SIEVE_AS_CODE_ACCOUNT`, then `default`. Each account has its own files, snapshots and audit log. A name cannot contain `/`, `\` or `..`, or start with `.`.

On first use, the account's fingerprint is saved in `account.id`. If the profile is later signed in to a different Proton account, commands that connect to Proton stop. Delete `account.id` only if you mean to switch that name to the new account.

The audit log, `~/.local/state/sieve-as-code/<account>/audit.log`, records writes, checks and refusals. It does not record scripts, senders or subjects. It holds filter names and the reasons you type. Plans and previews printed on screen **do** show scripts, senders and subjects, so take care when sharing output.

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
| `plan()`, `backup_diff(a, b)` | `PlanResult` |
| `apply(confirmed=, allow_delete=)` | `ApplyReport` |
| `restore(ref=None, confirmed=)` | `RestoreReport` |
| `import_live(name=None, force=)`, `import_sieve_files(sources, force=)` | `ImportReport` |
| `backup(keep_days=, keep_last=)` | `Snapshot` |
| `retroactive_preview(name)` | `RetroPreview` |
| `apply_retroactive(name, confirmed_name=, reason=)` | `RetroReport` |
| `retroactive_status(ref=None)` | `RetroStatus` |
| `retroactive_audit()` | `RetroAudit` |

A refused or partly failed write does not raise: check `report.ok`. Other errors raise a subclass of `SieveAsCodeError`, such as `ValidationError`, `ClientError` or `BackupError`.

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
| `checksum mismatch` | The snapshot was changed or damaged; use another one |
| `Proton refused: another action is in progress` | Nothing was started; try again later |
| `the run may or may not have started` | Check `retroactive-status` before trying again; it shows what still matches, not whether a run is active |
| `proton ... is older than the tested` | A warning only; upgrading `proton-cli` is recommended |
