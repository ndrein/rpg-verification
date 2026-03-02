# Phase A Execution Backlog

## Scope
Deliver grammar+IR foundations and machine-checkable proof obligations for the current verifier.

## Work Packages

### A1. Certificate Schema v2
1. Create `schema/proof_certificate_v2.json`.
2. Make obligations structured:
- `trace_equivalence`
- `state_relation`
- `coverage_policy`
- `termination_guard`
3. Add strict schema validation before verification.
Done when: malformed/underspecified certificates are deterministically rejected.

### A2. IR Extraction Layer
1. Add `ir.py` with a normalized instruction set.
2. Move parser outputs to IR rather than ad hoc dicts.
3. Keep file/line metadata on each IR node.
Done when: legacy and modern frontends both emit equivalent IR primitives.
Status: Mostly complete. `ir.py` is added, both parsers lower into shared typed IR nodes, and line metadata is now propagated into IR and mismatch diagnostics. Remaining work: optional column/file metadata and richer source spans.

### A3. Expression Engine Hardening
1. Add parser tests for precedence and parentheses depth.
2. Expand unary/binary operator coverage.
3. Validate `%BIF` hook semantics with a table-driven mechanism.
Done when: expression conformance suite has zero unexpected failures.
Status: Implemented. Added table-driven conformance fixtures in `tests/expression_cases.json` and deterministic runner `tests/run_expression_conformance.py`, integrated into regression via `tests/run_regression.py --suite extended|all`.

### A4. Coverage Policy Strengthening
1. Add policy checks for string domains and enum completeness where required.
2. Add minimum distinct-record requirement for file tests.
3. Include policy diagnostics with exact missing obligations.
Done when: domain-gap adversarial fixtures are rejected before simulation.
Status: Implemented. v2 coverage policy now supports `string_fields`, `required_enum_coverage`, and `min_distinct_records`, with deterministic pre-simulation diagnostics.

### A5. Harness and Regression Organization
1. Introduce `tests/` with per-track fixture folders.
2. Replace shell-only checks with deterministic Python runner.
3. Keep shell scripts as convenience wrappers.
Done when: single command runs all positive/negative regression suites.
Status: Implemented runner at `tests/run_regression.py`; wrappers `test_verifier.sh` and `run_extended_tests.sh` now delegate to suite selection (`basic`, `extended`, `all`).

## Immediate Next Actions
1. Expand parser/IR support and semantics for additional realistic RPG constructs (track 1 + track 5).
2. Begin Track 6 indicator/status timeline fixtures (`%FOUND`, `%STATUS`, richer `*IN` interactions).
3. Add per-track fixture folder structure under `tests/` and migrate case metadata into track-scoped fixtures.

## Risks
1. Full grammar expansion can destabilize existing subset behavior.
Mitigation: freeze current fixtures and require no-regression gate.
2. Proof schema changes may invalidate existing certificates.
Mitigation: support `v1` and `v2` during transition.
