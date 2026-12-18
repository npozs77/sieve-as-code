# Code Summary — Unit 12: Host-integration settings

## Traceability

| Requirement / rule | File → function | Test |
|---|---|---|
| NFR-SAFE.3, Unit 1 BR-23, Unit 12 BR-1 | `_settings.py:_audit_override`, `account_paths` | `test_the_audit_log_override_replaces_the_per_account_path`, `test_the_audit_log_override_expands_a_leading_tilde`, `test_an_empty_audit_log_override_is_unset`, `test_a_relative_or_directory_audit_log_override_is_rejected`, `test_a_bad_override_fails_every_command_with_exit_two` |
| Unit 12 BR-3 | `_audit.py:_append` (unchanged) | `test_two_accounts_append_to_one_override_file` |
| NFR-REL.3, Unit 1 BR-24 | `_settings.py:strict_version` | `test_strict_version_is_on_only_for_exactly_one` |
| NFR-REL.3, Unit 2 BR-23, Unit 12 BR-2 | `_client.py:_check_version`, `connect` | `test_strict_mode_refuses_an_old_or_unreadable_version`, `test_without_the_exact_setting_an_old_version_still_only_warns`, `test_strict_mode_accepts_the_tested_version` |
| FR-CLI.3 | `.env.example`, user guide configuration table | — |

## Tests

859 passing, line coverage 100%; ruff, black, mypy (strict) and vulture clean (`make quality`).
