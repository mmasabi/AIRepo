"""Condition expressions: a small, safe language parsed with Python's ``ast``.

Example::

    battery.voltage < param.BATT_LOW_V and vehicle.in_air
    rc.ch[7] > 1800 or not (gps.fix_type >= 3)

Only literals, signals, params, comparisons, ``and``/``or``/``not`` and
``+ - * /`` are accepted. Anything else (calls, names, attribute tricks) is
rejected, so a spec can never smuggle code into the generated output.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Callable, Union

from .signals import BOOL, NUMBER, RC_CHANNELS, SIGNALS, signal_id


class ExprError(ValueError):
    pass


@dataclass(frozen=True)
class Num:
    value: float


@dataclass(frozen=True)
class Bool:
    value: bool


@dataclass(frozen=True)
class SignalRef:
    key: str
    index: int | None = None

    @property
    def id(self) -> str:
        return signal_id(self.key, self.index)


@dataclass(frozen=True)
class ParamRef:
    name: str


@dataclass(frozen=True)
class Compare:
    op: str  # one of < <= > >= == !=
    left: "Node"
    right: "Node"


@dataclass(frozen=True)
class Arith:
    op: str  # + - * /
    left: "Node"
    right: "Node"


@dataclass(frozen=True)
class Neg:
    operand: "Node"


@dataclass(frozen=True)
class Logic:
    op: str  # and / or
    operands: tuple["Node", ...]


@dataclass(frozen=True)
class Not:
    operand: "Node"


Node = Union[Num, Bool, SignalRef, ParamRef, Compare, Arith, Neg, Logic, Not]

_CMP = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}
_ARITH = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}


def _dotted(node: ast.AST) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def parse(text: str, params: set[str]) -> Node:
    """Parse and type-check a condition. Returns the expression tree."""
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"syntax error in condition {text!r}: {e.msg}") from None
    node = _convert(tree.body, params, text)
    if type_of(node) != BOOL:
        raise ExprError(f"condition {text!r} must be true/false, not a number")
    return node


def _convert(n: ast.AST, params: set[str], src: str) -> Node:
    if isinstance(n, ast.Call):
        raise ExprError(f"function calls are not allowed in conditions: {src!r}")
    if isinstance(n, ast.Constant):
        if isinstance(n.value, bool):
            return Bool(n.value)
        if isinstance(n.value, (int, float)):
            return Num(float(n.value))
        raise ExprError(f"unsupported literal {n.value!r} in {src!r}")

    if isinstance(n, ast.BoolOp):
        op = "and" if isinstance(n.op, ast.And) else "or"
        return Logic(op, tuple(_convert(v, params, src) for v in n.values))

    if isinstance(n, ast.UnaryOp):
        if isinstance(n.op, ast.Not):
            return Not(_convert(n.operand, params, src))
        if isinstance(n.op, ast.USub):
            inner = _convert(n.operand, params, src)
            return Num(-inner.value) if isinstance(inner, Num) else Neg(inner)
        raise ExprError(f"unsupported unary operator in {src!r}")

    if isinstance(n, ast.BinOp):
        op = _ARITH.get(type(n.op))
        if op is None:
            raise ExprError(f"unsupported operator in {src!r} (use + - * /)")
        return Arith(op, _convert(n.left, params, src), _convert(n.right, params, src))

    if isinstance(n, ast.Compare):
        # a < b < c  ->  (a < b) and (b < c)
        operands = [n.left, *n.comparators]
        parts = []
        for op, lhs, rhs in zip(n.ops, operands, operands[1:]):
            sym = _CMP.get(type(op))
            if sym is None:
                raise ExprError(f"unsupported comparison in {src!r}")
            parts.append(Compare(sym, _convert(lhs, params, src), _convert(rhs, params, src)))
        return parts[0] if len(parts) == 1 else Logic("and", tuple(parts))

    if isinstance(n, ast.Subscript):
        key = _dotted(n.value)
        sig = SIGNALS.get(key or "")
        if not sig or not sig.indexed:
            raise ExprError(f"{key or 'expression'} cannot be indexed in {src!r}")
        idx = n.slice
        if not (isinstance(idx, ast.Constant) and isinstance(idx.value, int) and not isinstance(idx.value, bool)):
            raise ExprError(f"{key}[...] needs a whole-number channel in {src!r}")
        if not 1 <= idx.value <= RC_CHANNELS:
            raise ExprError(f"{key}[{idx.value}] out of range 1-{RC_CHANNELS}")
        return SignalRef(key, idx.value)

    if isinstance(n, (ast.Attribute, ast.Name)):
        key = _dotted(n)
        if key is None:
            raise ExprError(f"unsupported expression in {src!r}")
        if key.startswith("param."):
            name = key[len("param."):]
            if name not in params:
                raise ExprError(f"unknown parameter {name!r} in {src!r}; declare it under params:")
            return ParamRef(name)
        sig = SIGNALS.get(key)
        if sig is None:
            raise ExprError(f"unknown signal {key!r} in {src!r}; run `uavgen signals` for the list")
        if sig.indexed:
            raise ExprError(f"{key} needs a channel number, e.g. {key}[7]")
        return SignalRef(key)

    raise ExprError(f"unsupported expression {ast.dump(n)[:40]}... in {src!r}")


def type_of(node: Node) -> str:
    if isinstance(node, (Num, ParamRef)):
        return NUMBER
    if isinstance(node, Bool):
        return BOOL
    if isinstance(node, SignalRef):
        return SIGNALS[node.key].type
    if isinstance(node, (Arith, Neg)):
        for child in (node.left, node.right) if isinstance(node, Arith) else (node.operand,):
            if type_of(child) != NUMBER:
                raise ExprError("arithmetic needs numbers, not true/false values")
        return NUMBER
    if isinstance(node, Compare):
        lt, rt = type_of(node.left), type_of(node.right)
        if lt != rt:
            raise ExprError("cannot compare a number with a true/false value")
        if lt == BOOL and node.op not in ("==", "!="):
            raise ExprError(f"true/false values only support == and !=, not {node.op}")
        return BOOL
    if isinstance(node, (Logic, Not)):
        for child in node.operands if isinstance(node, Logic) else (node.operand,):
            if type_of(child) != BOOL:
                raise ExprError("and/or/not need true/false operands; did you forget a comparison?")
        return BOOL
    raise ExprError(f"unknown node {node!r}")


def walk(node: Node):
    yield node
    for attr in ("left", "right", "operand"):
        child = getattr(node, attr, None)
        if child is not None:
            yield from walk(child)
    for child in getattr(node, "operands", ()):
        yield from walk(child)


def signals_used(node: Node) -> list[SignalRef]:
    seen: dict[str, SignalRef] = {}
    for n in walk(node):
        if isinstance(n, SignalRef):
            seen.setdefault(n.id, n)
    return list(seen.values())


@dataclass
class Dialect:
    """Operator spelling and leaf rendering for a target language."""

    and_: str
    or_: str
    not_: str
    ne: str
    true: str
    false: str
    number: Callable[[float], str]
    signal: Callable[[SignalRef], str]
    param: Callable[[str], str]


def emit(node: Node, d: Dialect) -> str:
    if isinstance(node, Num):
        return d.number(node.value)
    if isinstance(node, Bool):
        return d.true if node.value else d.false
    if isinstance(node, SignalRef):
        return d.signal(node)
    if isinstance(node, ParamRef):
        return d.param(node.name)
    if isinstance(node, Neg):
        return f"(-{emit(node.operand, d)})"
    if isinstance(node, Arith):
        return f"({emit(node.left, d)} {node.op} {emit(node.right, d)})"
    if isinstance(node, Compare):
        op = d.ne if node.op == "!=" else node.op
        return f"({emit(node.left, d)} {op} {emit(node.right, d)})"
    if isinstance(node, Not):
        return f"({d.not_}{emit(node.operand, d)})"
    if isinstance(node, Logic):
        joiner = f" {d.and_ if node.op == 'and' else d.or_} "
        return "(" + joiner.join(emit(o, d) for o in node.operands) + ")"
    raise ExprError(f"cannot emit {node!r}")
