# Code Summary — Unit 8: Retroactive run

## Files

| Path | Description |
|------|-------------|
| `src/sieve_as_code/sieve_eval.py` | `MailMessage`, `Outcome`, `CompiledScript`, `compile_script`, `evaluate`; private tokenizer and `_Parser` |
| `src/sieve_as_code/retroactive.py` | `preview`, `run`, `status`, `audit_all` with `RetroPreview`, `Entry`, `RetroReport`, `RetroStatus`, `RetroStatusReport`, `SkippedSnapshot`, `EarlierRun`, `UnpreviewedRun`, `RetroAudit`, `AuditRow`; private `_build`, `_entry`, `_prepare`, `_save_snapshot`, `_read_snapshot`, `_prune` |
| `src/sieve_as_code/model.py` | `UnsupportedSieve` |
| `src/sieve_as_code/backup.py` | `checksum`, `create_exclusive`, `SNAPSHOT_NAME`, `SNAPSHOT_TIME`, `snapshot_candidates` made importable (Unit 5 behaviour unchanged) |
| `src/sieve_as_code/apply.py` | `check_client` message made neutral (reads use it too) |
| `tests/unit/test_sieve_eval.py` | 26 test functions (4 property-based) |
| `tests/unit/test_retroactive.py` | 57 test functions (1 property-based) |
| `tests/fake_proton.py` | `messages list` honours `--to` through `recipients` |
| `README.md` | Status line |

## Requirement → implementation

| Requirement | File | Status |
|-------------|------|--------|
| FR-RETRO.1 | `retroactive.py:preview`, `_build`, `_entry` | Implemented; printing is Unit 9 |
| FR-RETRO.2 | `sieve_eval.py:compile_script`, `retroactive.py:_prepare` | Implemented |
| FR-RETRO.3 | `retroactive.py:run`, `_audit_run`, `_declared_differs` | Implemented; the prompts are Unit 9 |
| FR-RETRO.4 | `retroactive.py:_save_snapshot`, `_prune`, `status` | Implemented |
| FR-RETRO.5 | `retroactive.py:audit_all` | Implemented |
| US-4.1 to US-4.4 | `preview`, `run`, `status`, `audit_all` | Implemented |

No gaps.

## Business rule coverage

| BR | Implemented in | Tests |
|----|----------------|-------|
| BR-1 | `check_client` in every public function | `test_other_account_or_unconnected_client_is_refused_untouched` |
| BR-2 | `_live_filter`, `audit_all` | `test_unknown_and_disabled_filters_are_refused`, `test_duplicate_live_names_*`, `test_audit_all_counts_*` |
| BR-3 | `_message`, `_read_mail`, `_Mail.recipients` | `test_preview_reads_only_*`, `test_a_malformed_message_row_*`, `test_a_row_missing_a_field_*`, `test_a_failing_listing_propagates` |
| BR-4 | `_build` | `test_spam_is_excluded_and_counted_trash_is_not` |
| BR-5 | `_location`, `_date` | `test_location_comes_from_the_labels`, `test_entries_carry_the_preview_fields_*`, `test_an_impossible_timestamp_*` |
| BR-6 | `compile_script`, `_Parser` | `test_anything_else_is_unsupported`, `test_deep_nesting_*`, `test_any_text_compiles_or_is_unsupported` (PBT) |
| BR-7 | `_matcher`, `_wildcard`, `_address_part`, `_field_test` | `test_tests_match_as_the_subset_defines`, `test_is_and_contains_*` (PBT), `test_matches_agrees_*` (PBT), `test_wildcards_can_be_escaped`, `test_an_address_without_at_sign_*` |
| BR-8 | `evaluate`, `_if` | `test_branches_stop_and_comments`, `test_stop_ends_*`, `test_duplicate_targets_*`, `test_not_allof_and_anyof_*` (PBT) |
| BR-9 | `_resolve`, `_prepare` | `test_system_folders_custom_folders_and_labels_*`, `test_unsupported_filters_are_not_previewable_*` |
| BR-10 | `_field_test`, `_Mail.recipients` | `test_recipient_tests_search_once_per_key_*`, `test_eleven_recipient_keys_*`, `test_more_than_ten_recipient_keys_*` |
| BR-11 | `_prepare`, `_build` | `test_unsupported_filters_are_not_previewable_never_guessed` |
| BR-12 | `_flags`, `_entry` | `test_flag_commands_build_the_final_set`, `test_flags_and_expire_actions` |
| BR-13 | `_expire`, `_entry` | `test_expire_keeps_the_last_value`, `test_expire_alone_never_counts_a_message` |
| BR-14 | `_entry`, `_build` | `test_an_entry_exists_exactly_when_an_action_changes_the_message` (PBT), `test_nothing_changes_*`, `test_a_label_already_present_*` |
| BR-15 | `_declared_differs` | `test_declared_differs_warns_without_blocking`, `test_an_invalid_local_file_is_an_error` |
| BR-16 | `preview`, `status`, `audit_all` | `test_preview_reads_only_and_leaves_no_trace` |
| BR-17 | `run` | `test_nothing_to_do_needs_no_confirmation_and_writes_nothing` |
| BR-18 | `run` | `test_a_wrong_name_or_blank_reason_is_refused`, `test_a_failing_audit_on_refusal_is_raised` |
| BR-19 | `run` | `test_a_not_previewable_run_proceeds_without_a_snapshot` |
| BR-20 | `run`, `_save_snapshot` | `test_an_unwritable_snapshot_stops_before_anything_starts` |
| BR-21 | `_save_snapshot` | `test_a_confirmed_run_snapshots_then_applies_once_and_audits` |
| BR-22 | `run` | `test_a_confirmed_run_*`, `test_a_failing_apply_keeps_the_snapshot_and_is_audited`, `test_a_failed_run_covers_nothing_*` |
| BR-23 | `_audit_run`, `_result`, `_recorded_result`; `_audit.py:find_write` | `test_a_confirmed_run_*`, `test_a_failing_audit_never_replaces_the_report`, `test_a_run_with_no_recorded_result_*`, `test_a_failed_run_covers_nothing_*` |
| BR-24 | `_prune` | `test_snapshots_over_ten_days_old_are_pruned_and_audited`, `test_nothing_is_pruned_*`, `test_a_failed_removal_*`, `test_a_failing_prune_audit_is_reported` |
| BR-25 | `RetroReport.ok` | `test_a_wrong_name_*`, `test_a_failing_apply_*`, `test_a_failing_audit_never_replaces_the_report`, `test_results_are_frozen` |
| BR-26 | `is_snapshot_ref`, `_snapshot_path`, `_read_snapshot`, `_is_plan`, `_recent_snapshots`, `_statuses`, `status` | `test_status_takes_a_name_or_a_path`, `test_status_with_no_runs_*`, `test_status_lists_only_the_last_24_hours_*`, `test_status_of_a_filter_name_*`, `test_status_refuses_*`, `test_status_lists_every_run_*` |
| BR-27 | `_needed`, `_track`, `_status_of` | `test_status_reports_done_pending_and_gone`, `test_status_keeps_tracking_*`, `test_status_says_what_it_cannot_check`, `test_every_planned_action_is_compared_*` |
| BR-28 | `audit_all`, `_row` | `test_audit_all_counts_each_enabled_filter_over_one_listing`, `test_audit_all_with_no_enabled_filter_*` |
| BR-29 | all audit, snapshot and error paths | `test_no_private_text_reaches_the_audit_log_or_errors`, `test_a_confirmed_run_*` |
| BR-30 | `_sieve_eval.py:_skip_spam_guard`, `commands` | `test_the_proton_spam_guard_is_ignored_in_every_layout`, `test_the_guard_never_changes_an_outcome` (PBT), `test_a_script_of_only_the_guard_compiles_to_nothing`, `test_other_forms_of_the_guard_stay_unsupported` |
| BR-31 | `_claims`, `_without_covered` | `test_a_later_run_only_tracks_*`, `test_a_fully_covered_filter_can_still_be_run`, `test_only_runs_of_the_same_filter_*`, `test_an_unpreviewable_filter_has_no_coverage` |
| BR-33 | `_unpreviewed`; `_audit.py:writes` | `test_runs_without_a_preview_come_from_the_audit_log`, `test_status_of_a_filter_name_*` |

## Tests

- 571 tests in total, passing on Python 3.12, 3.13 and 3.14; line coverage 100%; ruff, black, mypy (strict) and vulture clean; `uv build` works.
- Build and test: `uv sync && make quality`.

## Implementation notes

- BR-18 gained one clause: a failing audit write on the refusal line raises.
- The `messages list` fields were checked against the installed `proton-cli` 4.3.0 (names and types only): `id`, `subject`, `from_name`, `from_address`, `time`, `unread`, `labels`; system label ids 0, 3, 4, 6, 7 match the folder listings.
- Found by running `retroactive-audit` on a real account (Unit 9 acceptance): Proton omits `from_name` for a sender without a display name, so BR-3 now treats an absent `from_name` as empty (`_retroactive.py:_message`, `test_an_absent_sender_name_counts_as_empty`). Minor gap, contained in this unit.
- Change (Gate 3 approved, RVQ-Q31): BR-30 makes Proton's generated spam guard a no-op in the preview, found on a real account where it made most web-UI-generated filters not previewable. Amends FR-RETRO.2; `retroactive-audit` there goes from 2 to 5 previewable filters of 11.
- Change (Gate 3 approved, RVQ-Q34): the preview states whether an earlier run still seems to be in progress and a run is refused while one does (BR-31); an HTTP 409 reads plainly (BR-32). Found on a real account: a run over about 12,400 messages took a long time, and a second run got a raw 409 after `proton` had retried for a while. The live busy-state test then showed ready, BUSY with the pending count, and ready again after the run finished.
- Found by the live busy-state test (RVQ-Q34, minor, inside this change): while Proton is busy `proton` keeps retrying for longer than the 30 s client timeout, so the timeout fired first and the 409 message never showed. A start with no answer now reads as likely busy (BR-32; `_client.py:apply_retroactively`; `test_a_start_with_no_answer_says_proton_may_be_busy`).
- Change (Gate 3 approved, RVQ-Q37): replaces the RVQ-Q34 busy check above with recorded facts (BR-23, BR-31, BR-32). Found on a real account: the preview said ready during a run started elsewhere, then reported its own unconfirmed attempt as an earlier run.
- Change (Gate 3 approved, RVQ-Q38): redesigned for parallel runs (BR-14, BR-17, BR-21, BR-26, BR-27, BR-31; snapshot format 2). BR-32 and the RVQ-Q37 refusal handling are removed.
- Change (Gate 3 approved, RVQ-Q39): status lists recent runs, one filter's or all, unpreviewed ones included (BR-26, BR-33); the preview supports `return` (BR-6; `test_return_ends_the_filter_as_stop_does`).
- RVQ-Q41 (Unit 2): the fake models `almost-all-mail` (`test_almost_all_mail_does_not_change_the_preview`, `test_status_sees_a_move_to_trash_as_done_with_almost_all_mail_on`). Seen on `proton-cli` 5.6.0, test account, mock mail: merging the three listings found every mock message with the setting on and off; a recipient search was stale just after a move and current 2 minutes later. The changed code has not run against a live account.
- Change (Gate 3 approved, RVQ-Q44): Spam is evaluated unless the script starts with a returning spam guard (BR-4, BR-30); `_sieve_eval.py:CompiledScript.excludes_spam`, `_retroactive.py:_build` and location `Spam`, `cli.py:_preview_lines`. Tests: `test_spam_is_left_out_only_behind_a_returning_guard`, `test_a_previewed_spam_message_is_tracked_like_any_other`, `test_a_move_is_listed_for_spam_unless_it_is_to_spam`, `test_only_a_guard_that_returns_excludes_spam`.

## Addendum — Unit 11 (RVQ-Q48)

BR-34 to BR-38 amend BR-10, BR-12, BR-13, BR-14 and BR-28; code and tests are traced in the Unit 11 summary (`_sieve_eval.py`, `_retroactive.py`).

## Change — spam-guard verification (issue #16, Gate 3 approved)

| Rule | File → function | Test |
|---|---|---|
| BR-39 | `_retroactive.py:_build` (`spam handling` in `approximate_by`); `cli.py:_preview_lines` | `test_a_preview_where_spam_decides_the_outcome_is_approximate`, `test_an_unmatched_spam_message_does_not_make_a_preview_approximate` |
| BR-4, BR-30 (verified, unchanged) | — | `tests/live/test_spam_matrix.py` (9 cells, `proton-cli` 5.7.0, opt-in) |

## Change — audit and earlier runs (issue #19)

| Rule | File → function | Test |
|---|---|---|
| BR-40 | `_retroactive.py:audit_all`, `_row`, `AuditRow.covered` | `test_the_audit_leaves_out_what_an_accepted_run_still_has_pending`, `test_the_audit_ignores_runs_that_covered_nothing` |

## Change — expiry as a checkable action (issue #20)

| Rule | File → function | Test |
|---|---|---|
| BR-41 | `_sieve_eval.py:MailMessage.expires`, `_retroactive.py:_message`, `_expiry_needed`, `_needed`, `_entry`, `_tracked`, `_track`, `_Stored.started` | `test_expire_is_an_action_checked_against_the_listing`, `test_a_filter_without_expire_never_looks_at_the_expiry`, `test_a_malformed_expires_is_an_unexpected_listing`, `test_a_nonsense_expiry_date_counts_as_missing`, `test_status_checks_a_saved_expiry_against_the_runs_own_day`, `test_status_cannot_date_a_snapshot_without_a_start_time` |
| BR-42 | `_retroactive.py:_Mail.audit`, `_expiry_needed`, `audit_all` | `test_the_audit_accepts_an_earlier_expiry_that_a_preview_would_reset` |
