"""Deterministic reference checks for the small local pilot task set."""

from __future__ import annotations

import ast
import re
from typing import Any


def _extract_python(text: str) -> str:
    fenced = re.search(r"```(?:python)?\s*(.*?)```", text, re.IGNORECASE | re.DOTALL)
    return fenced.group(1).strip() if fenced else text.strip()


def _safe_function_tests(answer: str, spec: dict[str, Any]) -> tuple[bool, str]:
    try:
        source = _extract_python(answer)
        tree = ast.parse(source)
        function_name = str(spec["function"])
        function_nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        if len(function_nodes) != 1 or function_nodes[0].name != function_name:
            return False, f"Expected exactly one function named {function_name}."
        forbidden = (ast.Import, ast.ImportFrom, ast.ClassDef, ast.Lambda, ast.Attribute)
        if any(isinstance(node, forbidden) for node in ast.walk(tree)):
            return False, "The submitted code uses a disallowed construct."
        allowed_calls = {"range", "sum", "len", "abs", "min", "max"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (
                not isinstance(node.func, ast.Name) or node.func.id not in allowed_calls
            ):
                return False, "The submitted code calls an unsupported function."
        namespace: dict[str, Any] = {
            "__builtins__": {name: value for name, value in {
                "range": range, "sum": sum, "len": len, "abs": abs, "min": min, "max": max,
            }.items()}
        }
        exec(compile(tree, "<candidate>", "exec"), namespace, namespace)
        candidate = namespace[function_name]
        for args, expected in spec["tests"]:
            if candidate(*args) != expected:
                return False, f"Test {args!r} expected {expected!r}."
        return True, "All deterministic function tests passed."
    except Exception as exc:
        return False, f"Code could not be evaluated: {type(exc).__name__}: {exc}"


def _text_contains_all(text: str, groups: list[list[str]]) -> tuple[bool, list[str]]:
    folded = text.casefold()
    missing = [" / ".join(group) for group in groups if not any(term.casefold() in folded for term in group)]
    return not missing, missing


def evaluate_reference(answer: str, spec: dict[str, Any]) -> dict[str, Any]:
    """Run a reproducible task-specific correctness and explicit-contradiction check."""
    kind = spec.get("kind")
    if kind == "python_function":
        correct, detail = _safe_function_tests(answer, spec)
        return {
            "correct": correct,
            "completeness": 10.0 if correct else 0.0,
            "hallucination_error": False,
            "detail": detail,
        }
    if kind == "exact_number":
        numbers = re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])", answer.replace(",", ""))
        expected = str(spec["answer"])
        correct = expected in numbers
        return {
            "correct": correct,
            "completeness": 10.0 if correct else 0.0,
            "hallucination_error": False,
            "detail": f"Expected final numeric answer {expected}; extracted {numbers!r}.",
        }
    if kind == "reference_terms":
        correct, missing = _text_contains_all(answer, spec["required_groups"])
        folded = answer.casefold()
        prohibited = [pattern for pattern in spec.get("prohibited_patterns", []) if re.search(pattern, folded)]
        return {
            "correct": correct and not prohibited,
            "completeness": round(10.0 * (len(spec["required_groups"]) - len(missing)) / len(spec["required_groups"]), 2),
            "hallucination_error": bool(prohibited),
            "detail": {
                "missing_reference_criteria": missing,
                "matched_prohibited_claim_patterns": prohibited,
            },
        }
    raise ValueError(f"Unsupported evaluation kind: {kind!r}")
