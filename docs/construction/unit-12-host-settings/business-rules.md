# Business Rules — Unit 12: Host-integration settings

Unit 12 builds the addenda rows of Unit 1 BR-23 and BR-24 and Unit 2 BR-23; those rows are not restated here. The rules below are the build-level ones they leave open.

| ID | Rule (condition → outcome) | Source |
|----|----------------------------|--------|
| BR-1 | `account_paths` reads `SIEVE_AS_CODE_AUDIT_LOG` once per call; invalid → `ValidationError` before any path is returned, so every command fails with exit 2 and the message names the variable. | NFR-SAFE.3 |
| BR-2 | `connect` calls `strict_version()` before the version probe; only the version step changes, the session and fingerprint steps follow as before. | NFR-REL.3 |
| BR-3 | Tests: each variable unset, empty, valid and invalid; strict with an older, an unreadable and a current version; default warn-and-continue unchanged with the variable absent or not `1`; one audit file receives the lines of two accounts. | NFR-TEST.1 |
