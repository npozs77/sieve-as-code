# sieve-as-code

Proton Mail Sieve filters as code: plan before apply, backup before every write, restore on demand. Built on [`proton-cli`](https://github.com/roman-16/proton-cli) only.

## Highlights

- **Retroactive runs with a preview.** A built-in evaluator for a Sieve subset lists the existing messages a filter would act on (sender, subject, location, action), counted as would change, expiry only and already there before anything runs. Then a typed confirmation, a snapshot of the preview, and `retroactive-status` to follow every run, parallel ones included. A filter it cannot evaluate is reported as not previewable, never guessed.
- **Terraform-style loop.** `plan` shows a unified diff of every script change, `apply --yes` writes only what differs, and a second `plan` is clean.
- **Restore you can trust.** Verified, checksummed, owner-only snapshots before every write; `restore` takes its own snapshot first and checks live state against the backup afterwards.
- **No wrong-account accidents.** Every account has a fingerprint; output and prompts name it, and a mismatch stops the command.
- **A typed Python API** next to the CLI, built on the same functions.

**Status: 0.1.0, the first release.** The CLI and the Python API cover every command below; both may still change until 1.0. Design: [`concept.md`](https://github.com/npozs77/sieve-as-code/blob/main/concept.md).

## Documentation

| Guide | For |
|-------|-----|
| [User guide](https://github.com/npozs77/sieve-as-code/blob/main/docs/user-guide.md) | Installing, commands, filter files, restore, retroactive runs, Python API, troubleshooting |
| [Architecture](https://github.com/npozs77/sieve-as-code/blob/main/docs/architecture.md) | How it is built and why |
| [Developer guide](https://github.com/npozs77/sieve-as-code/blob/main/docs/developer-guide.md) | Setup, tests, conventions, pull requests |
| [Releasing](https://github.com/npozs77/sieve-as-code/blob/main/docs/operations/deployment.md) | Maintainer's release checklist |

## Requirements

- Linux or macOS, and Python 3.12 or newer.
- [`proton-cli`](https://github.com/roman-16/proton-cli) 5.7.0 or newer (`proton`; 5.7.0 is the tested version), signed in with one `proton` profile per account.

## Quick start

Install ([details](https://github.com/npozs77/sieve-as-code/blob/main/docs/user-guide.md#install)), sign in and import:

```sh
uv tool install git+https://github.com/npozs77/sieve-as-code@v0.1.0   # not on PyPI yet
proton --profile personal account login
export SIEVE_AS_CODE_ACCOUNT=personal
sieve-as-code backup                 # keep a copy of what you have now
sieve-as-code import                 # live filters -> declared files
sieve-as-code plan                   # expect: outcome: clean
```

## Commands

```sh
sieve-as-code import                 # live filters -> declared files (--force to overwrite)
sieve-as-code import --sieve a.sieve # plain .sieve files -> declared files
sieve-as-code discover               # print live filters in the declared format
sieve-as-code check                  # validate declared files offline, every issue listed; exit 1 on issues
sieve-as-code plan                   # script diffs, declared vs live; changes nothing; exit 1 on drift
sieve-as-code apply --yes            # snapshot, then write only what differs (--allow-delete removes live-only filters)
sieve-as-code backup                 # snapshot live filters (--keep-days N, --keep-last N prune old ones)
sieve-as-code backup-diff A B        # compare two snapshots
sieve-as-code restore [BACKUP] --yes # pre-restore snapshot, then roll back
sieve-as-code apply-retroactive NAME # preview, typed name and reason, then run on existing mail
sieve-as-code retroactive-status [FILTER|SNAPSHOT]  # recent runs, one filter's, or one run's details
sieve-as-code retroactive-audit      # messages each enabled filter would change
```

Every command takes `--account NAME`. Options, exit codes and behaviour: [user guide](https://github.com/npozs77/sieve-as-code/blob/main/docs/user-guide.md#commands).

A retroactive run **cannot be cancelled** and runs the whole filter on all your mail; read [Filters on existing mail](https://github.com/npozs77/sieve-as-code/blob/main/docs/user-guide.md#filters-on-existing-mail) first.

## Python API

```python
import sieve_as_code as sac

result = sac.plan(account="personal")      # PlanResult
sac.apply(account="personal", confirmed=True)
```

The functions are listed in the [user guide](https://github.com/npozs77/sieve-as-code/blob/main/docs/user-guide.md#python-api). Versioning follows semver and is provisional until 1.0: the 0.x API may still change, with a [changelog](https://github.com/npozs77/sieve-as-code/blob/main/CHANGELOG.md) entry. Direction up to 1.0: [`ROADMAP.md`](https://github.com/npozs77/sieve-as-code/blob/main/ROADMAP.md).

> **Use at your own risk.** This tool changes the filters of a real mailbox through an unofficial client, and a retroactive run can move years of mail with no way to cancel it. It is provided as is, without warranty (see [`LICENSE`](https://github.com/npozs77/sieve-as-code/blob/main/LICENSE)). Read the plan, keep the backups, and test on an account you can afford to break.

Licence: MIT.
