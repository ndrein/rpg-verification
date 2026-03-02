# IBM RPG Semantic Equivalence Certificate Checker: Full Implementation Plan

## 1) Scope and Goal

Build a deterministic checker that verifies AI-generated semantic equivalence certificates for IBM RPG without executing the target program logic. The checker validates that:

- artifact identities are pinned and untampered,
- assumptions/environment are explicitly declared,
- VC inventory is complete and consistent,
- proof artifacts are complete and untampered,
- optional independent checker replay passes for each VC,
- coverage policy is satisfied.

The checker returns machine-readable `ok=true|false` with explicit failure reason.

## 2) Non-Goals (Initial Release)

- No direct theorem proving or VC generation inside this repo.
- No full RPG parser/semantics implementation in v1.
- No trust in AI output without independent replay capability.

## 3) Trust Model

Trusted components:

- This checker implementation.
- Cryptographic hash function (`sha256`).
- Optional external proof checker binary (when enabled).

Untrusted components:

- AI certificate/proof producer.
- Solver/proof generator.
- Any transformed IR supplied by producer.

Security objective: reject if any mismatch, missing object, or policy violation occurs.

## 4) Certificate Contract (v3)

Required top-level fields:

- `version`
- `identity`
- `assumptions`
- `mapping`
- `vcs`
- `proofs`
- `coverage`

### 4.1 Identity

- `identity.legacy.path`
- `identity.legacy.sha256`
- `identity.modern.path`
- `identity.modern.sha256`
- `identity.compiler` (non-empty object; compiler/runtime/PTF pins)
- `identity.checker_profile`

### 4.2 Assumptions

Object describing language subset and runtime model (CCSID, decimal settings, SQL mode, indicator policy, etc.). Presence is mandatory; semantics are policy-enforced in later phases.

### 4.3 Mapping

Object for symbol/procedure correspondence between legacy and modern programs. Presence mandatory; deeper semantic checks phased later.

### 4.4 Verification Conditions

Each VC entry:

- `id`
- `formula`
- `sha256` where hash is computed over canonicalized formula text.

Rules:

- VC IDs unique.
- VC hash must match canonicalized formula.

### 4.5 Proof Inventory

Each proof entry:

- `vc_id`
- `format` (e.g., `alethe`, `cpc`)
- `path`
- `sha256`

Rules:

- exactly one proof per VC,
- no orphan proofs,
- proof files must exist and hash-match.

### 4.6 Coverage

- `required_units`
- `proven_units`
- `excluded_units`

Policy:

- all required units must be proven,
- exclusions rejected by default (`--allow-exclusions` to override).

## 5) Checker Pipeline

1. Parse certificate JSON and enforce strict structure.
2. Re-hash source artifacts (`legacy`, `modern`) and compare.
3. Canonicalize each VC formula and verify VC hash.
4. Validate proof inventory completeness and proof hashes.
5. Enforce coverage policy.
6. Optional: replay each proof via external checker command template.
7. Emit deterministic JSON verdict.

## 6) CLI/API

Primary CLI:

```bash
python3 verifier.py --cert path/to/certificate.json
```

Optional flags:

- `--checker-cmd 'carcara check {proof}'`
- `--checker-timeout-s 15`
- `--allow-exclusions`

Output schema:

- success: `ok=true`, counts, independent-checker status/results
- failure: `ok=false`, `error` message

## 7) Repository Architecture

- `verifier.py`: pipeline, CLI, deterministic error reporting.
- `ir.py`: certificate dataclasses shared by parser/checker.
- `tests/`: regression harness and local fixtures.
- `README.md`: operator instructions and contract summary.

## 8) Quality Gates

Required for merge:

- deterministic regression pass (`make test`),
- negative tests for each failure class,
- no silent fallback behavior.

Failure classes covered in v1:

- malformed certificate,
- source hash mismatch,
- VC hash mismatch,
- proof hash mismatch,
- incomplete VC/proof mapping,
- coverage gap,
- external checker failure/timeout.

## 9) Phase Plan

### Phase 1 (implemented in this repo revision)

- strict certificate parser,
- identity hashing,
- VC canonicalization + hash checks,
- proof inventory hash checks,
- coverage policy checks,
- optional external checker integration,
- deterministic JSON output and regression tests.

### Phase 2

- schema file + schema version compatibility checks,
- richer assumption policy (required keys by feature usage),
- signed certificate envelope (producer identity).

### Phase 3

- deterministic VC regeneration from normalized IR and VC equivalence checks,
- mandatory independent checker in CI profile.

### Phase 4

- IBM i metadata integration (`QBNRMODI`, `QBNLPGMI`) to verify module/object assumptions,
- profile packs per RPG version/PTF baseline.

### Phase 5

- audit bundle output (attestation record, replay logs, evidence hashes),
- compliance-grade reporting and retention strategy.

## 10) Operational Recommendations

- Pin compiler/runtime/PTF versions in every certificate.
- Treat missing assumption fields as hard failures once Phase 2 policy lands.
- Require external checker replay in production, even if optional in local dev.
- Keep checker and proof producer separate in supply chain.

## 11) Definition of Done

A certificate is accepted only if all structural, cryptographic, coverage, and optional replay checks pass under pinned identity and policy.
