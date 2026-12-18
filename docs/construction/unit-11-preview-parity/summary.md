# Code Summary — Unit 11: Preview parity

## Traceability

| Requirement / rule | File → function | Test |
|---|---|---|
| Unit 2 BR-22 | `_client.py:ProtonClient.contact_group`, `_member_addresses` | `test_a_contact_group_is_read_with_the_name_after_a_double_dash`, `test_an_unknown_contact_group_is_a_client_error_with_its_exit_code`, `LISTINGS` (malformed answers) |
| Unit 8 BR-34 | `_sieve_eval.py:_Parser._field_test` | `test_a_to_test_with_a_part_or_plain_matches_uses_the_search`, `test_recipient_tests_with_a_part_or_a_plain_matches_are_searched`, `test_anything_else_is_unsupported` |
| Unit 8 BR-35 | `_sieve_eval.py:_Parser._comparator`, `_FOLDS`, `_matcher`, `_wildcard` | `test_comparators_fold_as_named`, `test_unicode_casemap_folds_beyond_ascii_and_marks_the_script_approximate`, `test_octet_and_ascii_casemap_agree_on_equal_case`, `test_comparators_octet_exact_unicode_approximate`, `test_an_unknown_comparator_is_not_previewable` |
| Unit 8 BR-36, Unit 11 BR-3, BR-4 | `_sieve_eval.py:_Parser._list_test`; `_retroactive.py:_Mail.members`, `_prepare` | `test_a_list_test_previews_group_members_ignoring_case`, `test_list_membership_is_independent_of_case`, `test_a_group_is_read_once_per_call_and_only_when_needed`, `test_a_group_proton_refuses_is_not_previewable_without_naming_it`, `test_a_malformed_group_answer_propagates`, `test_no_group_name_or_address_reaches_the_audit_log` |
| Unit 8 BR-37 | `_sieve_eval.py:_Parser._flags`, `Outcome.noop_flags` | `test_other_flag_names_are_evaluated_as_no_ops`, `test_other_flag_names_count_as_no_ops_and_never_as_changes` |
| Unit 8 BR-38, Unit 11 BR-2, BR-5, FR-RETRO.1, FR-RETRO.5 | `_retroactive.py:_actions`, `_entry`, `_build`, `_row`, `RetroPreview` (`visible`, `expiry_only`, `drafts`), `AuditRow` | `test_visible_expiry_only_already_and_drafts_split_the_acted_on_messages`, `test_a_matched_message_with_nothing_left_is_already_there`, `test_expire_alone_is_an_expiry_only_entry`, `test_the_preview_and_the_audit_count_alike_and_partition` (property) |
| Unit 9 BR-23 | `cli.py:_split_lines`, `_preview_lines`, `_retroactive_audit` | `test_renderers_show_every_part_of_a_result`, `test_retroactive_status_and_audit_print_and_exit_zero` |

## Tests

827 passing, line coverage 100%; ruff, black, mypy (strict) and vulture clean (`make quality`). `tests/fake_proton.py` models `contacts groups get`.

## Implementation notes

- Read-only check on one real account (17 enabled filters): 14 filters preview, and every count equals the other tool's counts once expiry-only messages, drafts and Spam are lined up (Spam: this library evaluates it unless a returning guard excludes it, RVQ-Q44). `contacts groups get` returns `members[].email`; a missing group exits 3.
- `CompiledScript.members` is filled by the caller before `evaluate` (Unit 11 BR-1); it is the one mutable field of the compiled script.
- A not-previewable `to` wildcard now reads `to test with wildcard at line N`.
