from __future__ import annotations

import ast
import hashlib
import json
from typing import Any

import jsonschema

from app.core.config import load_yaml, settings
from app.schemas.triage import RuleFiringOut


class SafeRuleEvaluator(ast.NodeVisitor):
    """AST-based safe expression evaluator for declarative YAML rules (no arbitrary code execution)."""

    ALLOWED_NODES = (
        ast.Expression,
        ast.BoolOp,
        ast.And,
        ast.Or,
        ast.UnaryOp,
        ast.Not,
        ast.Compare,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.Is,
        ast.IsNot,
        ast.Name,
        ast.Load,
        ast.Constant,
        ast.Call,
    )

    def __init__(self, context: dict[str, Any], flags: set[str]):
        self.context = context
        self.flags = flags

    def evaluate(self, expr: str) -> bool:
        tree = ast.parse(expr, mode="eval")
        for node in ast.walk(tree):
            if not isinstance(node, self.ALLOWED_NODES):
                raise ValueError(f"Disallowed AST node in rule condition: {type(node).__name__}")
        return bool(self.visit(tree.body))

    def visit_BoolOp(self, node: ast.BoolOp) -> bool:
        if isinstance(node.op, ast.And):
            return all(self.visit(v) for v in node.values)
        if isinstance(node.op, ast.Or):
            return any(self.visit(v) for v in node.values)
        raise ValueError("Unsupported BoolOp")

    def visit_UnaryOp(self, node: ast.UnaryOp) -> bool:
        if isinstance(node.op, ast.Not):
            return not self.visit(node.operand)
        raise ValueError("Unsupported UnaryOp")

    def visit_Compare(self, node: ast.Compare) -> bool:
        left = self.visit(node.left)
        for op, right_node in zip(node.ops, node.comparators):
            right = self.visit(right_node)
            if isinstance(op, ast.Eq):
                ok = left == right
            elif isinstance(op, ast.NotEq):
                ok = left != right
            elif isinstance(op, ast.Lt):
                ok = left is not None and right is not None and left < right
            elif isinstance(op, ast.LtE):
                ok = left is not None and right is not None and left <= right
            elif isinstance(op, ast.Gt):
                ok = left is not None and right is not None and left > right
            elif isinstance(op, ast.GtE):
                ok = left is not None and right is not None and left >= right
            elif isinstance(op, ast.Is):
                ok = left is right
            elif isinstance(op, ast.IsNot):
                ok = left is not right
            else:
                raise ValueError("Unsupported comparator")
            if not ok:
                return False
            left = right
        return True

    def visit_Name(self, node: ast.Name) -> Any:
        if node.id in self.context:
            return self.context[node.id]
        raise ValueError(f"Unknown variable in rule condition: {node.id}")

    def visit_Constant(self, node: ast.Constant) -> Any:
        return node.value

    def visit_Call(self, node: ast.Call) -> Any:
        if isinstance(node.func, ast.Name) and node.func.id == "has_flag" and len(node.args) == 1:
            arg = self.visit(node.args[0])
            return str(arg) in self.flags
        raise ValueError("Only has_flag(name) calls are permitted in rule conditions")


def load_validated_rules() -> tuple[dict[str, Any], str]:
    raw_bytes = settings.rules_path.read_bytes()
    checksum = hashlib.sha256(raw_bytes).hexdigest()[:16]
    data = load_yaml(settings.rules_path)
    schema = json.loads(settings.rules_schema_path.read_text(encoding="utf-8"))
    jsonschema.validate(instance=data, schema=schema)
    return data, checksum


def evaluate_safety_rules(
    *,
    age_years: float,
    vitals: dict[str, float | None],
    flag_codes: set[str],
) -> tuple[list[RuleFiringOut], int | None, str | None, str]:
    data, _ = load_validated_rules()
    version = str(data.get("version", "1.0.0"))
    context = {
        "age_years": age_years,
        "sbp": vitals.get("sbp"),
        "dbp": vitals.get("dbp"),
        "pulse": vitals.get("pulse"),
        "temp_c": vitals.get("temp_c"),
        "spo2": vitals.get("spo2"),
    }
    evaluator = SafeRuleEvaluator(context=context, flags=flag_codes)

    fired: list[RuleFiringOut] = []
    min_level: int | None = None
    dept: str | None = None

    for rule in data.get("rules", []):
        if rule.get("status") != "active":
            continue
        if evaluator.evaluate(rule["condition"]):
            r_level = int(rule["min_level"])
            fired.append(
                RuleFiringOut(
                    rule_id=rule["rule_id"],
                    name=rule["name"],
                    trigger_description=rule["trigger_description"],
                    min_level=r_level,
                    recommended_department=rule.get("recommended_department"),
                    source_citation=rule["source_citation"],
                    verified=bool(rule.get("verified", False)),
                    evidence={
                        "age_years": age_years,
                        "sbp": context["sbp"],
                        "pulse": context["pulse"],
                        "temp_c": context["temp_c"],
                        "spo2": context["spo2"],
                        "flags_matched": sorted(flag_codes),
                    },
                )
            )
            if min_level is None or r_level < min_level:
                min_level = r_level
                dept = rule.get("recommended_department")

    return fired, min_level, dept, version
