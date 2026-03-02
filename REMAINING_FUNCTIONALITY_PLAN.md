# Remaining Functionality Execution Plan (Post-Phase A)

## Execution Model
- This environment does not expose true subagents.
- We will execute in **subagent-style parallel tracks** with strict interfaces and handoff artifacts:
  - Shared IR contract: `ir.py`
  - Shared certificate contract: `schema/proof_certificate_v2.json`
  - Shared deterministic regression entrypoint: `tests/run_regression.py`

## Global Exit Criteria
1. Deterministic `ok=true/false` outcomes for all fixtures.
2. No textual-only proof claims; all checked obligations are structured.
3. Every implemented semantics family has positive + negative fixtures and regression coverage.
4. Reproducible single-command regression for all tracks.

## Workstreams (Parallelizable)

### Stream A: Parsing + IR Expansion (Track 1)
Scope:
1. Add parser support for missing high-frequency RPG forms (`ELSEIF`, additional opcodes, richer fixed-format variants).
2. Preserve full source spans (`file:line:col`) on all lowered nodes.
3. Add parse corpus with accepted/rejected fixtures.

Deliverables:
- Parser support changes in `verifier.py`
- New fixtures in `tests/tracks/parser/`
- Regression suite tag: `parser`

Dependencies:
- None (can start immediately)

### Stream B: File I/O State Machine + Status/Indicators (Tracks 5+6)
Scope:
1. Formalize and implement per-op updates for `%EOF`, `%FOUND`, `%STATUS`, indicator side effects.
2. Cover at minimum `READ`, `CHAIN`; then extend to `READE`, `READP`, `SETLL`, `SETGT`, `UPDATE`, `DELETE`.
3. Emit deterministic diagnostics for file/status mismatches.

Deliverables:
- Runtime updates in `verifier.py`
- Fixtures in `cases/indicator_status/` and `tests/tracks/io_status/`
- Regression suite tag: `io_status`

Dependencies:
- Minimal parser support for added ops

### Stream C: Control Flow + Procedures (Tracks 4+7)
Scope:
1. Implement missing structured control flow forms (`SELECT/WHEN`, loop variants, `LEAVE/ITER`).
2. Implement subroutine/procedure call semantics and parameter passing subset.
3. Add CFG-normalized obligations hooks.

Deliverables:
- IR and interpreter additions
- Fixtures in `tests/tracks/control_flow/` and `tests/tracks/procedures/`

Dependencies:
- Stream A parser/IR improvements

### Stream D: Proof System Tightening (Track 10)
Scope:
1. Extend obligation schema with typed checks for step simulation/invariants/ranking.
2. Add checker replay payloads for proof-failure explainability.
3. Remove residual non-checked textual claims.

Deliverables:
- `schema/proof_certificate_v2.json` extensions
- Verifier obligation checker modules/functions
- Negative malformed-certificate fixtures

Dependencies:
- Stream A/B/C semantics stable enough to encode obligations

### Stream E: Runtime Environment + Error Semantics (Tracks 8+9)
Scope:
1. Add environment contract fields (CCSID/collation/date format/job attrs).
2. Add error/exception trace modeling (`MONITOR`, `(E)` extenders subset).
3. Reject certificates that omit required environment assumptions.

Deliverables:
- Schema + verifier environment validation
- Fixtures in `tests/tracks/runtime_env/` and `tests/tracks/errors/`

Dependencies:
- Stream D obligation framework for exceptional-path obligations

## Sequenced Milestones

### Milestone M1 (Immediate)
1. Deliver `%FOUND/%STATUS` foundation for `READ`/`CHAIN`.
2. Add positive + negative indicator/status fixtures.
3. Integrate into extended regression.

### Milestone M2
1. Expand parser coverage for additional realistic constructs.
2. Add parser corpus harness and parser-focused suite.

### Milestone M3
1. Add control-flow variants and proof hooks.
2. Add step-simulation obligation checks.

### Milestone M4
1. Add runtime environment and error semantics.
2. Enforce env assumptions in certificate validation.

## Risk Controls
1. No semantic feature merges without positive+negative fixtures.
2. Keep behavior deterministic; any nondeterminism is a blocker.
3. Use incremental schema versioning and backward compatibility gates.
4. Maintain fast smoke suite (`basic`) and comprehensive suite (`all`).

## Command Surface
1. `./tests/run_regression.py --suite basic`
2. `./tests/run_regression.py --suite extended`
3. `./tests/run_regression.py --suite all`
