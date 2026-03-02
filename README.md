# RPG Certificate Checker (Plan-Driven)

This repository contains a deterministic checker for AI-generated semantic equivalence certificates for IBM RPG artifacts.

## What It Verifies

- source artifact hash pinning (`legacy` and `modern`),
- VC integrity (canonicalized formula hash),
- proof inventory completeness (1 proof per VC),
- proof artifact integrity (file hash),
- coverage policy (`required_units` subset of `proven_units`),
- optional external proof checker replay.

## Run

```bash
python3 verifier.py --cert tests/fixtures/certificate_valid.json
```

With independent checker replay:

```bash
python3 verifier.py \
  --cert tests/fixtures/certificate_valid.json \
  --checker-cmd 'cat {proof} >/dev/null'
```

## Test

```bash
make test
```

## Plan

Full implementation details are in:

- `IMPLEMENTATION_PLAN.md`

## Current Status

- Phase 1 from `IMPLEMENTATION_PLAN.md` is implemented.
- Later phases (schema hardening, VC regeneration, IBM i metadata integration) are documented but not yet implemented.
