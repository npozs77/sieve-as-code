# Business Logic Model — Unit 11: Preview parity

## Overview
`_build` compiles the script, resolves targets, reads the groups and recipient searches it needs, evaluates every message, and sorts the messages the script acts on into visible, expiry-only and already matching. `preview` and `audit_all` both call `_build`, so their counts cannot differ. Rules: Unit 8 BR-34 to BR-38, Unit 2 BR-22, and BR-1 to BR-6 here.

## Data structures
| Name | Shape |
|---|---|
| `CompiledScript` (internal) | adds `groups: tuple[str, ...]`, `approximate: bool` |
| `Outcome` (internal) | adds `noop_flags: bool` |
| `RetroPreview` (public) | adds `already: int`, `noop_flags: int`, `drafts: int`; `approximate` also true for a unicode comparator |
| `AuditRow` (public) | adds `visible`, `expiry_only`, `already`, `drafts`, `noop_flags` (ints; 0 when not previewable); `changes` stays |

## Flow
1. `_prepare`: `compile_script` → targets → groups via `contact_group` (BR-3, BR-4) → a reason string or the prepared script.
2. Per message: `evaluate` → `_entry` (Unit 8 BR-38) → entry, or `already`, or nothing; `noop_flags` and `drafts` tallied.
3. `preview` returns the entries sorted as before (Unit 8 BR-14); `audit_all` maps each preview to an `AuditRow` and writes its one `check` line unchanged.
