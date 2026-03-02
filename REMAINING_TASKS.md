# Remaining Tasks

This file tracks actionable work not yet complete from `ROADMAP.md` and `REMAINING_FUNCTIONALITY_PLAN.md`.

## Priority 0: CI/Repo Hygiene

- [x] Add root `README.md` with setup, test, and scope notes.
- [x] Add root `.gitignore`.
- [x] Add `Makefile` test shortcuts.
- [x] Add GitHub Actions CI for deterministic regression suite.
- [ ] Add branch protection + required status checks after first push.
- [ ] Add CODEOWNERS and PR/issue templates (optional governance hardening).

## Priority 1: Parsing + IR Expansion (Phase B)

- [ ] Add parser support for additional high-frequency RPG forms (`ELSEIF`, more opcodes, richer fixed-format variants).
- [ ] Preserve richer source spans and verify diagnostics consistently include source locations.
- [ ] Add parser corpus fixtures for accepted/rejected realistic inputs.

## Priority 2: File I/O + Indicator/Status Semantics (Phase B)

- [ ] Extend beyond current `%FOUND/%STATUS` foundation for `READ`/`CHAIN` into `READE`, `READP`, `SETLL`, `SETGT`, `UPDATE`, `DELETE`.
- [ ] Expand deterministic fixtures around status/indicator transitions and edge cases.

## Priority 3: Control Flow + Procedures (Phase B/C)

- [ ] Implement `SELECT/WHEN`, loop variants, `LEAVE`, and `ITER`.
- [ ] Implement subroutine/procedure call semantics with scoped parameter-passing subset.
- [ ] Add CFG-normalized fixtures for branch/loop behavior.

## Priority 4: Proof System Tightening (Phase D)

- [ ] Enforce all declared obligations from certificate schema rather than relying on hardcoded subsets.
- [ ] Add replayable proof-failure diagnostics and machine-checkable obligation traces.
- [ ] Add malformed-certificate negative fixtures for each required obligation type.

## Priority 5: Runtime Environment + Error Semantics (Phase C)

- [ ] Add certificate/environment assumptions (CCSID, collation, date/job attrs).
- [ ] Add error/exception modeling (`MONITOR`, `(E)` extenders subset).
- [ ] Reject certificates that omit required environment assumptions for covered features.
