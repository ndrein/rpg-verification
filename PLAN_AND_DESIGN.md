# RPG Equivalence Verification Plan and Design

## Goal
Construct a deterministic checker that accepts exactly one legacy RPG program and one modern RPG program under a proof certificate, and returns true/false for behavioral equivalence.

## Plan
1. Define a formal subset for ancient and modern RPG syntax.
2. Define operational semantics for state and file I/O.
3. Define equivalence objective as matching observable I/O trace plus mapped state relation.
4. Define proof certificate format with program hashes, I/O model, and relation obligations.
5. Implement deterministic parser, interpreter, exhaustive checker.
6. Provide one non-trivial ancient program and one modern equivalent.
7. Validate with positive and negative tests.

## Program Behavior (both versions)
- Read `ORDERS` records until EOF.
- Ignore records where `STATUS = 'X'`.
- Ignore records where `QTY <= 0`.
- Compute `EXT = QTY * PRICE`.
- If `QTY >= 10`, apply discount `DISC = EXT / 20` (integer division), else `DISC = 0`.
- Compute `NET = EXT - DISC`.
- Accumulate `TOTAL += NET`, `COUNT += 1`.
- Write `INVOICE CUST NET` for each accepted record.
- After EOF, write `AUDIT COUNT TOTAL`.

## I/O Semantics
- `READ ORDERS eof-indicator`:
  - On EOF: sets eof-indicator true (`*IN90 = *ON` or `eof90 = *ON`), emits `READ` event with `{eof:true}`.
  - On record: loads fields `cust, qty, price, status`, sets eof-indicator false, emits `READ` with payload record.
- `WRITE file args...`: emits `WRITE` with evaluated argument values.

## Proof Certificate
`proof_certificate.json` contains:
- SHA-256 hash of each source program.
- Finite input domain for exhaustive proof.
- State mapping relation between legacy and modern variables.
- Obligations that are mechanically checked.

## Deterministic Acceptance Rule
Checker returns true iff all conditions hold:
1. Program hashes match certificate exactly.
2. Both programs parse under subset grammar.
3. For all admissible input streams in the model:
   - READ events match exactly.
   - WRITE events match exactly.
   - State relation holds at every I/O event boundary and at termination.

## Limitation
The proof is complete for the certificate's finite input model (`max_input_length=3` and listed field domains). Expanding to full production RPG requires richer parsing and unbounded reasoning.
