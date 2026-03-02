# RPG Formal Verification Roadmap

## Objective
Build a deterministic, certificate-driven equivalence verifier for legacy fixed-format RPG and modern free-form RPGLE with broad semantic coverage and reproducible true/false verdicts.

## Current Baseline (as of 2026-03-02)
- Prototype verifier exists (`verifier.py`) with a constrained RPG subset.
- Deterministic source hash pinning and exhaustive finite-domain checking are implemented.
- Coverage-policy guardrails include numeric/string/enum/min-distinct checks.
- Deterministic Python regression runner exists (`tests/run_regression.py`) and powers shell wrappers.
- `%FOUND/%STATUS` foundation is implemented for `READ` and `CHAIN`.

## Phase Plan

### Phase A: Foundations (complete)
1. Formal grammar and normalized IR v1.
2. Exact type/value model v1 (int/char/indicator + decimal scaffolding).
3. Expression semantics engine v1 (precedence, parentheses, BIF hooks).
4. Structured proof certificate schema v2 (machine-checkable obligations).
5. Conformance harness + differential fixture format.

### Phase B: Core RPG Operational Semantics
1. Full control-flow coverage (`IF/ELSEIF/SELECT`, `DO*`, `LEAVE/ITER`, subroutines).
2. File I/O state machine (`READ/READE/READP/SETLL/SETGT/CHAIN/WRITE/UPDATE/DELETE`).
3. Indicator semantics and `%FOUND/%EOF/%STATUS` interactions.
4. DS/overlay semantics and aliasing.

### Phase C: Advanced Semantics
1. Procedure/prototype/call semantics (by-ref/by-val/optional parms).
2. Error/exception semantics (`MONITOR`, `(E)` extenders, status handling).
3. Runtime environment model (CCSID, collation, job settings).
4. SQL and external-call contracts.

### Phase D: Soundness + Scale
1. Structured obligations only (remove textual obligations).
2. Solver-backed obligation checking with replay logs.
3. Abstraction/refinement loop for larger programs.
4. Corpus-level verification pipeline.

## Completion Criteria
- For each semantics family: spec doc, parser+IR support, interpreter/checker support, positive/negative tests, at least one equivalence fixture.
- Deterministic `true/false` output for every verification run.
- Reproducible CI pipeline that validates all fixtures.
