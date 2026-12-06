# Business Rules — Unit 10: Offline check and report-all validation

Unit 10 builds the addenda rows of Unit 1 BR-16, Unit 3 BR-21–23 and Unit 9 BR-21–22; those rows are not restated here.

| ID | Rule (condition → outcome) | Source |
|----|----------------------------|--------|
| BR-1 | `check_declared(paths)` and `load_declared(paths)` share one collector. A file that is unreadable, invalid YAML or not a mapping → issue with field `-`; an unknown key → issue with that key as field; a missing or wrongly typed `name`, `raw_sieve`, `enabled` → issue with that field. A faulty filter file does not stop the other files. | FR-CHK.2, Unit 3 BR-3, BR-4 |
| BR-2 | The order file's `sequence` problems (wrong shape, repeated name, unknown name) are issues on `order.yaml` field `sequence`. A filter missing from the sequence is an issue on `order.yaml` field `sequence`. The cross checks run when the order file loads, over the filters that loaded. | FR-CHK.2, Unit 3 BR-7, BR-8 |
| BR-3 | A missing filters directory or order file is an issue (`<path name>: -: not found`, suggesting `import`) for `check`, `plan` and `apply`. For `import` and `apply-retroactive`, which work without declared files, an absent directory or order file is skipped, and the cross checks run only when the order file exists. | FR-CHK.1, FR-CHK.3 |
| BR-4 | An issue holds only file, filter and key names, line numbers and fixed wording. A YAML syntax error is reported as `cannot read as YAML` with its line number, never the library's message, which quotes the source line. | FR-CHK.4, NFR-SAFE.2 |
| BR-5 | The offline check runs before `_session` in the five wrappers of Unit 9 BR-22, so a failing check makes no subprocess call. A failing `plan` check writes the `invalid` record; if that write fails, the `ValidationError` is still raised (as `plan` does today). | FR-CHK.3, FR-PLAN.4 |
| BR-6 | `check_declared` makes no subprocess call and no audit write, and creates no directory. | FR-CHK.1 |
| BR-7 | A bad account name (FR-ACCT.5) is a `ValidationError`, exit 2, not an issue list. | FR-ACCT.5 |
| BR-8 | Addendum (RVQ-Q47). A repeated YAML key in a file is one issue per repeat, field `-`, problem `duplicate key (line N)`; the file is then checked on its last values. | FR-CHK.2 |
| BR-9 | Addendum (RVQ-Q47). A filter file with no usable `name` is not a declared filter: the order checks that name filters (unknown, missing) are skipped, and the one issue `order.yaml: sequence: not checked against filters — a filter file has no usable name` is reported once. A file with a usable name and other issues still takes part. | FR-CHK.2 |
| BR-10 | Addendum (RVQ-Q47). An unknown key outside `[A-Za-z0-9._-]{1,64}` is shown as `<key>` in the field position. | FR-CHK.4 |
