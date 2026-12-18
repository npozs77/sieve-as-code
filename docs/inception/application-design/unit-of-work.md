# Units of Work — sieve-as-code

12 units, ordered by dependency (Unit 10 is change RVQ-Q46, Unit 11 RVQ-Q48, Unit 12 RVQ-Q49). Each is independently designable, buildable and testable. Paths are under `src/sieve_as_code/`; tests under `tests/unit/`.

---

## Unit 1 — Foundation

**Capability**: FR-CLI.3, FR-ACCT.1, FR-ACCT.2, FR-ACCT.5, NFR-SAFE.2, NFR-SAFE.3, NFR-DEP.1, CON-5
**Components**: Model, Settings, Audit
**Delivers**:
- `pyproject.toml`, `uv.lock`, `Makefile` (`quality`, `test`, `build`), `.env.example`, `.gitignore` entries, ruff/black/mypy/vulture config
- `model.py`, `settings.py`, `audit.py`
- Unit tests for each

**Input**: environment variables, account name · **Output**: dataclasses, per-account resolved paths, audit lines

---

## Unit 2 — Proton CLI client

**Capability**: FR-APPLY.3, FR-PLAN.6, NFR-REL.2, NFR-REL.3, FR-ACCT.1, FR-ACCT.4
**Components**: Proton client
**Delivers**:
- `client.py` — the only `proton-cli` caller; stdin scripts; session, version and account-fingerprint checks
- Test double for the subprocess boundary in `tests/`
- Unit tests, including output-shape errors

**Input**: filter/label/folder/message operations · **Output**: parsed dicts or `ClientError`
**Note**: encodes the tested range `>=5.7.0` (NFR-REL.3).

---

## Unit 3 — Declared model and validation

**Capability**: FR-DECL.1–7
**Components**: Declared
**Delivers**:
- `declared.py` — load, render, validate (incl. size limit)
- Property-based tests for round-trip and validation

**Input**: filter files and order file · **Output**: filters and order, or `ValidationError`
**Note**: the size check (FR-DECL.6) is on hold until the limit is measured; no limit is enforced until then.

---

## Unit 4 — Discover and plan

**Capability**: FR-DISC.1, FR-PLAN.1–6
**Components**: Live, Plan
**Delivers**:
- `live.py`, `plan.py`
- Property-based tests for diff and one-entry reorder

**Input**: declared + live state · **Output**: `PlanResult` with flags

---

## Unit 5 — Backup

**Capability**: FR-BAK.2, FR-BAK.3, FR-BAK.5, FR-BAK.6, FR-ACCT.4
**Components**: Backup
**Delivers**:
- `backup.py` — versioned, checksummed, exclusive-create snapshots, skipped when unchanged; read verification; diff; `prune_backups`
- Tests for tamper detection and no-overwrite

**Input**: live state or snapshots · **Output**: snapshot file or diff

---

## Unit 6 — Apply and restore

**Capability**: FR-APPLY.1–6, FR-BAK.1, FR-BAK.4
**Components**: Apply, Restore
**Delivers**:
- `apply.py`, `restore.py`
- Tests for write order, stop-on-failure accounting, disable-by-default, restore verification

**Input**: `PlanResult` or snapshot · **Output**: `ApplyReport`, `RestoreReport`

---

## Unit 7 — Import

**Capability**: FR-DISC.2, FR-DISC.3
**Components**: Importer
**Delivers**:
- `importer.py`
- Tests for `--force` refusal, local-only preservation, `.sieve` files

**Input**: live filters or `.sieve` paths · **Output**: declared files written

---

## Unit 8 — Retroactive run

**Capability**: FR-RETRO.1–5
**Components**: Sieve evaluator, Retroactive
**Delivers**:
- `sieve_eval.py`, `retroactive.py`
- Property-based tests for the evaluator subset; tests for typed gate, snapshot retention, status

**Input**: filter name, mailbox listing · **Output**: preview, run, status, audit report

---

## Unit 9 — CLI and public API

**Capability**: FR-CLI.1, FR-CLI.2, FR-ACCT.3, NFR-TEST.2
**Components**: CLI, Public API
**Delivers**:
- `cli.py`, `__init__.py` (`__all__`, `__version__`, one wrapper per ★ function, RVQ-Q29), console-script entry
- Rename the internal modules with a leading underscore (`_plan.py`, …) and update imports and tests
- README (tested `proton-cli` range, rename note, API list), CHANGELOG
- `backup` calls `prune_backups` after each run with `retention()` limits, overridden by `--keep-days` and `--keep-last` (FR-BAK.6)
- CLI tests: confirmations, exit codes
- `tests/live/` opt-in smoke suite with throwaway-filter cleanup (NFR-TEST.2)

**Input**: argv · **Output**: exit code, rendered results

---

## Unit 10 — Offline check and report-all validation (change RVQ-Q46)

**Capability**: FR-CHK.1–4, FR-DECL.5, FR-DECL.7, FR-DECL.8, FR-CLI.1, FR-CLI.2, NFR-SAFE.3
**Components**: Model (`issues`), Declared, Audit (`module`, `action`), CLI, Public API
**Delivers**:
- `_declared.py` collects all issues; `check_declared`; the scanner reports every independent script fault and the non-plain `fileinto` target
- `_model.py` `ValidationError.issues`; `_audit.py` `module` and `action`
- `cli.py` `check`; `__init__.py` `check_declared`, `CheckReport`, and the offline check before the session in `plan` (audit-logging `invalid` on failure), `apply`, `import_live`, `import_sieve_files`, `apply_retroactive`
- Tests: several faults in one load are all reported; exit codes; no subprocess call before the check passes, one case per wrapper; `plan` audit-logs `invalid`; a clean set passes; no content in issues; audit fields
- README, CHANGELOG (0.1.0)

**Input**: declared files · **Output**: issue lines, exit code
**Addenda**: Units 1 (audit), 3 (validation) and 9 (CLI, API) get design-addendum rows only, approved at Gate 3; this unit builds them and updates their code summaries.

---

## Unit 11 — Preview parity (change RVQ-Q48)

**Capability**: FR-RETRO.1, FR-RETRO.2, FR-RETRO.5, FR-CLI.1, FR-CLI.2
**Components**: Proton client (`contact_group`), Sieve evaluator, Retroactive, CLI, Public API
**Delivers**:
- `_client.py` `contact_group(name)`; `_sieve_eval.py` `header :list` on from, `:comparator`, no-op flags, `to` with `:localpart`/`:domain`/plain `:matches`
- `_retroactive.py` expire-only messages listed and marked; `AuditRow` counts by kind (visible, expiry-only, already matching, drafts, no-ops); `audit_all` and the preview share one entry rule
- `cli.py` and `__init__.py`: render and export the new counts; audit-line counts unchanged in shape
- Tests: one per construct at the `proton-cli` fake (`tests/fake_proton.py` gains the contact-group verb); property tests for comparator and `:list` invariants; audit and preview agree on the same mailbox; no member address or group name in the audit log
- README, ROADMAP (`:list` claim corrected), user guide (counting, limits), CHANGELOG (0.1.0)

**Input**: live filters, mailbox listing, contact groups · **Output**: preview entries, audit rows
**Addenda**: Units 2 (client), 8 (evaluator, preview, audit; BR-10, BR-12, BR-13, BR-14, BR-28) and 9 (rendering) get design-addendum rows only, approved at Gate 3; this unit builds them and updates their code summaries.

---

## Unit 12 — Host-integration settings (change RVQ-Q49)

**Capability**: FR-CLI.3, NFR-REL.3, NFR-SAFE.3
**Components**: Settings, Proton client
**Delivers**:
- `_settings.py` `strict_version()` and the `SIEVE_AS_CODE_AUDIT_LOG` override in `account_paths` (absolute file path; a relative path or a directory is a `ValidationError`)
- `_client.py` strict check in `connect`: a version below the tested one, or unreadable, is a `ClientError`
- Tests: each variable set, unset, empty and invalid; strict with an old, an unreadable and a current version; default behaviour unchanged; one log file shared by two accounts
- `.env.example`, user guide, README, CHANGELOG (0.1.0)

**Input**: environment · **Output**: paths, a version check result
**Addenda**: Units 1 (settings) and 2 (version check, BR-8) get design-addendum rows only, approved at Gate 3; this unit builds them and updates their code summaries.

---

## Build Order Summary

```
Phase 0: Foundation      Unit 1
Phase 1: Boundaries      Unit 2 + Unit 3 (parallel, both need Unit 1)
Phase 2: Core            Unit 4 → Unit 5
Phase 3: Writes          Unit 6 + Unit 7 + Unit 8 (parallel after Units 4–5)
Phase 4: Delivery        Unit 9
Phase 5: Offline check   Unit 10 (depends on Units 1, 3, 7, 9)
Phase 6: Preview parity  Unit 11 (depends on Units 2, 8, 9)
Phase 7: Host settings   Unit 12 (depends on Units 1, 2)
```

---

## Structural Scaffolding

**Artifact type(s)**: cli, library (from `project-profile.yaml`)

| Structural necessity | Owned by | Notes |
|----------------------|----------|-------|
| Entry point / command dispatcher | Unit 9 | |
| Argument parsing, `--help`, `--version` | Unit 9 | |
| Config / state path resolution | Unit 1 | env-var overrides, FR-CLI.3 |
| Installation and invocation | Units 1, 9 | `pyproject.toml` console script in Unit 1; verified in Unit 9 |
| Error → exit-code translation | Unit 9 | |
| Confirmation guard on writes | Units 6, 8, 9 | `confirmed` flags in library; prompts in CLI |
| Unattended failure signalling | Unit 9 | non-zero exit and audit line on failure |
| Public API surface definition | Unit 9 | FR-CLI.2 |
| Versioning / compatibility policy | Unit 9 | semver in README; `__all__` is the public surface; provisional until 1.0 |
| Packaging / distribution entry points | Unit 1 | PyPI build; publishing is Operations |

---

## Code Organisation

```
sieve-as-code/
├── src/sieve_as_code/   # Units 1–9, one module per component
├── tests/
│   └── unit/            # Per-unit tests, subprocess fake in conftest
├── docs/
├── pyproject.toml
└── README.md
```
