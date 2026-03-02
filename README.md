# RPG Equivalence Verifier (Prototype)

Deterministic, certificate-driven equivalence verifier for a constrained subset of legacy fixed-format RPG and modern free-form RPGLE.

The verifier checks source hash pinning, schema/certificate validity, finite-domain simulation, and structured obligations such as trace/state relation and coverage policy constraints.

## Status

- Current implementation is a focused prototype with partial RPG coverage.
- Regression suites include both positive and negative fixtures.
- Output is deterministic JSON (`ok=true|false`) suitable for CI gates.

## Requirements

- Python 3.11+ (no third-party runtime dependencies)

## Quick Start

```bash
python3 verifier.py \
  --legacy legacy_ancient.rpg \
  --modern modern_free.rpgle \
  --cert proof_certificate.json
```

## Run Tests

```bash
# Basic smoke regression
./tests/run_regression.py --suite basic

# Extended regression + expression conformance
./tests/run_regression.py --suite extended

# Full deterministic suite
./tests/run_regression.py --suite all
```

Or via `make`:

```bash
make test-basic
make test-extended
make test
```

## Repository Layout

- `verifier.py`: parser, IR lowering, interpreter, certificate checks.
- `ir.py`: shared normalized IR dataclasses.
- `schema/`: certificate schemas.
- `tests/`: deterministic regression and expression conformance harness.
- `cases/`: hand-curated equivalence/non-equivalence fixtures.
- `generated/`: generated case artifacts and summaries.
- `ROADMAP.md`: phase roadmap and scope progression.
- `REMAINING_TASKS.md`: actionable backlog linked to roadmap phases.

## CI

GitHub Actions workflow runs the full suite on push and pull request:

- `.github/workflows/ci.yml`

## Known Limits

- RPG grammar/semantics coverage is intentionally incomplete.
- Proof obligations are partially structured and partially hardcoded.
- Finite-domain soundness depends on certificate domain and coverage policy quality.

