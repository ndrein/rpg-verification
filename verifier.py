#!/usr/bin/env python3
import argparse
import hashlib
import itertools
import json
import os
import re
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from ir import IRCond, IRNode, IRAssign, IRChain, IRIf, IRNop, IRRead, IRReturn, IRWhile, IRWrite, SourceLoc


TOKEN_RE = re.compile(r"'[^']*'|\S+")
EXPR_TOKEN_RE = re.compile(r"\(|\)|\+|-|/|%[A-Za-z]+\([^)]*\)|\*?[A-Za-z_][A-Za-z0-9_]*|\*|-?\d+|'[^']*'")


class ParseError(Exception):
    pass


class VerifyError(Exception):
    pass


class VerifyFailure(VerifyError):
    def __init__(self, message: str, counterexample: Dict[str, Any]):
        super().__init__(message)
        self.counterexample = counterexample


def _require_keys(obj: Dict[str, Any], keys: List[str], ctx: str) -> None:
    for k in keys:
        if k not in obj:
            raise VerifyError(f"certificate invalid: missing {ctx}.{k}")


def _reject_extra_keys(obj: Dict[str, Any], allowed: List[str], ctx: str) -> None:
    extra = sorted(set(obj.keys()) - set(allowed))
    if extra:
        raise VerifyError(f"certificate invalid: unexpected keys in {ctx}: {extra}")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def to_value(tok: str, state: Dict[str, Any]) -> Any:
    key = tok.strip()
    if key.startswith("'") and key.endswith("'"):
        return key[1:-1]
    m = re.fullmatch(r"%eof\((\w+)\)", key, flags=re.IGNORECASE)
    if m:
        return state.get(f"%eof_{m.group(1).lower()}", 0)
    m = re.fullmatch(r"%found\((\w+)\)", key, flags=re.IGNORECASE)
    if m:
        return state.get(f"%found_{m.group(1).lower()}", 0)
    m = re.fullmatch(r"%status\((\w+)\)", key, flags=re.IGNORECASE)
    if m:
        return state.get(f"%status_{m.group(1).lower()}", 0)
    m = re.fullmatch(r"%dec\(([^:()]+)(?::[^()]*){0,2}\)", key, flags=re.IGNORECASE)
    if m:
        return to_value(m.group(1).strip(), state)
    low = key.lower()
    if low == "*off":
        return 0
    if low == "*on":
        return 1
    if re.fullmatch(r"-?\d+", key):
        return int(key)
    return state.get(low, 0)


def eval_expr(expr: str, state: Dict[str, Any]) -> Any:
    tokens = EXPR_TOKEN_RE.findall(expr.strip())
    if not tokens:
        raise VerifyError(f"empty expression: {expr!r}")
    pos = 0

    def parse_factor() -> Any:
        nonlocal pos
        if pos >= len(tokens):
            raise VerifyError(f"malformed expression {expr!r}")
        tok = tokens[pos]
        if tok == "(":
            pos += 1
            val = parse_expr()
            if pos >= len(tokens) or tokens[pos] != ")":
                raise VerifyError(f"missing closing parenthesis in {expr!r}")
            pos += 1
            return val
        if tok == "-":
            pos += 1
            return -int(parse_factor())
        pos += 1
        return to_value(tok, state)

    def parse_term() -> Any:
        nonlocal pos
        val = parse_factor()
        while pos < len(tokens) and tokens[pos] in ("*", "/"):
            op = tokens[pos]
            pos += 1
            rhs = parse_factor()
            if op == "*":
                val = int(val) * int(rhs)
            else:
                if int(rhs) == 0:
                    raise VerifyError("division by zero")
                val = int(val) // int(rhs)
        return val

    def parse_expr() -> Any:
        nonlocal pos
        val = parse_term()
        while pos < len(tokens) and tokens[pos] in ("+", "-"):
            op = tokens[pos]
            pos += 1
            rhs = parse_term()
            if op == "+":
                val = int(val) + int(rhs)
            else:
                val = int(val) - int(rhs)
        return val

    result = parse_expr()
    if pos != len(tokens):
        raise VerifyError(f"malformed expression {expr!r}")
    return result


def eval_cond(left: str, op: str, right: str, state: Dict[str, Any]) -> bool:
    lval = to_value(left, state)
    rval = to_value(right, state)
    if op in ("=", "=="):
        return lval == rval
    if op in ("<>", "!="):
        return lval != rval
    if op == ">":
        return int(lval) > int(rval)
    if op == ">=":
        return int(lval) >= int(rval)
    if op == "<":
        return int(lval) < int(rval)
    if op == "<=":
        return int(lval) <= int(rval)
    raise VerifyError(f"unsupported comparison {op!r}")


@dataclass
class Program:
    dialect: str
    ir: List[IRNode]


def _to_ir_cond(cond: Tuple[str, str, str]) -> IRCond:
    return IRCond(left=cond[0], op=cond[1], right=cond[2])


def _to_source_loc(loc_any: Any) -> SourceLoc:
    if isinstance(loc_any, dict):
        return SourceLoc(
            file=str(loc_any.get("file", "")),
            line=int(loc_any.get("line", 0)),
            col=int(loc_any.get("col", 0)),
        )
    return SourceLoc()


def _lower_stmt(stmt: Dict[str, Any]) -> IRNode:
    st = stmt["type"]
    loc = _to_source_loc(stmt.get("_loc", {}))
    if st == "assign":
        return IRAssign(target=stmt["target"], expr=stmt["expr"], loc=loc)
    if st == "read":
        return IRRead(file=stmt["file"], eof=stmt["eof"], loc=loc)
    if st == "chain":
        return IRChain(key=stmt["key"], file=stmt["file"], not_found_indicator=stmt["not_found_indicator"], loc=loc)
    if st == "write":
        return IRWrite(file=stmt["file"], args=list(stmt["args"]), loc=loc)
    if st == "nop":
        return IRNop(loc=loc)
    if st == "return":
        return IRReturn(loc=loc)
    if st == "if":
        return IRIf(
            cond=_to_ir_cond(stmt["cond"]),
            then_body=[_lower_stmt(s) for s in stmt["then"]],
            else_body=[_lower_stmt(s) for s in stmt["else"]],
            loc=loc,
        )
    if st == "while":
        return IRWhile(cond=_to_ir_cond(stmt["cond"]), body=[_lower_stmt(s) for s in stmt["body"]], loc=loc)
    raise ParseError(f"internal lowering error: unsupported statement type {st}")


def _lower_block(stmts: List[Dict[str, Any]]) -> List[IRNode]:
    return [_lower_stmt(s) for s in stmts]


def parse_legacy(text: str, source_name: str = "legacy") -> Program:
    lines = [(idx + 1, ln.rstrip()) for idx, ln in enumerate(text.splitlines()) if ln.strip()]
    root: List[Dict[str, Any]] = []
    body_stack: List[List[Dict[str, Any]]] = [root]
    ctrl_stack: List[Tuple[str, Dict[str, Any]]] = []

    for lineno, raw in lines:
        ln = raw.strip()
        if ln.startswith(("F", "H", "D", "I", "O", "*")):
            continue
        if not ln.startswith("C"):
            raise ParseError(f"legacy line must start with C: {raw}")
        ln = ln[1:].strip()
        if not ln:
            continue
        toks = TOKEN_RE.findall(ln)
        if not toks:
            continue

        colno = len(raw) - len(raw.lstrip()) + 1

        def append_stmt(stmt: Dict[str, Any]) -> None:
            stmt.setdefault("_loc", {"file": source_name, "line": lineno, "col": colno})
            body_stack[-1].append(stmt)

        if toks[0] in {"ENDIF", "ELSE", "ENDDO"}:
            kw = toks[0]
            if kw == "ELSE":
                if not ctrl_stack or ctrl_stack[-1][0] != "if":
                    raise ParseError("ELSE without matching IF")
                _, node = ctrl_stack[-1]
                body_stack.pop()
                node["else"] = []
                body_stack.append(node["else"])
            elif kw == "ENDIF":
                if not ctrl_stack or ctrl_stack[-1][0] != "if":
                    raise ParseError("ENDIF without matching IF")
                ctrl_stack.pop()
                body_stack.pop()
            elif kw == "ENDDO":
                if not ctrl_stack or ctrl_stack[-1][0] != "while":
                    raise ParseError("ENDDO without matching DOW")
                ctrl_stack.pop()
                body_stack.pop()
            continue

        op0 = toks[0]

        # Block forms: <left> IFxx <right>, <left> DOWxx <right>
        if len(toks) >= 3 and toks[1].startswith("IF"):
            cmp_map = {
                "IFEQ": "=",
                "IFNE": "!=",
                "IFGT": ">",
                "IFGE": ">=",
                "IFLT": "<",
                "IFLE": "<=",
            }
            if toks[1] not in cmp_map:
                raise ParseError(f"unsupported IF opcode {toks[1]}")
            node = {
                "type": "if",
                "cond": (toks[0], cmp_map[toks[1]], toks[2]),
                "then": [],
                "else": [],
            }
            append_stmt(node)
            ctrl_stack.append(("if", node))
            body_stack.append(node["then"])
            continue

        if len(toks) >= 3 and toks[1].startswith("DOW"):
            cmp_map = {
                "DOWEQ": "=",
                "DOWNE": "!=",
                "DOWGT": ">",
                "DOWGE": ">=",
                "DOWLT": "<",
                "DOWLE": "<=",
            }
            if toks[1] not in cmp_map:
                raise ParseError(f"unsupported DOW opcode {toks[1]}")
            node = {
                "type": "while",
                "cond": (toks[0], cmp_map[toks[1]], toks[2]),
                "body": [],
            }
            append_stmt(node)
            ctrl_stack.append(("while", node))
            body_stack.append(node["body"])
            continue

        # Direct opcode forms common in fixed-format with operation at token 1
        if op0 in {"PLIST", "PARM", "KLIST", "KFLD"}:
            append_stmt({"type": "nop"})
            continue
        if op0 == "EVAL":
            if len(toks) >= 4 and toks[2] == "=":
                append_stmt({"type": "assign", "target": toks[1], "expr": " ".join(toks[3:])})
                continue
            raise ParseError(f"unsupported EVAL statement: {raw}")
        if op0 == "SETON" and len(toks) >= 2:
            append_stmt({"type": "assign", "target": f"*in{toks[-1]}", "expr": "*on"})
            continue
        if len(toks) >= 2 and toks[1] in {"PLIST", "PARM", "KLIST", "KFLD"}:
            append_stmt({"type": "nop"})
            continue
        if len(toks) >= 2 and toks[1] == "CHAIN":
            indicator = toks[3] if len(toks) > 3 else None
            append_stmt({"type": "chain", "key": toks[0], "file": toks[2], "not_found_indicator": indicator})
            continue
        if len(toks) >= 2 and toks[1] == "EVAL":
            tail = toks[2:]
            if len(tail) >= 3 and tail[1] == "=":
                append_stmt({"type": "assign", "target": tail[0], "expr": " ".join(tail[2:])})
                continue
            raise ParseError(f"unsupported EVAL statement: {raw}")
        if len(toks) >= 2 and toks[1] == "SETON":
            target = toks[-1]
            append_stmt({"type": "assign", "target": f"*in{target}", "expr": "*on"})
            continue

        if op0 == "Z-ADD" and len(toks) == 3:
            append_stmt({"type": "assign", "target": toks[2], "expr": toks[1]})
        elif op0 == "READ" and len(toks) == 3:
            append_stmt({"type": "read", "file": toks[1], "eof": toks[2]})
        elif op0 == "MULT" and len(toks) == 4:
            append_stmt({"type": "assign", "target": toks[3], "expr": f"{toks[1]} * {toks[2]}"})
        elif op0 == "DIV" and len(toks) == 4:
            append_stmt({"type": "assign", "target": toks[3], "expr": f"{toks[1]} / {toks[2]}"})
        elif op0 == "SUB" and len(toks) == 4:
            append_stmt({"type": "assign", "target": toks[3], "expr": f"{toks[1]} - {toks[2]}"})
        elif op0 == "ADD" and len(toks) == 3:
            append_stmt({"type": "assign", "target": toks[2], "expr": f"{toks[2]} + {toks[1]}"})
        elif op0 == "WRITE" and len(toks) >= 2:
            append_stmt({"type": "write", "file": toks[1], "args": toks[2:]})
        else:
            raise ParseError(f"unsupported legacy statement: {raw}")

    if ctrl_stack:
        raise ParseError("unclosed block in legacy program")
    return Program("legacy", _lower_block(root))


def parse_modern(text: str, source_name: str = "modern") -> Program:
    lines = [(idx + 1, ln.strip()) for idx, ln in enumerate(text.splitlines()) if ln.strip()]
    root: List[Dict[str, Any]] = []
    body_stack: List[List[Dict[str, Any]]] = [root]
    ctrl_stack: List[Tuple[str, Dict[str, Any]]] = []

    for lineno, raw in lines:
        ln = raw
        low_line = ln.lower()
        if low_line.startswith("ctl-opt") or low_line.startswith("dcl-s") or low_line.startswith("dcl-f"):
            continue
        if ln.endswith(";"):
            ln = ln[:-1].strip()
        if not ln:
            continue

        colno = len(raw) - len(raw.lstrip()) + 1

        def append_stmt(stmt: Dict[str, Any]) -> None:
            stmt.setdefault("_loc", {"file": source_name, "line": lineno, "col": colno})
            body_stack[-1].append(stmt)

        low = ln.lower()
        if low == "else":
            if not ctrl_stack or ctrl_stack[-1][0] != "if":
                raise ParseError("else without matching if")
            _, node = ctrl_stack[-1]
            body_stack.pop()
            node["else"] = []
            body_stack.append(node["else"])
            continue
        if low == "endif":
            if not ctrl_stack or ctrl_stack[-1][0] != "if":
                raise ParseError("endif without matching if")
            ctrl_stack.pop()
            body_stack.pop()
            continue
        if low == "enddo":
            if not ctrl_stack or ctrl_stack[-1][0] != "while":
                raise ParseError("enddo without matching dow")
            ctrl_stack.pop()
            body_stack.pop()
            continue

        if ln.lower() == "return":
            append_stmt({"type": "return"})
            continue

        m = re.fullmatch(r"read\s+(\w+)(?:\s+(\w+))?", ln, flags=re.IGNORECASE)
        if m:
            eof_name = m.group(2) if m.group(2) else f"%eof_{m.group(1).lower()}"
            append_stmt({"type": "read", "file": m.group(1), "eof": eof_name})
            continue

        m = re.fullmatch(r"write\s+(\w+)(?:\s+(.*))?", ln, flags=re.IGNORECASE)
        if m:
            args = TOKEN_RE.findall(m.group(2) or "")
            append_stmt({"type": "write", "file": m.group(1), "args": args})
            continue

        m = re.fullmatch(r"dow\s+(.+)", ln, flags=re.IGNORECASE)
        if m:
            cond = parse_modern_cond(m.group(1).strip())
            node = {"type": "while", "cond": cond, "body": []}
            append_stmt(node)
            ctrl_stack.append(("while", node))
            body_stack.append(node["body"])
            continue

        m = re.fullmatch(r"if\s+(.+)", ln, flags=re.IGNORECASE)
        if m:
            cond = parse_modern_cond(m.group(1).strip())
            node = {"type": "if", "cond": cond, "then": [], "else": []}
            append_stmt(node)
            ctrl_stack.append(("if", node))
            body_stack.append(node["then"])
            continue

        m = re.fullmatch(r"([*]?\w+)\s*=\s*(.+)", ln)
        if m:
            append_stmt({"type": "assign", "target": m.group(1), "expr": m.group(2).strip()})
            continue

        raise ParseError(f"unsupported modern statement: {raw}")

    if ctrl_stack:
        raise ParseError("unclosed block in modern program")
    return Program("modern", _lower_block(root))


def parse_modern_cond(text: str) -> Tuple[str, str, str]:
    m = re.fullmatch(r"not\s+%eof\((\w+)\)", text, flags=re.IGNORECASE)
    if m:
        return (f"%eof({m.group(1)})", "=", "*off")
    m = re.fullmatch(r"%eof\((\w+)\)", text, flags=re.IGNORECASE)
    if m:
        return (f"%eof({m.group(1)})", "=", "*on")
    m = re.fullmatch(r"(.+?)\s*(==|=|<>|!=|>=|<=|>|<)\s*(.+)", text)
    if not m:
        raise ParseError(f"unsupported condition: {text}")
    return (m.group(1).strip(), m.group(2), m.group(3).strip())


def validate_certificate(cert: Dict[str, Any]) -> None:
    _require_keys(cert, ["certificate_version", "semantics", "program_hashes", "io_model", "proof"], "root")
    _reject_extra_keys(cert, ["certificate_version", "semantics", "program_hashes", "io_model", "proof"], "root")
    _require_keys(cert["program_hashes"], ["legacy_sha256", "modern_sha256"], "program_hashes")
    _reject_extra_keys(cert["program_hashes"], ["legacy_sha256", "modern_sha256"], "program_hashes")
    _require_keys(cert["io_model"], ["input_file", "record_fields", "field_domains", "max_input_length"], "io_model")
    _reject_extra_keys(
        cert["io_model"],
        ["input_file", "record_fields", "field_domains", "max_input_length", "output_files"],
        "io_model",
    )
    if not isinstance(cert["io_model"]["record_fields"], list) or not cert["io_model"]["record_fields"]:
        raise VerifyError("certificate invalid: io_model.record_fields must be a non-empty list")
    if not isinstance(cert["io_model"]["field_domains"], dict):
        raise VerifyError("certificate invalid: io_model.field_domains must be an object")
    rf = [f.upper() for f in cert["io_model"]["record_fields"]]
    if sorted(cert["io_model"]["field_domains"].keys()) != sorted(rf):
        raise VerifyError("certificate invalid: io_model.field_domains keys must exactly match record_fields")
    for k in rf:
        dom = cert["io_model"]["field_domains"][k]
        if not isinstance(dom, list) or not dom:
            raise VerifyError(f"certificate invalid: io_model.field_domains.{k} must be a non-empty array")

    version = str(cert["certificate_version"])
    if version == "1.0":
        _require_keys(cert["proof"], ["state_relation"], "proof")
        _reject_extra_keys(cert["proof"], ["method", "state_relation", "obligations", "coverage_policy"], "proof")
        if not isinstance(cert["proof"]["state_relation"], list) or not cert["proof"]["state_relation"]:
            raise VerifyError("certificate invalid: proof.state_relation must be a non-empty list")
        for i, pair in enumerate(cert["proof"]["state_relation"]):
            _require_keys(pair, ["legacy", "modern"], f"proof.state_relation[{i}]")
            _reject_extra_keys(pair, ["legacy", "modern"], f"proof.state_relation[{i}]")
        return
    if version == "2.0":
        _require_keys(cert["proof"], ["obligations"], "proof")
        _reject_extra_keys(cert["proof"], ["method", "obligations"], "proof")
        obligations = cert["proof"]["obligations"]
        _require_keys(obligations, ["trace_equivalence", "state_relation", "termination_guard"], "proof.obligations")
        _reject_extra_keys(
            obligations,
            ["trace_equivalence", "state_relation", "termination_guard", "coverage_policy"],
            "proof.obligations",
        )
        if obligations["trace_equivalence"] is not True:
            raise VerifyError("certificate invalid: proof.obligations.trace_equivalence must be true")
        sr = obligations["state_relation"]
        _require_keys(sr, ["pairs"], "proof.obligations.state_relation")
        _reject_extra_keys(sr, ["pairs"], "proof.obligations.state_relation")
        if not isinstance(sr["pairs"], list) or not sr["pairs"]:
            raise VerifyError("certificate invalid: proof.obligations.state_relation.pairs must be a non-empty list")
        for i, pair in enumerate(sr["pairs"]):
            _require_keys(pair, ["legacy", "modern"], f"proof.obligations.state_relation.pairs[{i}]")
            _reject_extra_keys(pair, ["legacy", "modern"], f"proof.obligations.state_relation.pairs[{i}]")
        tg = obligations["termination_guard"]
        _require_keys(tg, ["max_loop_iterations"], "proof.obligations.termination_guard")
        _reject_extra_keys(tg, ["max_loop_iterations"], "proof.obligations.termination_guard")
        if not isinstance(tg["max_loop_iterations"], int) or tg["max_loop_iterations"] <= 0:
            raise VerifyError(
                "certificate invalid: proof.obligations.termination_guard.max_loop_iterations must be positive int"
            )
        cp = obligations.get("coverage_policy")
        if cp is not None:
            if not isinstance(cp, dict):
                raise VerifyError("certificate invalid: proof.obligations.coverage_policy must be an object")
            _reject_extra_keys(
                cp,
                [
                    "enabled",
                    "min_input_length",
                    "numeric_fields",
                    "string_fields",
                    "required_enum_coverage",
                    "min_distinct_records",
                    "require_condition_boundary_values",
                ],
                "proof.obligations.coverage_policy",
            )
            if "numeric_fields" in cp and not isinstance(cp["numeric_fields"], list):
                raise VerifyError("certificate invalid: proof.obligations.coverage_policy.numeric_fields must be an array")
            if "string_fields" in cp and not isinstance(cp["string_fields"], list):
                raise VerifyError("certificate invalid: proof.obligations.coverage_policy.string_fields must be an array")
            if "min_distinct_records" in cp:
                mdr = cp["min_distinct_records"]
                if not isinstance(mdr, int) or mdr <= 0:
                    raise VerifyError(
                        "certificate invalid: proof.obligations.coverage_policy.min_distinct_records must be positive int"
                    )
            if "required_enum_coverage" in cp:
                rec = cp["required_enum_coverage"]
                if not isinstance(rec, dict):
                    raise VerifyError(
                        "certificate invalid: proof.obligations.coverage_policy.required_enum_coverage must be an object"
                    )
                for field, values in rec.items():
                    if not isinstance(values, list) or not values:
                        raise VerifyError(
                            "certificate invalid: proof.obligations.coverage_policy.required_enum_coverage."
                            f"{field} must be a non-empty array"
                        )

        # Strict schema check for v2 if jsonschema is available.
        try:
            import jsonschema  # type: ignore

            schema_path = os.path.join(os.path.dirname(__file__), "schema", "proof_certificate_v2.json")
            with open(schema_path, "r", encoding="utf-8") as f:
                schema = json.load(f)
            jsonschema.Draft202012Validator(schema).validate(cert)
        except ImportError:
            pass
        return
    raise VerifyError(f"certificate invalid: unsupported certificate_version {version!r}")


def get_state_relation(cert: Dict[str, Any]) -> List[Dict[str, str]]:
    version = str(cert["certificate_version"])
    if version == "1.0":
        return cert["proof"]["state_relation"]
    return cert["proof"]["obligations"]["state_relation"]["pairs"]


def get_max_loop_iterations(cert: Dict[str, Any]) -> int:
    version = str(cert["certificate_version"])
    if version == "2.0":
        return cert["proof"]["obligations"]["termination_guard"]["max_loop_iterations"]
    return cert["semantics"]["max_loop_iterations"]


def get_coverage_policy(cert: Dict[str, Any]) -> Dict[str, Any]:
    version = str(cert["certificate_version"])
    if version == "2.0":
        return cert["proof"]["obligations"].get("coverage_policy", {})
    return cert.get("proof", {}).get("coverage_policy", {})


def snapshot(state: Dict[str, Any]) -> Dict[str, Any]:
    return dict(state)


def run(program: Program, records: List[Dict[str, Any]], cert: Dict[str, Any]) -> Dict[str, Any]:
    state: Dict[str, Any] = {}
    current_loc = SourceLoc()
    io = {
        "records": records,
        "idx": 0,
        "events": [],
    }

    in_field_names = [f.lower() for f in cert["io_model"]["record_fields"]]

    def set_eof(file_name: str, eof_name: str, is_eof: bool) -> None:
        val = 1 if is_eof else 0
        eof_key = eof_name.lower()
        if eof_name.isdigit():
            eof_key = f"*in{eof_name}"
        state[eof_key] = val
        state[f"%eof_{file_name.lower()}"] = val

    def set_found_status(file_name: str, found: bool, status: int) -> None:
        state[f"%found_{file_name.lower()}"] = 1 if found else 0
        state[f"%status_{file_name.lower()}"] = int(status)

    def do_read(file_name: str, eof_name: str) -> None:
        if file_name.upper() != cert["io_model"]["input_file"].upper():
            raise VerifyError(f"unexpected input file {file_name}")
        if io["idx"] >= len(io["records"]):
            set_eof(file_name, eof_name, True)
            set_found_status(file_name, False, 1211)
            payload = {"eof": True}
        else:
            rec = io["records"][io["idx"]]
            io["idx"] += 1
            for k in in_field_names:
                state[k] = rec[k]
            set_eof(file_name, eof_name, False)
            set_found_status(file_name, True, 0)
            payload = {"eof": False, "record": rec}
        io["events"].append(
            {
                "kind": "READ",
                "file": file_name.upper(),
                "payload": payload,
                "state": snapshot(state),
                "loc": {"file": current_loc.file, "line": current_loc.line, "col": current_loc.col},
            }
        )

    def do_chain(file_name: str, key_expr: str, not_found_indicator: str) -> None:
        if file_name.upper() != cert["io_model"]["input_file"].upper():
            raise VerifyError(f"unexpected CHAIN file {file_name}")
        key_value = to_value(key_expr, state)
        found = None
        for rec in io["records"]:
            if rec.get("cust") == key_value:
                found = rec
                break
        if found is None:
            if not_found_indicator and not_found_indicator.isdigit():
                state[f"*in{not_found_indicator}"] = 1
            set_found_status(file_name, False, 1218)
            payload = {"key": key_value, "found": False}
        else:
            if not_found_indicator and not_found_indicator.isdigit():
                state[f"*in{not_found_indicator}"] = 0
            for k in in_field_names:
                state[k] = found[k]
            set_found_status(file_name, True, 0)
            payload = {"key": key_value, "found": True, "record": found}
        io["events"].append(
            {
                "kind": "CHAIN",
                "file": file_name.upper(),
                "payload": payload,
                "state": snapshot(state),
                "loc": {"file": current_loc.file, "line": current_loc.line, "col": current_loc.col},
            }
        )

    def do_write(file_name: str, args: List[str]) -> None:
        out_vals = [to_value(a, state) for a in args]
        io["events"].append(
            {
                "kind": "WRITE",
                "file": file_name.upper(),
                "payload": {"values": out_vals},
                "state": snapshot(state),
                "loc": {"file": current_loc.file, "line": current_loc.line, "col": current_loc.col},
            }
        )

    def exec_block(stmts: List[IRNode]) -> None:
        nonlocal current_loc
        for stmt in stmts:
            current_loc = getattr(stmt, "loc", SourceLoc())
            if isinstance(stmt, IRAssign):
                state[stmt.target.lower()] = eval_expr(stmt.expr, state)
            elif isinstance(stmt, IRRead):
                do_read(stmt.file, stmt.eof)
            elif isinstance(stmt, IRChain):
                do_chain(stmt.file, stmt.key, stmt.not_found_indicator)
            elif isinstance(stmt, IRWrite):
                do_write(stmt.file, stmt.args)
            elif isinstance(stmt, IRNop):
                continue
            elif isinstance(stmt, IRReturn):
                return
            elif isinstance(stmt, IRIf):
                left, op, right = stmt.cond.left, stmt.cond.op, stmt.cond.right
                if eval_cond(left, op, right, state):
                    exec_block(stmt.then_body)
                else:
                    exec_block(stmt.else_body)
            elif isinstance(stmt, IRWhile):
                left, op, right = stmt.cond.left, stmt.cond.op, stmt.cond.right
                guard = 0
                while eval_cond(left, op, right, state):
                    exec_block(stmt.body)
                    guard += 1
                    if guard > get_max_loop_iterations(cert):
                        raise VerifyError(
                            f"loop iteration guard exceeded at {current_loc.file}:{current_loc.line}:{current_loc.col}"
                        )
            else:
                raise VerifyError(f"unknown IR statement type {type(stmt).__name__}")

    exec_block(program.ir)
    return {
        "state": state,
        "events": io["events"],
    }


def _collect_numeric_thresholds_in_ir(stmts: List[IRNode], record_fields: List[str], out: Dict[str, List[int]]) -> None:
    fields = set(record_fields)
    for stmt in stmts:
        if isinstance(stmt, (IRIf, IRWhile)):
            left, right = stmt.cond.left, stmt.cond.right
            left_name = left.strip().lower()
            right_name = right.strip().lower()
            if left_name in fields and re.fullmatch(r"-?\d+", right.strip()):
                out[left_name].append(int(right.strip()))
            if right_name in fields and re.fullmatch(r"-?\d+", left.strip()):
                out[right_name].append(int(left.strip()))
            if isinstance(stmt, IRIf):
                _collect_numeric_thresholds_in_ir(stmt.then_body, record_fields, out)
                _collect_numeric_thresholds_in_ir(stmt.else_body, record_fields, out)
            else:
                _collect_numeric_thresholds_in_ir(stmt.body, record_fields, out)


def enforce_coverage_policy(cert: Dict[str, Any], legacy: Program, modern: Program) -> None:
    policy = get_coverage_policy(cert)
    if policy.get("enabled", False) is not True:
        return

    io_model = cert["io_model"]
    max_len = io_model["max_input_length"]
    min_input_length = int(policy.get("min_input_length", 1))
    if max_len < min_input_length:
        raise VerifyError(
            f"coverage policy violation: max_input_length={max_len} < min_input_length={min_input_length}"
        )

    record_fields = [f.lower() for f in io_model["record_fields"]]
    field_domains = io_model["field_domains"]
    record_fields_upper = {f.upper() for f in io_model["record_fields"]}

    numeric_fields = {f.upper() for f in policy.get("numeric_fields", [])}
    for f in numeric_fields:
        if f not in record_fields_upper:
            raise VerifyError(f"coverage policy violation: numeric field {f} is not in io_model.record_fields")
        dom = field_domains.get(f)
        if dom is None:
            raise VerifyError(f"coverage policy violation: missing numeric field domain for {f}")
        if not all(isinstance(v, int) for v in dom):
            raise VerifyError(f"coverage policy violation: numeric field {f} has non-integer domain values")

    string_fields = {f.upper() for f in policy.get("string_fields", [])}
    for f in string_fields:
        if f not in record_fields_upper:
            raise VerifyError(f"coverage policy violation: string field {f} is not in io_model.record_fields")
        dom = field_domains.get(f)
        if dom is None:
            raise VerifyError(f"coverage policy violation: missing string field domain for {f}")
        if not all(isinstance(v, str) for v in dom):
            raise VerifyError(f"coverage policy violation: string field {f} has non-string domain values")

    required_enum_coverage = policy.get("required_enum_coverage", {})
    if required_enum_coverage:
        if not isinstance(required_enum_coverage, dict):
            raise VerifyError("coverage policy violation: required_enum_coverage must be an object")
        for field_name, required_values in sorted(required_enum_coverage.items()):
            field = str(field_name).upper()
            if field not in record_fields_upper:
                raise VerifyError(
                    f"coverage policy violation: enum coverage field {field} is not in io_model.record_fields"
                )
            if not isinstance(required_values, list) or not required_values:
                raise VerifyError(
                    f"coverage policy violation: required_enum_coverage.{field} must be a non-empty array"
                )
            dom = field_domains[field]
            missing = [v for v in required_values if v not in dom]
            if missing:
                raise VerifyError(
                    f"coverage policy violation: field {field} missing required enum values {missing}"
                )

    min_distinct_records = policy.get("min_distinct_records")
    if min_distinct_records is not None:
        if not isinstance(min_distinct_records, int) or min_distinct_records <= 0:
            raise VerifyError("coverage policy violation: min_distinct_records must be a positive integer")
        distinct_record_count = 1
        for field in io_model["record_fields"]:
            distinct_record_count *= len(field_domains[field.upper()])
        if distinct_record_count < min_distinct_records:
            raise VerifyError(
                "coverage policy violation: "
                f"distinct record domain count={distinct_record_count} < min_distinct_records={min_distinct_records}"
            )

    if policy.get("require_condition_boundary_values", False):
        thresholds: Dict[str, List[int]] = {f: [] for f in record_fields}
        _collect_numeric_thresholds_in_ir(legacy.ir, record_fields, thresholds)
        _collect_numeric_thresholds_in_ir(modern.ir, record_fields, thresholds)
        for field in record_fields:
            if field.upper() not in field_domains:
                continue
            dom = field_domains[field.upper()]
            if not all(isinstance(v, int) for v in dom):
                continue
            dom_set = set(dom)
            for t in thresholds[field]:
                needed = {t - 1, t, t + 1}
                missing = sorted(v for v in needed if v not in dom_set)
                if missing:
                    raise VerifyError(
                        f"coverage policy violation: field {field.upper()} missing boundary values {missing} around threshold {t}"
                    )


def build_domain(cert: Dict[str, Any]) -> List[List[Dict[str, Any]]]:
    domain = cert["io_model"]["field_domains"]
    fields = [f.lower() for f in cert["io_model"]["record_fields"]]
    values = [domain[f.upper()] for f in cert["io_model"]["record_fields"]]

    records = [dict(zip(fields, comb)) for comb in itertools.product(*values)]
    max_len = cert["io_model"]["max_input_length"]

    all_inputs: List[List[Dict[str, Any]]] = []
    for n in range(max_len + 1):
        for tup in itertools.product(records, repeat=n):
            all_inputs.append([dict(r) for r in tup])
    return all_inputs


def check_relation(rel: List[Dict[str, str]], a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    for item in rel:
        lk = item["legacy"].lower()
        mk = item["modern"].lower()
        if a.get(lk, 0) != b.get(mk, 0):
            return False
    return True


def verify(legacy_path: str, modern_path: str, cert_path: str) -> Dict[str, Any]:
    legacy_text = open(legacy_path, "r", encoding="utf-8").read()
    modern_text = open(modern_path, "r", encoding="utf-8").read()
    cert = json.loads(open(cert_path, "r", encoding="utf-8").read())
    validate_certificate(cert)

    if sha256_text(legacy_text) != cert["program_hashes"]["legacy_sha256"]:
        raise VerifyError("legacy hash mismatch")
    if sha256_text(modern_text) != cert["program_hashes"]["modern_sha256"]:
        raise VerifyError("modern hash mismatch")

    legacy = parse_legacy(legacy_text, source_name=legacy_path)
    modern = parse_modern(modern_text, source_name=modern_path)
    enforce_coverage_policy(cert, legacy, modern)

    relation = get_state_relation(cert)
    domains = build_domain(cert)

    for idx, records in enumerate(domains):
        lrun = run(legacy, records, cert)
        mrun = run(modern, records, cert)

        le = lrun["events"]
        me = mrun["events"]
        if len(le) != len(me):
            raise VerifyFailure(
                f"event length mismatch on input #{idx}",
                {
                    "input_index": idx,
                    "input_records": records,
                    "legacy_event_count": len(le),
                    "modern_event_count": len(me),
                },
            )

        for i, (evl, evm) in enumerate(zip(le, me)):
            lloc = evl.get("loc", {})
            mloc = evm.get("loc", {})
            if evl["kind"] != evm["kind"] or evl["file"] != evm["file"]:
                raise VerifyFailure(
                    f"event kind/file mismatch on input #{idx}, event {i} "
                    f"(legacy {lloc.get('file', '')}:{lloc.get('line', 0)}:{lloc.get('col', 0)}, "
                    f"modern {mloc.get('file', '')}:{mloc.get('line', 0)}:{mloc.get('col', 0)})",
                    {
                        "input_index": idx,
                        "event_index": i,
                        "input_records": records,
                        "legacy_event": evl,
                        "modern_event": evm,
                    },
                )
            if evl["payload"] != evm["payload"]:
                raise VerifyFailure(
                    f"event payload mismatch on input #{idx}, event {i} "
                    f"(legacy {lloc.get('file', '')}:{lloc.get('line', 0)}:{lloc.get('col', 0)}, "
                    f"modern {mloc.get('file', '')}:{mloc.get('line', 0)}:{mloc.get('col', 0)})",
                    {
                        "input_index": idx,
                        "event_index": i,
                        "input_records": records,
                        "legacy_event": evl,
                        "modern_event": evm,
                    },
                )
            if not check_relation(relation, evl["state"], evm["state"]):
                raise VerifyFailure(
                    f"state relation mismatch on input #{idx}, event {i} "
                    f"(legacy {lloc.get('file', '')}:{lloc.get('line', 0)}:{lloc.get('col', 0)}, "
                    f"modern {mloc.get('file', '')}:{mloc.get('line', 0)}:{mloc.get('col', 0)})",
                    {
                        "input_index": idx,
                        "event_index": i,
                        "input_records": records,
                        "legacy_event": evl,
                        "modern_event": evm,
                    },
                )

        if not check_relation(relation, lrun["state"], mrun["state"]):
            raise VerifyFailure(
                f"final state relation mismatch on input #{idx}",
                {
                    "input_index": idx,
                    "input_records": records,
                    "legacy_final_state": lrun["state"],
                    "modern_final_state": mrun["state"],
                },
            )

    return {
        "ok": True,
        "inputs_checked": len(domains),
        "model": cert["io_model"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic equivalence checker for legacy/modern RPG subset")
    ap.add_argument("--legacy", required=True)
    ap.add_argument("--modern", required=True)
    ap.add_argument("--cert", required=True)
    ap.add_argument("--counterexample-out", default=None)
    args = ap.parse_args()

    try:
        out = verify(args.legacy, args.modern, args.cert)
        print(json.dumps(out, indent=2, sort_keys=True))
        return 0
    except VerifyFailure as e:
        payload = {"ok": False, "error": str(e), "counterexample": e.counterexample}
        if args.counterexample_out:
            with open(args.counterexample_out, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, sort_keys=True)
        print(json.dumps(payload, indent=2))
        return 1
    except (ParseError, VerifyError) as e:
        print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
