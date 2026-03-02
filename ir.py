from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ArtifactRef:
    path: str
    sha256: str


@dataclass(frozen=True)
class Identity:
    legacy: ArtifactRef
    modern: ArtifactRef
    compiler: Dict[str, str]
    checker_profile: str


@dataclass(frozen=True)
class VerificationCondition:
    id: str
    formula: str
    sha256: str


@dataclass(frozen=True)
class ProofArtifact:
    vc_id: str
    format: str
    path: str
    sha256: str


@dataclass(frozen=True)
class Coverage:
    required_units: List[str]
    proven_units: List[str]
    excluded_units: List[str]


@dataclass(frozen=True)
class Certificate:
    version: str
    identity: Identity
    assumptions: Dict[str, object]
    mapping: Dict[str, object]
    vcs: List[VerificationCondition]
    proofs: List[ProofArtifact]
    coverage: Coverage
