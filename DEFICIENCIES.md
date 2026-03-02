# Deficiencies Found via Extended Non-Trivial RPG Tests

## How to Reproduce
Run:

```bash
cd /workspace
./run_extended_tests.sh
```

## Additional Non-Trivial Cases Added
- Equivalent, more complex pair:
  - `cases/complex_equiv/legacy_ancient.rpg`
  - `cases/complex_equiv/modern_free.rpgle`
  - `cases/complex_equiv/proof_certificate.json`
- Adversarial domain-gap pair:
  - `cases/domain_gap/legacy_ancient.rpg`
  - `cases/domain_gap/modern_free.rpgle`
  - `cases/domain_gap/proof_certificate_narrow.json`
  - `cases/domain_gap/proof_certificate_expanded.json`
- Parser-limit realism pair:
  - `cases/parser_limits/legacy_realistic.rpg`
  - `cases/parser_limits/modern_realistic.rpgle`
- Expression-precedence pair:
  - `cases/expr_precedence/legacy_ancient.rpg`
  - `cases/expr_precedence/modern_free.rpgle`
  - `cases/expr_precedence/proof_certificate.json`

## Findings
1. Finite-domain proof certificates are not globally sound by default, but now can be constrained by policy.
- Evidence:
  - `domain_gap_narrow_rejected_by_coverage` now fails with a coverage-policy error.
  - `domain_gap_expanded_fails` fails with `proof_certificate_expanded.json`.
- Root cause:
  - Checker proves over `io_model.field_domains` and `max_input_length`; without policy this can omit distinguishing inputs.
- Impact:
  - A non-equivalent transformation can still be accepted if policy is disabled or too weak.

2. Grammar/semantics coverage remains partial for real RPG.
- Evidence:
  - Legacy/modern parser-limit cases now parse further, but still fail equivalence on behavioral mismatch (`event length mismatch`).
- Root cause:
  - Parser supports an expanded subset but not full production RPG opcodes/BIFs and file semantics.
- Impact:
  - Most production RPG programs cannot be verified by this implementation.

3. Arithmetic precedence false-negative was fixed.
- Evidence:
  - `expr_precedence_now_passes` now succeeds for equivalent staged vs inline arithmetic.

4. Certificate obligations text is still informational only.
- Evidence:
  - `proof.obligations` text is never parsed or enforced.
- Root cause:
  - Checker ignores obligation language and validates only hardcoded checks.
- Impact:
  - Certificate can claim stronger proof obligations than actually verified.

## Current Strength Demonstrated
- For the supported subset, deterministic acceptance/rejection works and is reproducible.
- Hash pinning prevents certificate reuse across modified source text.
