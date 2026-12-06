# Code Summary — Unit 10: Offline check and report-all validation

## Traceability

| Requirement / rule | File → function | Test |
|---|---|---|
| FR-CHK.1, Unit 9 BR-21 | `cli.py:_check`; `__init__.py:check_declared`; `_declared.py:check_declared`, `CheckReport` | `test_check_prints_only_issue_lines_and_exits_one`, `test_check_exits_zero_and_prints_nothing_when_clean`, `test_check_declared_is_offline_and_returns_a_frozen_report` |
| FR-CHK.2, BR-1, BR-2, Unit 3 BR-21, BR-22 | `_declared.py:_collect`, `_read_filter`, `_read_order`, `_check_filter`, `_check_order`, `_Scanner.problems`; `_model.py:ValidationError.issues` | `test_faults_in_several_files_and_the_order_are_all_reported`, `test_one_script_reports_each_independent_fault`, `test_nothing_after_an_unterminated_string_is_judged`, `test_load_declared_raises_the_same_issues_together` |
| FR-DECL.8, Unit 3 BR-23 | `_declared.py:_Scanner.problems` | `test_disabled_filters_are_checked_too` |
| BR-3 | `_declared.py:_collect` (`require_files`) | `test_absent_directory_or_order_file_is_an_issue`, `test_absent_parts_are_skipped_when_files_are_not_required` |
| FR-CHK.3, BR-5, Unit 9 BR-22 | `__init__.py:_checked_paths`, `_checked_session` | `test_a_failing_check_stops_before_any_proton_call` (five wrappers), `test_plan_audit_logs_invalid_when_the_check_fails`, `test_a_failing_audit_write_does_not_hide_the_check_issues`, `test_a_clean_set_reaches_proton` |
| FR-CHK.4, BR-4 | `_declared.py:_issue`, `_read_mapping` | `test_issues_never_contain_script_or_yaml_text` (property) |
| BR-8, BR-9, BR-10 (RVQ-Q47) | `_declared.py:_RepeatLoader`, `_read_mapping`, `_check_order` (`complete`), `_collect`, `_key_text` | `test_a_repeated_yaml_key_is_one_issue_per_repeat_and_the_last_value_wins`, `test_a_file_with_no_usable_name_skips_the_name_based_order_checks`, `test_an_unknown_key_outside_the_plain_alphabet_is_not_echoed`, `test_several_faults_at_once_keep_every_line_well_formed_and_clean`, `test_a_planted_marker_never_reaches_an_issue_line` |
| BR-6 | `_declared.py:check_declared` | `test_the_check_creates_nothing`, `test_check_declared_is_offline_and_returns_a_frozen_report` |
| BR-7 | `__init__.py:_paths` | `test_a_bad_account_name_is_not_an_issue_list`, `test_check_with_a_bad_account_exits_two` |
| Unit 1 BR-16, NFR-SAFE.3 | `_audit.py:_append`, `record_write`; callers in `_apply.py`, `_backup.py`, `_retroactive.py` | `test_write_record_has_module_action_and_outcome`, `test_check_record_has_module_but_no_action`, `test_writes_still_reads_lines_without_module_or_action` |
| FR-CLI.1, FR-CLI.2 | `cli.py:_add_commands`; `__init__.py:__all__` | `test_check_is_a_listed_command`, `test_api.py` (`FUNCTIONS`) |

## Tests

788 passing, line coverage 100%; ruff, black, mypy (strict) and vulture clean (`make quality`).

## Implementation notes

- `apply-retroactive` and `import` skip an absent filters directory or order file (BR-3, amended at code generation: both work without declared files).
- `_Scanner` no longer stops at the first fault; after an unterminated string, comment or `text:` block it skips the end-of-script checks (Unit 3 BR-22, reworded to match).
- A YAML syntax error is reported as `cannot read as YAML (line N)` only (BR-4, reworded); the parser's own message quotes the source line.
- Existing tests expecting the old first-error messages, and CLI tests that ran `plan` with no declared files, were updated; the old per-command messages for a missing directory or order file are replaced by `<file>: -: not found`.
