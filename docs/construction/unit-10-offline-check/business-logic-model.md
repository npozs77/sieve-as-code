# Business Logic Model — Unit 10: Offline check and report-all validation

## Overview
One collector gathers every issue of the declared files. `check` prints them; the five commands of Unit 9 BR-22 stop on them; `load_declared` and `validate_declared` raise them together. Rules are cited by ID, never restated.

## Data structures
| Name | Shape |
|---|---|
| issue line | `str`: `<file>: <field>: <problem>` |
| `ValidationError.issues` | `tuple[str, ...]`, empty for errors that are not issue lists (default) |
| `CheckReport` (public, frozen) | `issues: tuple[str, ...]`; property `clean: bool` |
| collector result (internal) | `filters: list[Filter]`, `order: FilterOrder \| None`, `issues: list[str]` |

## Workflows
**W1 `check_declared(paths)` (BR-1, BR-2, BR-3, BR-6)**
1. Directory or order file absent → issue (BR-3).
2. For each `*.yaml` in sorted order: read, validate fields, scan the script (Unit 3 BR-21–23); add issues (BR-1).
3. Duplicate names → one issue on the later file (Unit 3 BR-23).
4. Order file loads → shape and cross checks (BR-2).
5. Return issues sorted by file name, then position.

**W2 `load_declared(paths)`**: W1, then raise one `ValidationError(issues)` when any, else return filters and order.

**W3 `validate_declared(filters, order)`**: the same checks over in-memory input with labels `filter 'NAME'` and `order` (Unit 3 BR-23); raises like W2.

**W4 preflight in `__init__.py` (BR-3, BR-5, BR-7)**: resolve account paths → W1 (import: skipping absent parts) → raise `ValidationError` on issues → only then `_session`. `plan` also writes `invalid`.

**W5 CLI `check` (Unit 9 BR-21)**: `check_declared`, print lines, return 1 if any else 0.

## Errors
| Step | Failure | Handling |
|---|---|---|
| W1.2 | Unreadable file or YAML error | Issue, field `-` (BR-1, BR-4) |
| W4 | Audit write fails for `invalid` | Raise the check's `ValidationError` anyway (BR-5) |
| W4 | Bad account | `ValidationError`, exit 2 (BR-7) |
| W5 | Issues | Exit 1, lines on stdout |

## Examples
- `a.yaml: raw_sieve: line 3: unbalanced '{'`
- `b.yaml: name: duplicate of 'a.yaml'`
- `order.yaml: sequence: missing filter 'x'`
- `c.yaml: -: cannot read as YAML (line 2)`

## Contracts
Unit 3: scanner returns every independent fault instead of the first. Unit 9: wrappers call W4; `check` registered in `_add_commands`. Unit 1: `record_write` gains `action` and callers pass their command.

## Test strategy
| Rule | Type | Planned file |
|---|---|---|
| BR-1, BR-2 | Unit: several faults across files and in one script all listed (emergent); PBT: issue count equals injected faults | `tests/unit/test_declared_check.py` |
| BR-3 | Unit: absent parts for each command and for `import` | same |
| BR-4 | PBT: no issue contains any script or YAML-value text (invariant) | same |
| BR-5 | Unit: per wrapper (parity of five), a faked subprocess records zero calls on failing check; `plan` writes `invalid`; audit failure still raises | `tests/unit/test_preflight.py` |
| BR-6 | Unit: no audit file or directory created | `tests/unit/test_declared_check.py` |
| BR-7, W5 | CLI: exit 0, 1, 2; stdout holds only issue lines | `tests/unit/test_cli.py` |
| Unit 1 BR-16 | Unit: `module` on all lines, `action` on `write` only; `writes()` still reads old lines | `tests/unit/test_audit.py` |
Lenses: boundaries (zero, one, many issues; empty directory), parity (five wrappers), derived (cross checks only when the order loads), emergent (faults across files), invariant (no content).
