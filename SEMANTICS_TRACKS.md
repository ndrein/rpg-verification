# Semantics Tracks and Per-Track Plan

Each track is independently shippable but must conform to shared IR and certificate rules.

## Track 1: Lexing/Parsing
1. Define grammar modules for fixed-format and free-form RPG.
2. Emit unified AST preserving source locations.
3. Lower AST to normalized IR.
4. Add parse corpus tests (accepted/rejected fixtures).
Exit criteria: 95%+ parse rate on target corpus; no ambiguous lowering.

## Track 2: Types and Storage
1. Add scalar types: int, packed, zoned, char, date/time/timestamp, indicator.
2. Define coercion/truncation/rounding rules.
3. Add DS and array storage layout model.
Exit criteria: deterministic bit/field-level behavior for conversion test suite.

## Track 3: Expressions and BIFs
1. Expand expression parser to full operator set and precedence.
2. Implement core BIF semantics table (`%DEC`, `%INT`, `%SUBST`, `%LEN`, `%TRIM`, `%EOF`, `%FOUND`, `%STATUS`).
3. Add evaluator conformance tests.
Exit criteria: expression differential tests match expected results.

## Track 4: Control Flow
1. Implement `IF/ELSEIF/SELECT` and all `DO*` loop forms.
2. Implement subroutine flow (`BEGSR/EXSR/ENDSR`) and flow controls (`LEAVE`, `ITER`, `RETURN`).
3. Normalize CFG for proof obligations.
Exit criteria: control-flow fixtures verify with matching traces.

## Track 5: File I/O
1. Formalize per-file cursor/key/status state.
2. Implement random and sequential operations with status effects.
3. Include lock/update/delete semantics in observable trace.
Exit criteria: I/O trace equivalence holds across mixed access fixtures.

## Track 6: Indicators and Status
1. Full `*IN` semantics (`*INxx`, named indicators, LR).
2. Connect indicator and `%STATUS/%FOUND/%EOF` updates to opcode outcomes.
3. Add indicator-state relations to certificate obligations.
Exit criteria: indicator timeline tests match reference timelines.

## Track 7: Procedures and Calls
1. Parse prototypes and procedure interfaces.
2. Implement arg passing modes and return handling.
3. Support cross-procedure equivalence obligations.
Exit criteria: multi-procedure fixtures verify deterministically.

## Track 8: Errors and Exceptions
1. Implement monitor/on-error semantics and `(E)` extenders.
2. Add exceptional trace events to observable behavior.
3. Require proof obligations for normal and exceptional paths.
Exit criteria: injected error fixtures produce expected acceptance/rejection.

## Track 9: Runtime Environment
1. Define environment contract in certificate (CCSID/collation/date format/job attrs).
2. Parameterize evaluator by environment.
3. Reject certificates with unspecified required environment assumptions.
Exit criteria: env-sensitive fixture pairs accepted/rejected as expected.

## Track 10: Proof System and Checker
1. Replace textual obligations with structured schema.
2. Add proof obligation types: step simulation, loop invariant, ranking function, I/O contract.
3. Keep checker deterministic and replayable.
Exit criteria: no unchecked textual claims; proof failures include counterexamples.
