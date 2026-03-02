# Synthesis Runbook

## Goal
Automatically generate RPG program pairs with:
1. equivalent behavior (should verify `ok=true`), and
2. slightly different behavior (should verify `ok=false` with counterexample).

## Command
```bash
cd /workspace
./generate_programs_and_verify.py
```

## Artifacts
- Generated cases under `generated/case_*`:
  - `legacy_ancient.rpg`
  - `modern_equiv.rpgle`
  - `modern_mutant.rpgle`
  - `proof_equiv_v2.json`
  - `proof_mutant_v2.json`
  - `counterexample_mutant.json` (on rejection)
- Summary report:
  - `generated/summary.json`

## Expected Outcome
- `equivalent_pass == number_of_cases`
- `mutant_fail == number_of_cases`
- `all_passed == true`

## Notes
- Generator uses coverage policy with boundary values and `max_input_length=2` for practical runtime.
- Mutants intentionally change `qty >= threshold` to `qty > threshold`, producing deterministic divergence counterexamples.
