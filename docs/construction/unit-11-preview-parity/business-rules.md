# Business Rules — Unit 11: Preview parity

Unit 11 builds the addenda rows of Unit 2 BR-22, Unit 8 BR-34 to BR-38 and Unit 9 BR-23; those rows are not restated here. The rules below are the build-level ones they leave open.

| ID | Rule (condition → outcome) | Source |
|----|----------------------------|--------|
| BR-1 | `compile_script` also returns the contact-group names (`groups`) and whether the script is `approximate` through a comparator (Unit 8 BR-35). `Outcome` gains `noop_flags` (true when a non-system flag action ran, Unit 8 BR-37). `MailMessage` gains no field: group membership is a lookup by sender address, not a message property. | FR-RETRO.2 |
| BR-2 | A message is **acted on** when its `Outcome` has a `fileinto` target, a system flag or `expire`; the three classes of Unit 8 BR-38 partition the acted-on messages, so `visible + expiry_only + already` is the number of messages the script acts on. A message with only a no-op flag is not acted on and only adds to `noop_flags`. | FR-RETRO.1 |
| BR-3 | Evaluation order per filter: compile, resolve targets (Unit 8 BR-9), read groups, then evaluate. Each distinct group name is read once per `preview` or `audit_all` call and shared by the filters of that call, as the recipient searches are. A filter needing no group makes no `contacts` call. | FR-RETRO.2 |
| BR-4 | A `ClientError` from `contact_group` with an `exit_code` (`proton` refused) → that filter is not previewable, reason `contact group not readable`; with no `exit_code` (unexpected output) it propagates as for any other client read (Unit 8 BR-3). Neither the group name nor an address is put in a reason or the audit log. | FR-RETRO.2, NFR-SAFE.2 |
| BR-5 | `drafts` counts the entries whose labels hold `1` or `8`; the preview lists them like any entry. | FR-RETRO.5 |
| BR-6 | Tests: one per construct at the `proton-cli` fake, which gains `contacts groups get`; property tests (Hypothesis): `i;octet` and `i;ascii-casemap` agree on equal-case input, `:list` membership ignores case, BR-2's partition holds on any mailbox, and `preview(name).entries` equals the entries `audit_all` counts for that filter. No test or fixture uses real names, addresses or group names. | NFR-TEST.1, FR-RETRO.2 |
