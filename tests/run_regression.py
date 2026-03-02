#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
VERIFIER = ROOT / "verifier.py"
FIX = ROOT / "tests" / "fixtures"


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run(args: list[str]) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, str(VERIFIER), *args], cwd=str(ROOT), text=True, capture_output=True)
    payload = {}
    if proc.stdout.strip():
        payload = json.loads(proc.stdout)
    return proc.returncode, payload


def build_valid_cert(work: Path) -> Path:
    legacy = work / "legacy.rpg"
    modern = work / "modern.rpgle"
    p1 = work / "proofs" / "vc1.alethe"
    p2 = work / "proofs" / "vc2.alethe"
    vcs = [
        {
            "id": "vc-1",
            "formula": "(=> (= legacy.total modern.total) (= legacy.count modern.count))",
        },
        {
            "id": "vc-2",
            "formula": "(=> done (= legacy.output modern.output))",
        },
    ]
    cert = {
        "version": "rpg-cert-v3",
        "identity": {
            "legacy": {"path": str(legacy), "sha256": sha256_path(legacy)},
            "modern": {"path": str(modern), "sha256": sha256_path(modern)},
            "compiler": {
                "rpg_version": "7.5",
                "ptf_group": "SF99950-level-10",
                "sql_precompile": "*NONE",
            },
            "checker_profile": "rpg_subset_profile_v1",
        },
        "assumptions": {
            "ccsid": "37",
            "decimal_format": ".",
            "indicator_policy": "explicit_only",
            "sql_mode": "disabled",
        },
        "mapping": {
            "variables": [
                {"legacy": "TOTAL", "modern": "total"},
                {"legacy": "COUNT", "modern": "count"},
            ],
            "procedures": [{"legacy": "MAIN", "modern": "main"}],
        },
        "vcs": [
            {"id": vcs[0]["id"], "formula": vcs[0]["formula"], "sha256": sha256_text(vcs[0]["formula"])},
            {"id": vcs[1]["id"], "formula": vcs[1]["formula"], "sha256": sha256_text(vcs[1]["formula"])},
        ],
        "proofs": [
            {
                "vc_id": "vc-1",
                "format": "alethe",
                "path": str(p1),
                "sha256": sha256_path(p1),
            },
            {
                "vc_id": "vc-2",
                "format": "alethe",
                "path": str(p2),
                "sha256": sha256_path(p2),
            },
        ],
        "coverage": {
            "required_units": ["MAIN", "calc_net"],
            "proven_units": ["MAIN", "calc_net"],
            "excluded_units": [],
        },
    }
    cert_path = work / "certificate_valid.json"
    cert_path.write_text(json.dumps(cert, indent=2, sort_keys=True), encoding="utf-8")
    return cert_path


def assert_case(
    name: str,
    cert_path: Path,
    expect_ok: bool,
    expected_error_substring: str | None = None,
    extra_args: list[str] | None = None,
) -> int:
    args = ["--cert", str(cert_path)]
    if extra_args:
        args.extend(extra_args)
    code, payload = run(args)
    ok = code == 0 and payload.get("ok") is True
    if ok != expect_ok:
        print(f"FAIL: {name}")
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 1
    if expected_error_substring is not None:
        if expected_error_substring not in str(payload.get("error", "")):
            print(f"FAIL: {name}")
            print(f"expected error containing: {expected_error_substring!r}")
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 1
    print(f"PASS: {name}")
    return 0


def main() -> int:
    failures = 0
    with tempfile.TemporaryDirectory(prefix="rpg_cert_checker_") as td:
        work = Path(td)
        (work / "proofs").mkdir(parents=True, exist_ok=True)

        for src, dst in [
            (FIX / "legacy.rpg", work / "legacy.rpg"),
            (FIX / "modern.rpgle", work / "modern.rpgle"),
            (FIX / "proofs" / "vc1.alethe", work / "proofs" / "vc1.alethe"),
            (FIX / "proofs" / "vc2.alethe", work / "proofs" / "vc2.alethe"),
        ]:
            dst.write_bytes(src.read_bytes())

        valid = build_valid_cert(work)
        failures += assert_case("valid_certificate", valid, expect_ok=True)

        malformed = work / "certificate_malformed.json"
        malformed.write_text("{not-json", encoding="utf-8")
        failures += assert_case(
            "malformed_certificate",
            malformed,
            expect_ok=False,
            expected_error_substring="certificate is not valid JSON",
        )

        tampered_artifact = json.loads(valid.read_text(encoding="utf-8"))
        tampered_artifact["identity"]["legacy"]["sha256"] = "0" * 64
        art_path = work / "certificate_bad_artifact_hash.json"
        art_path.write_text(json.dumps(tampered_artifact, indent=2, sort_keys=True), encoding="utf-8")
        failures += assert_case(
            "artifact_hash_mismatch",
            art_path,
            expect_ok=False,
            expected_error_substring="identity.legacy: sha256 mismatch",
        )

        tampered_vc = json.loads(valid.read_text(encoding="utf-8"))
        tampered_vc["vcs"][0]["sha256"] = "f" * 64
        vc_path = work / "certificate_bad_vc_hash.json"
        vc_path.write_text(json.dumps(tampered_vc, indent=2, sort_keys=True), encoding="utf-8")
        failures += assert_case(
            "vc_hash_mismatch",
            vc_path,
            expect_ok=False,
            expected_error_substring="formula hash mismatch",
        )

        tampered_proof = json.loads(valid.read_text(encoding="utf-8"))
        tampered_proof["proofs"][1]["sha256"] = "1" * 64
        proof_path = work / "certificate_bad_proof_hash.json"
        proof_path.write_text(json.dumps(tampered_proof, indent=2, sort_keys=True), encoding="utf-8")
        failures += assert_case(
            "proof_hash_mismatch",
            proof_path,
            expect_ok=False,
            expected_error_substring="proof vc-2: sha256 mismatch",
        )

        missing_proof = json.loads(valid.read_text(encoding="utf-8"))
        missing_proof["proofs"] = [missing_proof["proofs"][0]]
        missing_proof_path = work / "certificate_missing_proof.json"
        missing_proof_path.write_text(json.dumps(missing_proof, indent=2, sort_keys=True), encoding="utf-8")
        failures += assert_case(
            "incomplete_vc_proof_mapping",
            missing_proof_path,
            expect_ok=False,
            expected_error_substring="proof inventory incomplete",
        )

        tampered_coverage = json.loads(valid.read_text(encoding="utf-8"))
        tampered_coverage["coverage"]["proven_units"] = ["MAIN"]
        cov_path = work / "certificate_bad_coverage.json"
        cov_path.write_text(json.dumps(tampered_coverage, indent=2, sort_keys=True), encoding="utf-8")
        failures += assert_case(
            "coverage_gap",
            cov_path,
            expect_ok=False,
            expected_error_substring="coverage failure",
        )

        has_exclusions = json.loads(valid.read_text(encoding="utf-8"))
        has_exclusions["coverage"]["excluded_units"] = ["legacy_dead_branch"]
        exclusions_path = work / "certificate_with_exclusions.json"
        exclusions_path.write_text(json.dumps(has_exclusions, indent=2, sort_keys=True), encoding="utf-8")
        failures += assert_case(
            "coverage_exclusions_rejected",
            exclusions_path,
            expect_ok=False,
            expected_error_substring="excluded_units not allowed",
        )
        failures += assert_case(
            "coverage_exclusions_allowed",
            exclusions_path,
            expect_ok=True,
            extra_args=["--allow-exclusions"],
        )

        failures += assert_case(
            "external_checker_failure",
            valid,
            expect_ok=False,
            expected_error_substring="independent proof checker failed",
            extra_args=["--checker-cmd", "false"],
        )

        failures += assert_case(
            "external_checker_timeout",
            valid,
            expect_ok=False,
            expected_error_substring="independent proof checker timeout",
            extra_args=[
                "--checker-cmd",
                f"{sys.executable} -c \"import time; time.sleep(2)\"",
                "--checker-timeout-s",
                "1",
            ],
        )

        failures += assert_case(
            "checker_timeout_arg_validation",
            valid,
            expect_ok=False,
            expected_error_substring="--checker-timeout-s must be > 0",
            extra_args=["--checker-timeout-s", "0"],
        )

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
