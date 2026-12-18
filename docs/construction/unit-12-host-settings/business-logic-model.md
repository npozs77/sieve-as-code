# Business Logic Model — Unit 12: Host-integration settings

`account_paths` takes `audit_log` from the override when set (Unit 1 BR-23), else from the state root. `connect` asks `strict_version()` (Unit 1 BR-24) and passes it to the version check, which raises instead of warning (Unit 2 BR-23). No data structures change.
