#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional


ROOT = Path(__file__).resolve().parent.parent
VERIFIER = ROOT / "verifier.py"
EXPR_CONFORMANCE = ROOT / "tests" / "run_expression_conformance.py"


class Case:
    def __init__(
        self,
        name: str,
        args: List[str],
        expect_ok: bool,
        expected_error_substring: Optional[str] = None,
    ) -> None:
        self.name = name
        self.args = args
        self.expect_ok = expect_ok
        self.expected_error_substring = expected_error_substring


def run_verifier(args: List[str]) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(VERIFIER), *args],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
    )
    payload = {}
    if proc.stdout.strip():
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            payload = {"ok": False, "error": f"non-json stdout: {proc.stdout.strip()}"}
    if not payload:
        payload = {"ok": False, "error": f"empty stdout, stderr={proc.stderr.strip()}"}
    return proc.returncode, payload


def execute_cases(cases: List[Case]) -> int:
    failures = 0
    for case in cases:
        code, payload = run_verifier(case.args)
        ok = bool(payload.get("ok") is True and code == 0)
        if case.expect_ok != ok:
            failures += 1
            print(f"FAIL: {case.name}")
            print(json.dumps(payload, indent=2, sort_keys=True))
            continue
        if case.expected_error_substring is not None:
            err = str(payload.get("error", ""))
            if case.expected_error_substring not in err:
                failures += 1
                print(f"FAIL: {case.name}")
                print(f"expected error to contain: {case.expected_error_substring!r}")
                print(json.dumps(payload, indent=2, sort_keys=True))
                continue
        print(f"PASS: {case.name}")
    return failures


def run_expr_suite() -> int:
    proc = subprocess.run(
        [sys.executable, str(EXPR_CONFORMANCE)],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
    )
    if proc.stdout:
        print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    return 0 if proc.returncode == 0 else 1


def run_basic_cases() -> int:
    cases = [
        Case(
            "base_equiv",
            ["--legacy", "legacy_ancient.rpg", "--modern", "modern_free.rpgle", "--cert", "proof_certificate.json"],
            expect_ok=True,
        ),
    ]

    with tempfile.TemporaryDirectory(prefix="rpg_verify_regression_") as td:
        tmp = Path(td)
        tampered_modern = tmp / "modern_tampered.rpgle"
        tampered_modern.write_text((ROOT / "modern_free.rpgle").read_text(encoding="utf-8") + "\n// tamper\n", encoding="utf-8")
        cases.append(
            Case(
                "tampered_program_should_fail",
                [
                    "--legacy",
                    "legacy_ancient.rpg",
                    "--modern",
                    str(tampered_modern),
                    "--cert",
                    "proof_certificate.json",
                ],
                expect_ok=False,
                expected_error_substring="modern hash mismatch",
            )
        )

        tampered_cert = tmp / "proof_bad.json"
        bad_cert_text = (ROOT / "proof_certificate.json").read_text(encoding="utf-8").replace(
            '"legacy": "TOTAL"', '"legacy": "TOTAL_BROKEN"', 1
        )
        tampered_cert.write_text(bad_cert_text, encoding="utf-8")
        cases.append(
            Case(
                "tampered_certificate_should_fail",
                [
                    "--legacy",
                    "legacy_ancient.rpg",
                    "--modern",
                    "modern_free.rpgle",
                    "--cert",
                    str(tampered_cert),
                ],
                expect_ok=False,
                expected_error_substring="state relation mismatch",
            )
        )

        return execute_cases(cases)


def build_extended_cases() -> List[Case]:
    return [
        Case(
            "base_equiv",
            ["--legacy", "legacy_ancient.rpg", "--modern", "modern_free.rpgle", "--cert", "proof_certificate.json"],
            expect_ok=True,
        ),
        Case(
            "base_equiv_v2",
            ["--legacy", "legacy_ancient.rpg", "--modern", "modern_free.rpgle", "--cert", "proof_certificate_v2.json"],
            expect_ok=True,
        ),
        Case(
            "complex_equiv",
            [
                "--legacy",
                "cases/complex_equiv/legacy_ancient.rpg",
                "--modern",
                "cases/complex_equiv/modern_free.rpgle",
                "--cert",
                "cases/complex_equiv/proof_certificate.json",
            ],
            expect_ok=True,
        ),
        Case(
            "domain_gap_narrow_rejected_by_coverage",
            [
                "--legacy",
                "cases/domain_gap/legacy_ancient.rpg",
                "--modern",
                "cases/domain_gap/modern_free.rpgle",
                "--cert",
                "cases/domain_gap/proof_certificate_narrow.json",
            ],
            expect_ok=False,
            expected_error_substring="coverage policy violation",
        ),
        Case(
            "domain_gap_expanded_fails",
            [
                "--legacy",
                "cases/domain_gap/legacy_ancient.rpg",
                "--modern",
                "cases/domain_gap/modern_free.rpgle",
                "--cert",
                "cases/domain_gap/proof_certificate_expanded.json",
            ],
            expect_ok=False,
            expected_error_substring="event payload mismatch",
        ),
        Case(
            "parser_limit_legacy",
            [
                "--legacy",
                "cases/parser_limits/legacy_realistic.rpg",
                "--modern",
                "modern_free.rpgle",
                "--cert",
                "cases/parser_limits/cert_legacy_parse.json",
            ],
            expect_ok=False,
            expected_error_substring="event length mismatch",
        ),
        Case(
            "parser_limit_modern",
            [
                "--legacy",
                "legacy_ancient.rpg",
                "--modern",
                "cases/parser_limits/modern_realistic.rpgle",
                "--cert",
                "cases/parser_limits/cert_modern_parse.json",
            ],
            expect_ok=False,
            expected_error_substring="event length mismatch",
        ),
        Case(
            "expr_precedence_now_passes",
            [
                "--legacy",
                "cases/expr_precedence/legacy_ancient.rpg",
                "--modern",
                "cases/expr_precedence/modern_free.rpgle",
                "--cert",
                "cases/expr_precedence/proof_certificate.json",
            ],
            expect_ok=True,
        ),
        Case(
            "indicator_status_equiv",
            [
                "--legacy",
                "cases/indicator_status/legacy_ancient.rpg",
                "--modern",
                "cases/indicator_status/modern_free.rpgle",
                "--cert",
                "cases/indicator_status/proof_certificate_equiv_v2.json",
            ],
            expect_ok=True,
        ),
        Case(
            "indicator_status_mutant_rejected",
            [
                "--legacy",
                "cases/indicator_status/legacy_ancient.rpg",
                "--modern",
                "cases/indicator_status/modern_mutant.rpgle",
                "--cert",
                "cases/indicator_status/proof_certificate_mutant_v2.json",
            ],
            expect_ok=False,
            expected_error_substring="event payload mismatch",
        ),
        Case(
            "coverage_policy_enum_incomplete",
            [
                "--legacy",
                "legacy_ancient.rpg",
                "--modern",
                "modern_free.rpgle",
                "--cert",
                "cases/coverage_policy/cert_enum_incomplete_v2.json",
            ],
            expect_ok=False,
            expected_error_substring="missing required enum values",
        ),
        Case(
            "coverage_policy_min_distinct_records",
            [
                "--legacy",
                "legacy_ancient.rpg",
                "--modern",
                "modern_free.rpgle",
                "--cert",
                "cases/coverage_policy/cert_min_distinct_records_v2.json",
            ],
            expect_ok=False,
            expected_error_substring="distinct record domain count",
        ),
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic regression runner for verifier suites")
    ap.add_argument("--suite", choices=["basic", "extended", "expr", "all"], default="all")
    args = ap.parse_args()

    failures = 0
    if args.suite in ("basic", "all"):
        print("[suite] basic")
        failures += run_basic_cases()
    if args.suite in ("extended", "all"):
        print("[suite] extended")
        failures += execute_cases(build_extended_cases())
        failures += run_expr_suite()
    if args.suite == "expr":
        print("[suite] expr")
        failures += run_expr_suite()

    if failures:
        print(f"regression failures: {failures}")
        return 1
    print("all regression checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
