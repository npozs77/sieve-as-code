# Architecture

How `sieve-as-code` is built and why. Behaviour from a user's point of view is in the [user guide](user-guide.md); working on the code is in the [developer guide](developer-guide.md).

## Context

One Python package that runs on your machine. It has no server and no database, and holds no credentials.

```mermaid
graph LR
    User["Maintainer or Python caller"] --> SAC["sieve-as-code"]
    SAC -->|"subprocess; scripts on stdin"| CLI["proton-cli"]
    CLI --> Proton["Proton Mail"]
    SAC --> Files[("Declared files")]
    SAC --> State[("Snapshots and audit log")]
```

`proton-cli` is the only route to Proton. It is an unofficial client that owns the login session.

## Design principles

| Principle | How it shows |
|-----------|--------------|
| Local files are the source of truth | Live state is read on each run and compared; there is no stored baseline to go stale |
| Plan before write | `apply` and `restore` need `--yes`; a retroactive run needs a typed name and reason |
| Recoverable writes | A verified snapshot precedes `apply` and `restore`; retroactive runs change mail and cannot be undone by the tool |
| Never guess | Unsupported Sieve is reported as not previewable; unexpected `proton-cli` output is an error |
| One external boundary | Only `_client.py` starts a process |
| The library never prompts | It takes confirmations as arguments; prompts belong to the command line |

## Modules

All code is in `src/sieve_as_code/`. Modules are functions plus frozen dataclasses for results. Names starting with `_` are internal.

| Module | Responsibility |
|--------|----------------|
| `__init__.py` | Public API: resolves the account, runs the offline check where a command reads declared files, connects, calls one internal function |
| `cli.py` | Argument parsing, printed output, prompts, exit codes |
| `_client.py` | Runs `proton`; version, session and account checks; one method per operation |
| `_declared.py` | Loads, renders and validates filter and order files; `check_declared` collects every issue offline |
| `_live.py` | Reads live filters and mailboxes; numbers duplicate names |
| `_plan.py` | Compares two filter sets; finds missing folders and labels |
| `_apply.py` | Turns a plan into ordered writes and accounts for failures |
| `_restore.py` | Plans from a snapshot, writes, then verifies |
| `_backup.py` | Writes, reads, compares and prunes snapshots |
| `_importer.py` | Writes live filters or `.sieve` files into declared files |
| `_retroactive.py` | Preview, confirmed run, coverage by earlier runs, status, audit report |
| `_sieve_eval.py` | Parses and evaluates the previewable Sieve subset; no input or output |
| `_settings.py` | Environment variables and per-account paths |
| `_audit.py` | Appends audit lines |
| `_model.py` | Shared data types and errors |

Main dependencies (`_model`, `_settings` and `_audit` are left out):

```mermaid
graph TD
    cli --> api["__init__ (public API)"]
    api --> restore & apply & retro["retroactive"] & importer & backup & plan
    restore --> apply & backup
    apply --> plan & backup & declared & live & client
    retro --> apply & backup & declared & live & client & eval["sieve_eval"]
    importer --> live & declared & plan
    backup --> plan & live
    plan --> live & declared & client
    live --> client
```

`importer` is separate from `live` to keep the graph free of cycles.

## Data flows

### Plan and apply

```mermaid
flowchart TD
    A["plan / apply"] --> B["offline check of declared files, before any proton call"]
    B --> C["connect, read live filters, folders, labels"]
    C --> D["diff"]
    D --> E{"apply with changes?"}
    E -->|"no"| F["report"]
    E -->|"yes, unconfirmed"| G["report, refused"]
    E -->|"yes, confirmed"| H["write snapshot and read it back"]
    H --> I["run steps in order, audit each"]
    I -->|"a step or audit line fails"| J["stop: done, failed, not attempted"]
    I -->|"all succeed"| F
```

Write order: folders and labels, creates, script changes, enabled changes, live-only filters, then one reorder. Targets come first because filters refer to them.

`restore` reuses these steps with the snapshot as the desired state. It adds a deletion for every live filter the snapshot lacks, so the printed plan is the one that runs. It then reads live state again and succeeds only if nothing differs.

### Retroactive run

```mermaid
flowchart TD
    A["apply-retroactive NAME"] --> B["read the live filter and mailbox"]
    B --> C{"script in supported subset?"}
    C -->|"yes"| D["evaluate each message; Spam only without a returning spam guard"]
    C -->|"no"| E["not previewable"]
    D --> F{"anything to change?"}
    F -->|"no"| Z["stop"]
    F -->|"yes"| H
    E --> H{"typed name and reason match?"}
    H -->|"no"| X["refuse"]
    H -->|"yes"| I["save snapshot if previewable"]
    I --> J["start filters apply and audit the result"]
```

- The command line previews, asks, then calls the run function, which **builds the preview again**. The saved snapshot therefore reflects the mailbox at run time, which can differ slightly from what was on screen.
- Recipient tests use Proton's recipient search, because the message listing has no `to` field. Those previews are marked approximate. A `:list` test reads the contact group's members with one `proton` call per group.
- `preview` and `retroactive-audit` both go through one function, so their counts cannot differ: each message the filter acts on is would-change, expiry-only or already-there.
- Runs may overlap. Proton cannot report whether a run is active, so the tool gives no verdict and never blocks on one.
- A snapshot saves each message's planned actions. Status compares them with the mailbox, and a preview leaves out the actions that accepted runs of the same filter still have pending. That changes only what is shown: `filters apply` always runs the whole filter.

## State on disk

| Data | Location (per account) | Format |
|------|------------------------|--------|
| Filters and order | `<filters root>/<account>/filters/*.yaml`, `order.yaml` | YAML |
| Account marker | `<filters root>/<account>/account.id` | fingerprint text |
| Filter snapshots | `<state root>/<account>/backups/<UTC time>.json` | `format`, `created`, `account`, `fingerprint`, `filters`, `renames`, `checksum` |
| Run snapshots | `<state root>/<account>/retroactive/<UTC time>.json` | `format`, `created`, `account`, `fingerprint`, `filter`, `script_sha256`, `messages` (ID to planned actions), `checksum` |
| Audit log | `<state root>/<account>/audit.log` | one JSON object per line: `ts`, `kind`, `module` (`sieve-as-code`), `action` (write lines only: the command), `outcome`, `detail` |

Snapshots are created exclusively with owner-only permissions, never over an existing file, and are verified by format version, checksum and account on reading. The checksum detects damage and accidental edits; it is not a signature. Filter snapshots are not encrypted and contain full scripts. Declared files are each replaced atomically, but an import of several files is not one transaction.

## Safety and privacy

| Risk | Control |
|------|---------|
| Writing to the wrong account | A fingerprint (12 hex characters of a SHA-256 of the Proton account ID) is checked on connecting; snapshots carry it |
| Account name escaping its directory | Names are validated before any path is built |
| Scripts visible in the process list | They are passed on standard input |
| Private data in logs | Audit lines omit scripts, senders and subjects; they hold names, counts and the typed reason |
| Prompt hidden inside a subprocess | `proton` runs with `--no-input` and a timeout (30 s; 120 s for message listings and retroactive applies) |
| Misread output | Output shape is checked, and incomplete listings are rejected |

Terminal output is different from the logs: plans and previews show scripts, senders and subjects.

## Errors

All deliberate errors derive from `SieveAsCodeError`. `ValidationError` (bad input) maps to exit code 2; other errors map to 1. Expected outcomes of a write, such as a refusal or partial failure, are returned in a report so that completed steps are not lost.

## Decisions

| Decision | Reason | Not chosen |
|----------|--------|------------|
| A filter's content is raw Sieve | No second rule language to maintain or translate | Structured rules |
| No service layer or provider interface | One backend; the command line calls functions | Abstractions for backends that do not exist |
| `argparse` and PyYAML only | Few dependencies | CLI frameworks |
| Environment variables for configuration | Very few settings | A configuration file |
| Disable instead of delete | Reversible | Mirroring deletions |
| No automatic rollback | A second round of writes could fail too; `restore` is explicit and verified | Undo on failure |

Requirements and the full design record are in [`docs/inception/`](inception/) and [`docs/construction/`](construction/). Those record decisions as made; module names there may lack the `_` prefix.
