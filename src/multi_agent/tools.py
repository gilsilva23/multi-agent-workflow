"""Allow-listed, side-effect-free tools agents may call.

Deliberately no shell, file, or network tools: an agent that can be
prompt-injected should not gain those capabilities by default.
"""
from __future__ import annotations

import ast
import operator
import re
from collections import Counter

_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_STOP = set("the a an and or of to in for on with is are be this that it as at by from".split())


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        if isinstance(node.op, ast.Pow) and abs(_eval(node.right)) > 12:
            raise ValueError("exponent too large")
        return _BINOPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    raise ValueError(f"unsupported expression element: {type(node).__name__}")


def calculator(expression: str) -> str:
    """Safely evaluate an arithmetic expression (no names or calls)."""
    return str(_eval(ast.parse(expression, mode="eval")))


def word_count(text: str) -> str:
    return str(len(text.split()))


def extract_keywords(text: str, limit: int = 8) -> str:
    words = [w for w in re.findall(r"[a-z][a-z0-9-]{2,}", text.lower()) if w not in _STOP]
    return ", ".join(w for w, _ in Counter(words).most_common(limit))


class ToolRegistry:
    """Name -> callable registry; unknown tools are rejected, never guessed."""

    def __init__(self) -> None:
        self._tools = {
            "calculator": calculator,
            "word_count": word_count,
            "extract_keywords": extract_keywords,
        }

    def names(self) -> list[str]:
        return sorted(self._tools)

    def call(self, name: str, argument: str) -> str:
        if name not in self._tools:
            raise KeyError(f"tool not allow-listed: {name!r} (have {self.names()})")
        return self._tools[name](argument)
