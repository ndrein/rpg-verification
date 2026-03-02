#!/usr/bin/env python3
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "expression_cases.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from verifier import VerifyError, eval_cond, eval_expr, parse_modern_cond


def _check_error(name: str, fn, expected_substring: str) -> int:
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        if expected_substring in str(e):
            print(f"PASS: {name}")
            return 0
        print(f"FAIL: {name}")
        print(f"expected error containing: {expected_substring!r}")
        print(f"actual error: {e}")
        return 1
    print(f"FAIL: {name}")
    print("expected error but call succeeded")
    return 1


def main() -> int:
    payload = json.loads(CASES.read_text(encoding="utf-8"))
    failures = 0

    for case in payload.get("expr", []):
        name = case["name"]
        expr = case["expr"]
        state = case.get("state", {})
        if "expect_error" in case:
            failures += _check_error(name, lambda e=expr, s=state: eval_expr(e, dict(s)), case["expect_error"])
            continue
        try:
            got = eval_expr(expr, dict(state))
            if got == case["expected"]:
                print(f"PASS: {name}")
            else:
                failures += 1
                print(f"FAIL: {name}")
                print(f"expected: {case['expected']!r}, got: {got!r}")
        except VerifyError as e:
            failures += 1
            print(f"FAIL: {name}")
            print(f"unexpected VerifyError: {e}")

    for case in payload.get("cond", []):
        name = case["name"]
        try:
            got = eval_cond(case["left"], case["op"], case["right"], dict(case.get("state", {})))
            if got == case["expected"]:
                print(f"PASS: {name}")
            else:
                failures += 1
                print(f"FAIL: {name}")
                print(f"expected: {case['expected']!r}, got: {got!r}")
        except VerifyError as e:
            failures += 1
            print(f"FAIL: {name}")
            print(f"unexpected VerifyError: {e}")

    for case in payload.get("parse_modern_cond", []):
        name = case["name"]
        if "expect_error" in case:
            failures += _check_error(name, lambda t=case["text"]: parse_modern_cond(t), case["expect_error"])
            continue
        try:
            got = list(parse_modern_cond(case["text"]))
            if got == case["expected"]:
                print(f"PASS: {name}")
            else:
                failures += 1
                print(f"FAIL: {name}")
                print(f"expected: {case['expected']!r}, got: {got!r}")
        except VerifyError as e:
            failures += 1
            print(f"FAIL: {name}")
            print(f"unexpected VerifyError: {e}")

    if failures:
        print(f"expression conformance failures: {failures}")
        return 1
    print("expression conformance checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
