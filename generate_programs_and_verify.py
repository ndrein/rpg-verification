#!/usr/bin/env python3
import hashlib
import json
import os
import random
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "generated"
VERIFIER = ROOT / "verifier.py"


@dataclass
class Spec:
    name: str
    qty_threshold: int
    price_bonus_cutoff: int
    bonus_amount: int


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def legacy_program(s: Spec) -> str:
    return f"""C Z-ADD 0 TOTAL
C Z-ADD 0 COUNT
C READ ORDERS 90
C *IN90 DOWEQ *OFF
C STATUS IFNE 'X'
C QTY IFGT 0
C MULT QTY PRICE EXT
C QTY IFGE {s.qty_threshold}
C DIV EXT 20 DISC
C ELSE
C Z-ADD 0 DISC
C ENDIF
C PRICE IFLT {s.price_bonus_cutoff}
C ADD {s.bonus_amount} EXT
C ENDIF
C SUB EXT DISC NET
C ADD NET TOTAL
C ADD 1 COUNT
C WRITE OUT CUST NET
C ENDIF
C ENDIF
C READ ORDERS 90
C ENDDO
C WRITE AUDIT COUNT TOTAL
"""


def modern_program_equiv(s: Spec) -> str:
    return f"""ctl-opt dftactgrp(*no);
dcl-s total int(10) inz(0);
dcl-s count int(10) inz(0);
dcl-s ext int(10) inz(0);
dcl-s disc int(10) inz(0);
dcl-s net int(10) inz(0);

read ORDERS eof90;
dow eof90 = *off;
  if status <> 'X';
    if qty > 0;
      ext = qty * price;
      if qty >= {s.qty_threshold};
        disc = ext / 20;
      else;
        disc = 0;
      endif;
      if price < {s.price_bonus_cutoff};
        ext = ext + {s.bonus_amount};
      endif;
      net = ext - disc;
      total = total + net;
      count = count + 1;
      write OUT cust net;
    endif;
  endif;
  read ORDERS eof90;
enddo;
write AUDIT count total;
"""


def modern_program_mutant(s: Spec) -> str:
    # Slightly different behavior: strict > instead of >= at threshold.
    return modern_program_equiv(s).replace(f"if qty >= {s.qty_threshold};", f"if qty > {s.qty_threshold};")


def cert_v2(legacy_text: str, modern_text: str, s: Spec) -> Dict:
    q = s.qty_threshold
    qty_domain = sorted(set([-1, 0, 1, q - 1, q, q + 1]))
    price_domain = sorted(set([s.price_bonus_cutoff - 1, s.price_bonus_cutoff, s.price_bonus_cutoff + 1]))
    return {
        "certificate_version": "2.0",
        "semantics": {
            "language": "rpg-subset",
            "legacy_dialect": "ancient-fixed-opcode-subset",
            "modern_dialect": "free-form-rpgle-subset",
        },
        "program_hashes": {
            "legacy_sha256": sha256_text(legacy_text),
            "modern_sha256": sha256_text(modern_text),
        },
        "io_model": {
            "input_file": "ORDERS",
            "record_fields": ["CUST", "QTY", "PRICE", "STATUS"],
            "field_domains": {
                "CUST": [1, 2],
                "QTY": qty_domain,
                "PRICE": price_domain,
                "STATUS": ["N", "X"],
            },
            # Keep generation-time verification fast while still catching threshold mutants.
            "max_input_length": 2,
            "output_files": ["OUT", "AUDIT"],
        },
        "proof": {
            "method": "exhaustive-io-simulation-with-structured-obligations",
            "obligations": {
                "trace_equivalence": True,
                "state_relation": {
                    "pairs": [
                        {"legacy": "TOTAL", "modern": "total"},
                        {"legacy": "COUNT", "modern": "count"},
                        {"legacy": "EXT", "modern": "ext"},
                        {"legacy": "DISC", "modern": "disc"},
                        {"legacy": "NET", "modern": "net"},
                        {"legacy": "CUST", "modern": "cust"},
                        {"legacy": "QTY", "modern": "qty"},
                        {"legacy": "PRICE", "modern": "price"},
                        {"legacy": "STATUS", "modern": "status"},
                        {"legacy": "*IN90", "modern": "eof90"},
                    ]
                },
                "termination_guard": {"max_loop_iterations": 1000},
                "coverage_policy": {
                    "enabled": True,
                    "min_input_length": 2,
                    "numeric_fields": ["QTY", "PRICE", "CUST"],
                    "require_condition_boundary_values": True,
                },
            },
        },
    }


def run_verifier(legacy: Path, modern: Path, cert: Path, counterexample_out: Path) -> Dict:
    proc = subprocess.run(
        [
            sys.executable,
            str(VERIFIER),
            "--legacy",
            str(legacy),
            "--modern",
            str(modern),
            "--cert",
            str(cert),
            "--counterexample-out",
            str(counterexample_out),
        ],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
    )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"ok": False, "error": f"non-json output: {proc.stdout}\n{proc.stderr}"}
    payload["exit_code"] = proc.returncode
    return payload


def main() -> int:
    random.seed(1337)
    OUT.mkdir(exist_ok=True)

    specs: List[Spec] = [
        Spec("case_a", qty_threshold=5, price_bonus_cutoff=3, bonus_amount=2),
        Spec("case_b", qty_threshold=7, price_bonus_cutoff=4, bonus_amount=3),
        Spec("case_c", qty_threshold=9, price_bonus_cutoff=5, bonus_amount=1),
    ]

    summary = {"equivalent_pass": 0, "mutant_fail": 0, "cases": []}

    for s in specs:
        case_dir = OUT / s.name
        case_dir.mkdir(parents=True, exist_ok=True)

        legacy = legacy_program(s)
        modern_eq = modern_program_equiv(s)
        modern_mut = modern_program_mutant(s)

        legacy_path = case_dir / "legacy_ancient.rpg"
        modern_eq_path = case_dir / "modern_equiv.rpgle"
        modern_mut_path = case_dir / "modern_mutant.rpgle"
        cert_eq_path = case_dir / "proof_equiv_v2.json"
        cert_mut_path = case_dir / "proof_mutant_v2.json"

        legacy_path.write_text(legacy, encoding="utf-8")
        modern_eq_path.write_text(modern_eq, encoding="utf-8")
        modern_mut_path.write_text(modern_mut, encoding="utf-8")

        cert_eq = cert_v2(legacy, modern_eq, s)
        cert_mut = cert_v2(legacy, modern_mut, s)

        cert_eq_path.write_text(json.dumps(cert_eq, indent=2), encoding="utf-8")
        cert_mut_path.write_text(json.dumps(cert_mut, indent=2), encoding="utf-8")

        eq_out = run_verifier(legacy_path, modern_eq_path, cert_eq_path, case_dir / "counterexample_equiv.json")
        mut_out = run_verifier(legacy_path, modern_mut_path, cert_mut_path, case_dir / "counterexample_mutant.json")

        eq_ok = bool(eq_out.get("ok") is True and eq_out.get("exit_code") == 0)
        mut_ok = bool(mut_out.get("ok") is False and mut_out.get("exit_code") != 0)

        if eq_ok:
            summary["equivalent_pass"] += 1
        if mut_ok:
            summary["mutant_fail"] += 1

        summary["cases"].append(
            {
                "name": s.name,
                "equivalent_ok": eq_ok,
                "mutant_rejected": mut_ok,
                "equivalent_result": eq_out,
                "mutant_result": mut_out,
            }
        )

    summary["all_passed"] = (
        summary["equivalent_pass"] == len(specs) and summary["mutant_fail"] == len(specs)
    )

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
