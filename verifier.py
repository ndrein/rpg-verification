#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from ir import (
    ArtifactRef,
    Certificate,
    Coverage,
    Identity,
    ProofArtifact,
    VerificationCondition,
)


class VerifyError(Exception):
    pass


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonicalize_formula(formula: str) -> str:
    # Stable VC hashing across formatting differences.
    return re.sub(r"\s+", " ", formula.strip())


def _require_keys(obj: Dict[str, object], keys: Iterable[str], ctx: str) -> None:
    missing = [k for k in keys if k not in obj]
    if missing:
        raise VerifyError(f"{ctx}: missing keys {missing}")


def _reject_extra_keys(obj: Dict[str, object], allowed: Iterable[str], ctx: str) -> None:
    extra = sorted(set(obj.keys()) - set(allowed))
    if extra:
        raise VerifyError(f"{ctx}: unexpected keys {extra}")


def _parse_artifact_ref(raw: Dict[str, object], ctx: str) -> ArtifactRef:
    _require_keys(raw, ["path", "sha256"], ctx)
    _reject_extra_keys(raw, ["path", "sha256"], ctx)
    return ArtifactRef(path=str(raw["path"]), sha256=str(raw["sha256"]))


def load_certificate(path: Path) -> Certificate:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise VerifyError(f"certificate is not valid JSON: {e}") from e

    if not isinstance(raw, dict):
        raise VerifyError("certificate root must be an object")

    _require_keys(
        raw,
        ["version", "identity", "assumptions", "mapping", "vcs", "proofs", "coverage"],
        "certificate",
    )
    _reject_extra_keys(
        raw,
        ["version", "identity", "assumptions", "mapping", "vcs", "proofs", "coverage"],
        "certificate",
    )

    identity_raw = raw["identity"]
    if not isinstance(identity_raw, dict):
        raise VerifyError("identity must be an object")
    _require_keys(identity_raw, ["legacy", "modern", "compiler", "checker_profile"], "identity")
    _reject_extra_keys(identity_raw, ["legacy", "modern", "compiler", "checker_profile"], "identity")

    compiler = identity_raw["compiler"]
    if not isinstance(compiler, dict) or not compiler:
        raise VerifyError("identity.compiler must be a non-empty object")

    identity = Identity(
        legacy=_parse_artifact_ref(identity_raw["legacy"], "identity.legacy"),
        modern=_parse_artifact_ref(identity_raw["modern"], "identity.modern"),
        compiler={str(k): str(v) for k, v in compiler.items()},
        checker_profile=str(identity_raw["checker_profile"]),
    )
    if not identity.checker_profile.strip():
        raise VerifyError("identity.checker_profile must be non-empty")

    assumptions = raw["assumptions"]
    mapping = raw["mapping"]
    if not isinstance(assumptions, dict):
        raise VerifyError("assumptions must be an object")
    if not isinstance(mapping, dict):
        raise VerifyError("mapping must be an object")

    vcs_raw = raw["vcs"]
    proofs_raw = raw["proofs"]
    if not isinstance(vcs_raw, list) or not vcs_raw:
        raise VerifyError("vcs must be a non-empty array")
    if not isinstance(proofs_raw, list) or not proofs_raw:
        raise VerifyError("proofs must be a non-empty array")

    vcs: List[VerificationCondition] = []
    for idx, item in enumerate(vcs_raw):
        if not isinstance(item, dict):
            raise VerifyError(f"vcs[{idx}] must be an object")
        _require_keys(item, ["id", "formula", "sha256"], f"vcs[{idx}]")
        _reject_extra_keys(item, ["id", "formula", "sha256"], f"vcs[{idx}]")
        vcs.append(
            VerificationCondition(
                id=str(item["id"]),
                formula=str(item["formula"]),
                sha256=str(item["sha256"]),
            )
        )

    proofs: List[ProofArtifact] = []
    for idx, item in enumerate(proofs_raw):
        if not isinstance(item, dict):
            raise VerifyError(f"proofs[{idx}] must be an object")
        _require_keys(item, ["vc_id", "format", "path", "sha256"], f"proofs[{idx}]")
        _reject_extra_keys(item, ["vc_id", "format", "path", "sha256"], f"proofs[{idx}]")
        proofs.append(
            ProofArtifact(
                vc_id=str(item["vc_id"]),
                format=str(item["format"]),
                path=str(item["path"]),
                sha256=str(item["sha256"]),
            )
        )

    coverage_raw = raw["coverage"]
    if not isinstance(coverage_raw, dict):
        raise VerifyError("coverage must be an object")
    _require_keys(coverage_raw, ["required_units", "proven_units", "excluded_units"], "coverage")
    _reject_extra_keys(coverage_raw, ["required_units", "proven_units", "excluded_units"], "coverage")

    coverage = Coverage(
        required_units=[str(x) for x in coverage_raw["required_units"]],
        proven_units=[str(x) for x in coverage_raw["proven_units"]],
        excluded_units=[str(x) for x in coverage_raw["excluded_units"]],
    )

    return Certificate(
        version=str(raw["version"]),
        identity=identity,
        assumptions={str(k): v for k, v in assumptions.items()},
        mapping={str(k): v for k, v in mapping.items()},
        vcs=vcs,
        proofs=proofs,
        coverage=coverage,
    )


def _resolve(base: Path, rel_path: str) -> Path:
    path = Path(rel_path)
    if path.is_absolute():
        return path
    return (base / path).resolve()


def verify_artifact_hash(base: Path, ref: ArtifactRef, label: str) -> None:
    artifact_path = _resolve(base, ref.path)
    if not artifact_path.exists():
        raise VerifyError(f"{label}: artifact not found: {artifact_path}")
    got = sha256_path(artifact_path)
    if got != ref.sha256:
        raise VerifyError(f"{label}: sha256 mismatch expected={ref.sha256} got={got}")


def verify_vcs(vcs: Sequence[VerificationCondition]) -> None:
    ids = set()
    for vc in vcs:
        if vc.id in ids:
            raise VerifyError(f"duplicate vc id: {vc.id}")
        ids.add(vc.id)
        computed = sha256_text(canonicalize_formula(vc.formula))
        if computed != vc.sha256:
            raise VerifyError(f"vc {vc.id}: formula hash mismatch expected={vc.sha256} got={computed}")


def verify_proof_inventory(base: Path, vcs: Sequence[VerificationCondition], proofs: Sequence[ProofArtifact]) -> None:
    vc_ids = {vc.id for vc in vcs}
    seen: set[str] = set()
    for proof in proofs:
        if proof.vc_id not in vc_ids:
            raise VerifyError(f"proof references unknown vc_id: {proof.vc_id}")
        if proof.vc_id in seen:
            raise VerifyError(f"duplicate proof for vc_id: {proof.vc_id}")
        seen.add(proof.vc_id)

        proof_path = _resolve(base, proof.path)
        if not proof_path.exists():
            raise VerifyError(f"proof missing for {proof.vc_id}: {proof_path}")
        got = sha256_path(proof_path)
        if got != proof.sha256:
            raise VerifyError(
                f"proof {proof.vc_id}: sha256 mismatch expected={proof.sha256} got={got}"
            )

    if vc_ids != seen:
        missing = sorted(vc_ids - seen)
        raise VerifyError(f"proof inventory incomplete: missing proofs for {missing}")


def verify_coverage(coverage: Coverage, allow_exclusions: bool) -> None:
    required = set(coverage.required_units)
    proven = set(coverage.proven_units)
    missing = sorted(required - proven)
    if missing:
        raise VerifyError(f"coverage failure: missing proven units {missing}")
    if coverage.excluded_units and not allow_exclusions:
        raise VerifyError(f"coverage failure: excluded_units not allowed: {coverage.excluded_units}")


def run_external_checker(
    base: Path,
    cert: Certificate,
    checker_cmd_template: str,
    timeout_s: int,
) -> List[Dict[str, object]]:
    results: List[Dict[str, object]] = []
    vc_by_id = {vc.id: vc for vc in cert.vcs}
    for proof in cert.proofs:
        vc = vc_by_id[proof.vc_id]
        proof_path = _resolve(base, proof.path)
        command = checker_cmd_template.format(
            proof=shlex.quote(str(proof_path)),
            vc=shlex.quote(vc.formula),
            vc_id=shlex.quote(vc.id),
            format=shlex.quote(proof.format),
        )
        try:
            proc = subprocess.run(
                command,
                shell=True,
                text=True,
                capture_output=True,
                timeout=timeout_s,
                cwd=str(base),
            )
        except subprocess.TimeoutExpired as e:
            raise VerifyError(
                f"independent proof checker timeout on vc_id={proof.vc_id} after {timeout_s}s"
            ) from e
        passed = proc.returncode == 0
        results.append(
            {
                "vc_id": proof.vc_id,
                "format": proof.format,
                "passed": passed,
                "returncode": proc.returncode,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
            }
        )
        if not passed:
            break
    return results


def verify(
    cert_path: Path,
    allow_exclusions: bool,
    checker_cmd_template: Optional[str],
    timeout_s: int,
) -> Dict[str, object]:
    cert = load_certificate(cert_path)
    base = cert_path.parent.resolve()

    verify_artifact_hash(base, cert.identity.legacy, "identity.legacy")
    verify_artifact_hash(base, cert.identity.modern, "identity.modern")
    verify_vcs(cert.vcs)
    verify_proof_inventory(base, cert.vcs, cert.proofs)
    verify_coverage(cert.coverage, allow_exclusions=allow_exclusions)

    proof_check_results: List[Dict[str, object]] = []
    if checker_cmd_template:
        proof_check_results = run_external_checker(
            base=base,
            cert=cert,
            checker_cmd_template=checker_cmd_template,
            timeout_s=timeout_s,
        )
        failed = [r for r in proof_check_results if not r["passed"]]
        if failed:
            raise VerifyError(
                f"independent proof checker failed on vc_id={failed[0]['vc_id']} returncode={failed[0]['returncode']}"
            )

    return {
        "ok": True,
        "certificate": str(cert_path),
        "version": cert.version,
        "counts": {
            "vcs": len(cert.vcs),
            "proofs": len(cert.proofs),
            "required_units": len(cert.coverage.required_units),
            "proven_units": len(cert.coverage.proven_units),
        },
        "independent_checker": {
            "enabled": bool(checker_cmd_template),
            "results": proof_check_results,
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Certificate checker for RPG semantic equivalence proof bundles"
    )
    parser.add_argument("--cert", required=True, help="path to certificate json")
    parser.add_argument(
        "--allow-exclusions",
        action="store_true",
        help="allow coverage.excluded_units to be non-empty",
    )
    parser.add_argument(
        "--checker-cmd",
        help=(
            "optional independent checker template. Placeholders: {proof} {vc} {vc_id} {format}. "
            "Example: 'carcara check {proof}'"
        ),
    )
    parser.add_argument(
        "--checker-timeout-s",
        type=int,
        default=15,
        help="timeout in seconds for each external proof checker invocation",
    )

    args = parser.parse_args(argv)
    if args.checker_timeout_s <= 0:
        print(
            json.dumps(
                {
                    "ok": False,
                    "certificate": args.cert,
                    "error": "--checker-timeout-s must be > 0",
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 1

    try:
        result = verify(
            cert_path=Path(args.cert),
            allow_exclusions=bool(args.allow_exclusions),
            checker_cmd_template=args.checker_cmd,
            timeout_s=args.checker_timeout_s,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except VerifyError as e:
        print(
            json.dumps(
                {
                    "ok": False,
                    "certificate": args.cert,
                    "error": str(e),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
    for field_name in ["required_units", "proven_units", "excluded_units"]:
        if not isinstance(coverage_raw[field_name], list):
            raise VerifyError(f"coverage.{field_name} must be an array")
