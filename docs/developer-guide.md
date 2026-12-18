# Developer guide

How to work on `sieve-as-code`. Read the [architecture](architecture.md) first.

## Setup

You need Python 3.12 or newer, [`uv`](https://docs.astral.sh/uv/) and `make`. Unit tests need neither `proton-cli` nor a Proton account.

```sh
git clone https://github.com/npozs77/sieve-as-code.git
cd sieve-as-code
uv sync
make quality
uv run sieve-as-code --help
```

## Make targets

| Target | Runs |
|--------|------|
| `make quality` | ruff, black (check only), mypy (strict), vulture, unit tests with coverage |
| `make test` | Unit tests |
| `make build` | sdist and wheel in `dist/` |
| `make live` | Live smoke tests on one real account |
| `make integration` | Tests on two real accounts |

To format: `uv run black .`, and `uv run ruff check --fix .` for fixable lint. To use another Python version: `uv run --python 3.12 pytest`.

## Layout

```
src/sieve_as_code/   the package (module map in architecture.md)
tests/unit/          default test suite
tests/fake_proton.py in-memory stand-in for proton
tests/live/          opt-in, one real account
tests/integration/   opt-in, two real accounts
docs/                guides, requirements and design record
```

## Testing

- pytest, with Hypothesis for parsing, validation, diffing and evaluation.
- Coverage: the run fails below 90% of lines. Plan, apply, backup, restore and the retroactive gate must stay at 100%.
- Mock only the external boundary. The `fake_proton` fixture replaces `subprocess.run`; internal code is not mocked. Failures, odd output and timeouts are set with the fake's `failures`, `outputs` and `hangs`.
- Use the `work_account` fixture for paths inside a temporary directory.
- Test behaviour, including error cases.

The fake shows what the code expects from `proton`, not what Proton does. A change to how `proton` is called or parsed needs a live check.

### Tests on real accounts

These change real accounts. Both suites **skip everything** unless their variables are set, so check the summary: a run with only skips tested nothing. Add `-rs` to a `pytest` command to see why tests were skipped. Continuous integration never runs them.

One account:

```sh
SIEVE_AS_CODE_LIVE_TEST=1 SIEVE_AS_CODE_ACCOUNT=<profile> make live
```

It creates filters named `sieve-as-code-test-*`, disabled except where one test enables its filter, and deletes filters with that prefix after each test. One test also lists the account's messages (read-only). `test_spam_matrix.py` sends throwaway messages to the account itself, moves one to Spam and runs throwaway filters over it with `filters apply` (about 5 minutes); it deletes what it sends. Run it against an account you can change. On a free plan, which allows one active filter and refuses any create while one is active, the account must have no other active filter. Tests that act on the whole account are skipped if it has other filters.

Two accounts:

```sh
SIEVE_AS_CODE_IT_ACCOUNTS=<first>,<second> make integration
```

This runs the isolation tests, which only read from Proton. Add `SIEVE_AS_CODE_IT_WRITE=1` for an apply and restore round trip. It adds one disabled filter that matches nothing to the **second** account, which must have no filters, and removes it.

Neither suite starts a retroactive run, because it changes existing mail and cannot be cancelled. Never commit profile names or other account details.

## Conventions

- Type hints and docstrings on public functions and classes.
- Functions over classes; frozen dataclasses for data. Aim for at most 50 lines per function and 3 parameters.
- No interfaces with one implementation and no wrapper layers.
- Comments say why in one line, or cite a requirement or rule ID such as `FR-BAK.4` or `BR-16`. Rule numbers are per unit; module and test docstrings name the unit where it is not obvious.
- Prefer the standard library. A new runtime dependency needs a strong reason and a check of its maintenance and security advisories. Runtime dependencies have a version range, with exact versions in `uv.lock`; development tools are pinned.
- Silence a vulture finding in the configuration with a reason, not inline.

## Invariants

Keep these when changing code:

- Only `_client.py` runs a process. Scripts go on standard input, never in arguments, errors or audit lines.
- No write to Proton without a plan and an explicit confirmation. `apply` and `restore` snapshot first.
- Audit lines hold no scripts, senders or subjects.
- The preview reports unsupported Sieve; it never approximates it silently.
- `__all__` is the whole public API. Result dataclasses only gain fields that have defaults.

## Common changes

| Change | Touch |
|--------|-------|
| New command | Internal function; wrapper and `__all__` in `__init__.py`; parser and printing in `cli.py`; tests; user guide; changelog |
| New `proton` operation | A method in `_client.py`; the same command in `tests/fake_proton.py`; tests for failure and unexpected output; a live test where safe |
| More Sieve in the preview | `_sieve_eval.py`, after confirming how Proton behaves; tests for match and non-match; the supported table in the user guide |
| New setting | `_settings.py`; `.env.example` (a test checks it); the configuration table in the user guide |
| Snapshot format | Increase the format number and decide how old snapshots are read |

## Specifications

Behaviour is specified before it is built:

| What | Where |
|------|-------|
| Requirements and decisions | `docs/inception/requirements/` |
| Design and plans | `docs/inception/application-design/`, `docs/inception/plans/` |
| Rules and traceability per unit | `docs/construction/unit-*/` |

For a change in behaviour, update the requirement or rule first, then the code and tests. A fix that makes the code match an existing rule needs no new rule. The [roadmap](../ROADMAP.md) lists candidate work.

## A new `proton-cli` version

`proton-cli` is unofficial, so check each new version before relying on it. The unit tests cannot: they use the fake.

1. Read its release notes for changes to the commands in `_client.py`.
2. Install it, then run both [real-account suites](#tests-on-real-accounts).
3. On a real account, run `sieve-as-code retroactive-audit` (read-only) to check that message listings still parse.
4. If something changed, update `_client.py`, `tests/fake_proton.py` and the tests together.
5. To raise the minimum version, change `TESTED_MINIMUM` in `_client.py`, the fake's version, the README, the user guide and the changelog.

## Releasing

Only the maintainer publishes. Follow [Releasing](operations/deployment.md).

## Pull requests and CI

1. Work on a branch; do not commit to `main`.
2. Run `make quality`.
3. Use [Conventional Commits](https://www.conventionalcommits.org/) and cite requirement IDs where they apply.
4. Update the user guide and [changelog](../CHANGELOG.md) when users will notice the change.
5. Open a pull request. The `ci-ok` check must pass.

CI ([`ci.yaml`](../.github/workflows/ci.yaml)) runs on pull requests to `main`, pushes to `main` and `v*` tags. It rejects tracked personal configuration, scans for secrets, and runs `make quality` and `make build` on Python 3.12, 3.13 and 3.14. Pushing a tag publishes nothing.
