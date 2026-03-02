# Agent Learnings Log

## Purpose
Capture high-value implementation decisions, pitfalls, and reproducible findings for future agents working in this repository.

## 2026-02-17 Initial Baseline
1. Existing verifier uses a strict subset parser and interpreter (`verifier.py`).
2. Verification is deterministic and source-bound via SHA-256 hashes in certificates.
3. Domain exploration is exhaustive only within certificate-declared finite bounds.

## Proven Findings
1. Domain-gap unsoundness exists if coverage policy is weak/disabled.
- Repro: `run_extended_tests.sh` -> domain-gap cases.
- Learning: finite-domain proofs must include boundary policies tied to program conditions.

2. Expression precedence bug caused false negatives and is now fixed.
- Repro fixture: `cases/expr_precedence`.
- Learning: evaluator must match language precedence or equivalence results are unreliable.

3. Realistic RPG syntax support remains partial.
- Current parser accepts more constructs than initial version (`dcl-f`, `%eof`, `EVAL`, `SETON`, basic `CHAIN`), but still does not model full production semantics.
- Learning: parser expansion without corresponding runtime semantics can shift failures from parse-time to behavioral mismatch.

## Design Decisions
1. Keep deterministic checker behavior as a hard invariant.
2. Prefer explicit certificate policies over implicit assumptions.
3. Treat I/O traces + mapped state relation as primary observational equivalence.

## Operational Notes
1. `run_extended_tests.sh` is the quickest regression signal.
2. `test_verifier.sh` must stay green for baseline behavior.
3. This workspace is not a git repo; do not rely on git status/history.

## Next Priority (for future agents)
1. Add machine-checked certificate schema v2 and strict validation.
2. Introduce normalized IR layer shared by both frontends.
3. Replace textual proof obligations with structured obligation objects.
4. Expand file/status semantics (`READE/READP/SETLL/SETGT/UPDATE/DELETE`, `%FOUND`, `%STATUS`).

## 2026-02-17 Phase A Progress Update
1. Added schema-v2 artifacts:
- `schema/proof_certificate_v2.json` (JSON Schema reference).
- `proof_certificate_v2.json` (working structured-obligations certificate).

2. Verifier now supports certificate versions `1.0` and `2.0`:
- `validate_certificate` enforces required shape for both versions.
- v2 pulls relation from `proof.obligations.state_relation.pairs`.
- v2 loop guard comes from `proof.obligations.termination_guard.max_loop_iterations`.
- coverage policy resolves from `proof.obligations.coverage_policy` in v2.

3. Regression impact:
- Existing v1 tests still pass.
- New `base_equiv_v2` test passes in `run_extended_tests.sh`.

4. Additional parser/evaluator learnings retained:
- `*on/*off` tokenization required ordering fix in expression lexer.
- Legacy fixed-format requires support for both standalone and positioned operation forms.

5. IR normalization milestone completed:
- New module: `ir.py` defines typed IR nodes (`IRAssign`, `IRRead`, `IRChain`, `IRWrite`, `IRIf`, `IRWhile`, etc.).
- Both frontends now parse to intermediate dict AST and lower into shared typed IR before execution.
- Interpreter and coverage-policy threshold extraction now operate on IR, not parser dicts.
- Learning: this reduces future semantic drift between legacy and modern frontends and makes proof obligations easier to attach to stable node types.

6. Source-location diagnostics added:
- Parsers now preserve source line numbers on statements, lowered into IR `loc`.
- I/O events carry `loc`; event mismatch errors now report `(legacy line X, modern line Y)`.
- Learning: location-aware diagnostics substantially reduce iteration time when investigating inequivalence counterexamples.

7. Source span format upgraded to `file:line:col`:
- IR location now uses `SourceLoc` (`ir.py`).
- Verifier now parses with real source path names and reports mismatches using full spans.
- Example diagnostic shape:
  `event payload mismatch ... (legacy path/to/a.rpg:14:1, modern path/to/b.rpgle:19:1)`.

8. Runtime certificate validation tightened:
- Added unknown-key rejection for major certificate objects.
- Enforced `field_domains` keys to exactly match `record_fields`.
- Added stronger shape checks for v1 and v2 relation/obligation objects.
- For v2, verifier attempts JSON Schema validation using `schema/proof_certificate_v2.json` when `jsonschema` is available; otherwise strict built-in checks are still enforced.

9. Structured counterexample output is now first-class:
- `verifier.py` supports `--counterexample-out <path>`.
- On proof failure, JSON includes `input_index`, diverging `event_index`, concrete input records, both events/states, and source spans.

10. Automated synthesis verification completed:
- Script: `generate_programs_and_verify.py`.
- Generates multiple non-trivial equivalent legacy/modern pairs plus slight-behavior mutants.
- Produces v2 certificates and verifies:
  - equivalent pair accepted (`ok=true`),
  - mutant rejected (`ok=false`) with deterministic counterexample.
- Current summary (`generated/summary.json`): `all_passed=true`, `equivalent_pass=3`, `mutant_fail=3`.

11. Environment note:
- Use `python3` (not `python`) in this workspace scripts/commands.

## Coordination Note
No dedicated subagent interface is available in this execution environment. Use track-based work partitioning (`SEMANTICS_TRACKS.md`) as the handoff contract between future agents.

## 2026-03-02 Phase A A4/A5 Progress Update
1. Coverage-policy strengthening landed:
- New v2 policy keys: `string_fields`, `required_enum_coverage`, `min_distinct_records`.
- Verifier now validates and enforces these checks before simulation with deterministic diagnostics.
- JSON schema updated: `schema/proof_certificate_v2.json`.

2. New negative policy fixtures added:
- `cases/coverage_policy/cert_enum_incomplete_v2.json`
- `cases/coverage_policy/cert_min_distinct_records_v2.json`

3. Deterministic Python regression runner added:
- `tests/run_regression.py` with suites `basic`, `extended`, and `all`.
- Shell wrappers preserved for convenience:
  - `test_verifier.sh` -> `--suite basic`
  - `run_extended_tests.sh` -> `--suite extended`

4. Regression signal after change:
- `./tests/run_regression.py --suite all` passes with all baseline and new negative-policy checks.

## 2026-03-02 Phase A A3 Completion Update
1. Added table-driven expression conformance suite:
- Fixture file: `tests/expression_cases.json`.
- Covers precedence, parentheses depth, unary minus, mixed arithmetic, `%eof`, `%dec`, condition evaluation, and modern condition parsing.

2. Added deterministic runner:
- `tests/run_expression_conformance.py`.
- Returns non-zero on any mismatch and prints per-case PASS/FAIL diagnostics.

3. Integrated into regression flow:
- `tests/run_regression.py --suite extended|all` now executes expression conformance after verifier scenarios.
- `run_extended_tests.sh` inherits expression conformance checks through `--suite extended`.

## 2026-03-02 Post-Phase-A Planning + Execution Update
1. Added comprehensive remaining-functionality blueprint:
- `REMAINING_FUNCTIONALITY_PLAN.md` defines parallelized stream model (subagent-style tracks), dependencies, milestones, and exit criteria.
- Explicitly documents environment constraint: no true subagent interface; use parallel track execution + handoff artifacts.

2. Executed Milestone M1 (Track 6 foundation):
- `%FOUND(file)` and `%STATUS(file)` BIF evaluation added to `to_value`.
- Runtime updates:
  - `READ` now sets `%found_<file>` and `%status_<file>` (`0` on success, `1211` on EOF).
  - `CHAIN` now sets `%found_<file>` and `%status_<file>` (`0` on found, `1218` on not found).

3. Added indicator/status fixtures and regression:
- New case folder: `cases/indicator_status/`.
- Files:
  - `legacy_ancient.rpg`
  - `modern_free.rpgle`
  - `modern_mutant.rpgle`
  - `proof_certificate_equiv_v2.json`
  - `proof_certificate_mutant_v2.json`
- Regression entries:
  - `indicator_status_equiv` (must pass)
  - `indicator_status_mutant_rejected` (must fail with counterexample)
