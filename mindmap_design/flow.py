"""Visustin-inspired Control-Flow Graph (CFG) & static bug-risk analyzer for Python."""

from __future__ import annotations

import ast
import heapq
import warnings
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from .complexity import FunctionLoopProfile, LoopCallSite, QuadraticTrap, analyze_function_loops
from .remediation import classify_file_role

_MATCH_TYPE = getattr(ast, "Match", None)
_TRY_STAR_TYPE = getattr(ast, "TryStar", None)

MAINTAINABILITY_CODES = frozenset({"DEEP_NESTING", "HIGH_COMPLEXITY", "QUADRATIC_LOOP_RISK"})
_MUTABLE_CALL_NAMES = frozenset({"list", "dict", "set", "bytearray"})
MAX_FUNCTIONS_PER_QUEUED_FILE = 8
MAX_EMBEDDED_REFACTOR_CANDIDATES = 80
MONOLITH_LOC_THRESHOLD = 350
FLAT_LONG_MIN_LOC = 170
_ROLE_ORDER = {"hub": 0, "service": 1, "leaf": 2}
_TIER_ORDER = {"monolith": 0, "dense": 1, "flat_long": 2}

_CLEANUP_CALLS = frozenset({
    "close", "unlink", "remove", "rmdir", "discard", "clear",
    "cancel", "terminate", "kill", "flush", "shutdown", "release",
})
_SAFE_CONV_CALLS = frozenset({
    "int", "float", "str", "bool", "len", "getattr", "hasattr", "Decimal",
})
_HIGH_IMPACT_CALLS = frozenset({
    "save", "commit", "execute", "executemany", "insert", "update", "delete",
    "write", "write_text", "write_bytes", "send", "publish", "post", "put", "patch",
    "create", "bulk_create", "bulk_update", "rollback",
})

HUMAN_IMPACT = {
    "en": {
        "UNREACHABLE_CODE": "This step sits after an exit and never executes in actual runs.",
        "INFINITE_LOOP_RISK": "Loop has no visible exit condition and may freeze the process.",
        "ONE_ITERATION_LOOP": "This loop exits on its very first item and never checks the remaining items.",
        "FINALLY_OVERRIDES_EXIT": "Cleanup block overrides the outcome and silently discards active errors.",
        "SWALLOWED_EXCEPTION": "If an error occurs here, execution does not stop — it hides the failure and continues.",
        "INCONSISTENT_RETURN": "Some conditions return data while others silently fall through empty (None).",
        "MUTABLE_DEFAULT_ARG": "Default collection is shared across calls and may leak state between operations.",
        "QUADRATIC_LOOP_RISK": "Repeatedly scans or shifts a growing list inside a loop; can noticeably slow down as data grows.",
        "DEEP_NESTING": "Many conditions are nested inside each other; edge cases are harder to verify.",
        "HIGH_COMPLEXITY": "High number of decision branches packed into a single step.",
    },
    "tr": {
        "UNREACHABLE_CODE": "Bu adım bir çıkışın arkasında kaldığı için gerçek çalışmada hiç devreye girmez.",
        "INFINITE_LOOP_RISK": "Döngünün görünür bir çıkış koşulu yok; işlemi kilitleyebilir.",
        "ONE_ITERATION_LOOP": "Bu döngü daha ilk öğede işlemden çıkıyor; listedeki kalan öğelere hiç bakmaz.",
        "FINALLY_OVERRIDES_EXIT": "Temizlik (finally) bloğu önceki sonucu ezer ve oluşmuş hataları sessizce yok sayar.",
        "SWALLOWED_EXCEPTION": "Bu adımda hata çıkarsa sistem durmaz; hatayı gizleyip sonraki adıma devam eder.",
        "INCONSISTENT_RETURN": "Bazı durumlar veri dönerken bazı durumlar sessizce boş (None) döner.",
        "MUTABLE_DEFAULT_ARG": "Varsayılan koleksiyon çağrılar arasında ortak kullanılır; önceki işlemin verisi sızabilir.",
        "QUADRATIC_LOOP_RISK": "Döngü içinde büyüyen bir listeyi her adımda baştan tarıyor veya kaydırıyor; veri arttığında sistemi ciddi yavaşlatabilir.",
        "DEEP_NESTING": "Çok sayıda koşul birbiri içine geçmiş; kenar durumların doğrulanması zorlaşır.",
        "HIGH_COMPLEXITY": "Tek adımda çok fazla karar dalı toplanmış.",
    },
}

TEXT = {
    "en": {
        "start": "START",
        "end": "END",
        "dead_prefix": "DEAD: ",
        "unreachable": "Unreachable code after return/raise/break/continue.",
        "swallowed": "Swallowed exception: except block does nothing.",
        "inconsistent_return": "Inconsistent return: some paths return a value while others use bare return or fall through.",
        "infinite_loop": "Possible infinite loop: 'while True' has no break, return, or raise.",
        "one_iteration_loop": "Loop exits unconditionally on its first iteration (no path loops back).",
        "finally_override": "Control-flow exit ('{kind}') inside 'finally' silently discards active exceptions.",
        "mutable_default": "Mutable default argument ({expr}): shared across calls unless copied.",
        "quadratic_loop": "Repeated linear operation inside loop ({expr}). {hint}",
        "deep_nesting": "Deep control-flow nesting (depth {d} >= 4).",
        "high_complexity": "High cyclomatic complexity (CC = {cc} >= 10).",
    },
    "tr": {
        "start": "BAŞLA",
        "end": "BİTİŞ",
        "dead_prefix": "ÖLÜ KOD: ",
        "unreachable": "return/raise/break/continue sonrası erişilemeyen kod.",
        "swallowed": "Yutulmuş istisna: except bloğu hiçbir işlem yapmıyor.",
        "inconsistent_return": "Tutarsız return: bazı dallar değer dönerken diğerleri boş return yapıyor veya fonksiyon sonuna düşüyor.",
        "infinite_loop": "Sonsuz döngü riski: 'while True' içinde break, return veya raise yok.",
        "one_iteration_loop": "Döngü ilk turda koşulsuz çıkıyor (hiçbir dal döngü başına geri dönmüyor).",
        "finally_override": "'finally' bloğu içindeki '{kind}' aktif istisnaları sessizce yutar ve dönüş değerini ezer.",
        "mutable_default": "Değiştirilebilir varsayılan argüman ({expr}): çağrılar arasında aynı nesne paylaşılır.",
        "quadratic_loop": "Döngü içinde tekrarlı doğrusal işlem ({expr}). {hint}",
        "deep_nesting": "Derin iç içe dallanma (derinlik {d} >= 4).",
        "high_complexity": "Yüksek siklomatik karmaşıklık (CC = {cc} >= 10).",
    },
}


def _short_expr(node: ast.AST, limit: int = 52) -> str:
    try:
        text = ast.unparse(node)
    except Exception:  # noqa: BLE001
        text = type(node).__name__
    text = " ".join(text.split())
    return text[: limit - 1] + "…" if len(text) > limit else text


def _is_noop_body(stmts: list[ast.stmt]) -> bool:
    for s in stmts:
        if isinstance(s, ast.Pass):
            continue
        if (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                and (s.value.value is Ellipsis or isinstance(s.value.value, str))):
            continue
        return False
    return True


def _is_broad_handler(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return True
    if isinstance(handler.type, ast.Name):
        return handler.type.id in ("Exception", "BaseException")
    if isinstance(handler.type, ast.Tuple):
        return any(isinstance(e, ast.Name) and e.id in ("Exception", "BaseException") for e in handler.type.elts)
    return False


def _is_swallowed_handler(handler: ast.ExceptHandler) -> bool:
    if _is_noop_body(handler.body):
        return True
    has_continue = False
    for s in handler.body:
        if isinstance(s, ast.Continue):
            has_continue = True
            continue
        if isinstance(s, ast.Pass):
            continue
        if (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                and (s.value.value is Ellipsis or isinstance(s.value.value, str))):
            continue
        return False
    return has_continue and _is_broad_handler(handler)


def _extract_call_names(call_node: ast.Call) -> tuple[str, str]:
    fn = call_node.func
    if isinstance(fn, ast.Name):
        return fn.id, ""
    if isinstance(fn, ast.Attribute):
        qual = f"{fn.value.id}.{fn.attr}" if isinstance(fn.value, ast.Name) and fn.value.id not in ("self", "cls") else ""
        return fn.attr, qual
    return "", ""


def _node_mutates_state(node: ast.AST) -> bool:
    if isinstance(node, (ast.Delete, ast.Await)):
        return True
    if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return any(isinstance(t, (ast.Attribute, ast.Subscript)) for t in targets)
    return False


def _handler_may_reraise(handler: ast.ExceptHandler) -> bool:
    stack: list[ast.AST] = list(handler.body)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(n, ast.Raise):
            return True
        stack.extend(ast.iter_child_nodes(n))
    return False


def _inspect_try_body(stmts: list[ast.stmt]) -> tuple[list[str], bool]:
    """Extract distinct called names and whether ``stmts`` mutate state/await/I/O (ignoring nested defs)."""
    calls: list[str] = []
    seen_calls: set[str] = set()
    has_mutation = False
    stack: list[ast.AST] = list(reversed(stmts))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(node, ast.Try) or (_TRY_STAR_TYPE is not None and isinstance(node, _TRY_STAR_TYPE)):
            absorbs_all = any(_is_broad_handler(h) and not _handler_may_reraise(h) for h in node.handlers)
            children: list[ast.AST] = []
            if not absorbs_all:
                children.extend(node.body)
            children.extend(node.handlers)
            children.extend(node.orelse)
            children.extend(node.finalbody)
            stack.extend(reversed(children))
            continue
        if isinstance(node, ast.Call):
            cname, qual = _extract_call_names(node)
            for candidate in (cname, qual):
                if candidate and candidate not in seen_calls and len(calls) < 12:
                    seen_calls.add(candidate)
                    calls.append(candidate)
            if cname in _HIGH_IMPACT_CALLS:
                has_mutation = True
        elif not has_mutation and _node_mutates_state(node):
            has_mutation = True
        stack.extend(reversed(list(ast.iter_child_nodes(node))))
    return calls, has_mutation


def _classify_swallowed_risk(
    handler: ast.ExceptHandler,
    wrapped_calls: list[str],
    has_mutation: bool,
    stmt_count: int,
) -> tuple[str, str]:
    """Return ``(risk_tier, handler_type)`` where ``risk_tier`` is ``'high'``, ``'medium'``, or ``'low'``."""
    htype = "bare" if handler.type is None else _short_expr(handler.type, 40)
    is_broad = _is_broad_handler(handler)
    bare_calls = {c.rsplit(".", 1)[-1] for c in wrapped_calls}
    if (is_broad and (has_mutation or bool(bare_calls) or stmt_count > 1)) or (
        has_mutation and not (bare_calls and bare_calls <= _CLEANUP_CALLS)
    ):
        return "high", htype
    if (not is_broad) and (not has_mutation) and stmt_count <= 2 and (
        not bare_calls or bare_calls <= (_CLEANUP_CALLS | _SAFE_CONV_CALLS)
    ):
        return "low", htype
    return "medium", htype


def classify_refactor_tier(
    loc: int,
    complexity: int,
    max_depth: int,
    *,
    monolith_loc: int = MONOLITH_LOC_THRESHOLD,
    flat_min_loc: int = FLAT_LONG_MIN_LOC,
) -> str:
    """Classify maintainability-flagged functions into pragmatic refactor tiers based on ``LOC`` + ``CC x Depth``.

    * ``'monolith'``: ``loc >= monolith_loc`` AND deep/branch-heavy -> active structural refactor target.
    * ``'flat_long'``: ``loc >= flat_min_loc`` with shallow nesting (``max_depth <= 3``) -> working flat flow, excluded from active refactor list.
    * ``'dense'``: ``loc < monolith_loc`` with ``CC >= 10`` or ``max_depth >= 4`` -> guard-clause / unit-test candidate.
    * ``''``: normal function without maintainability signals (``CC < 10`` and ``max_depth < 4``).
    """
    if complexity < 10 and max_depth < 4:
        return ""
    score = complexity * max(1, max_depth)
    if loc >= monolith_loc and (max_depth >= 4 or complexity >= 15 or score >= 60):
        return "monolith"
    if loc >= flat_min_loc and max_depth <= 3:
        return "flat_long"
    return "dense"


def _cc_bucket(cc: int) -> str:
    if cc < 10:
        return "<10"
    if cc < 20:
        return "10-19"
    if cc < 40:
        return "20-39"
    return "40+"


def _depth_bucket(depth: int) -> str:
    if depth <= 3:
        return "<=3"
    if depth <= 5:
        return "4-5"
    return "6+"


def build_refactor_summary(
    candidates: list[dict[str, Any]],
    *,
    monolith_loc: int = MONOLITH_LOC_THRESHOLD,
    flat_min_loc: int = FLAT_LONG_MIN_LOC,
) -> dict[str, Any]:
    """Aggregate deduplicated function-level ``CC x Depth x LOC`` matrix and 3-cluster counts."""
    cc_keys = ("<10", "10-19", "20-39", "40+")
    d_keys = ("<=3", "4-5", "6+")
    matrix: dict[str, dict[str, int]] = {ck: {dk: 0 for dk in d_keys} for ck in cc_keys}
    counts = {"monolith": 0, "dense": 0, "flat_long": 0, "total": len(candidates)}
    loc_buckets = {f"<{flat_min_loc}": 0, f"{flat_min_loc}-{monolith_loc - 1}": 0, f"{monolith_loc}+": 0}
    for c in candidates:
        tier = str(c.get("tier") or "")
        if tier in counts:
            counts[tier] += 1
        cc = int(c.get("complexity") or 1)
        depth = int(c.get("max_depth") or 0)
        loc = int(c.get("loc") or 1)
        matrix[_cc_bucket(cc)][_depth_bucket(depth)] += 1
        if loc < flat_min_loc:
            loc_buckets[f"<{flat_min_loc}"] += 1
        elif loc < monolith_loc:
            loc_buckets[f"{flat_min_loc}-{monolith_loc - 1}"] += 1
        else:
            loc_buckets[f"{monolith_loc}+"] += 1
    return {
        "monolith_loc_threshold": monolith_loc,
        "flat_min_loc": flat_min_loc,
        "counts": counts,
        "loc_buckets": loc_buckets,
        "cc_buckets": list(cc_keys),
        "depth_buckets": list(d_keys),
        "cc_depth_matrix": matrix,
    }


def _is_always_true(test: ast.AST) -> bool:
    return isinstance(test, ast.Constant) and bool(test.value) is True


def _is_always_false(test: ast.AST) -> bool:
    return isinstance(test, ast.Constant) and bool(test.value) is False


def _is_terminal_call(stmt: ast.stmt) -> bool:
    if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)):
        return False
    fn = stmt.value.func
    return (
        isinstance(fn, ast.Attribute)
        and isinstance(fn.value, ast.Name)
        and (fn.value.id, fn.attr) in {("sys", "exit"), ("os", "_exit")}
    )


def _has_loop_exit(stmts: list[ast.stmt]) -> bool:
    """True if ``stmts`` can exit the enclosing loop (ignoring nested-loop breaks and inner defs)."""
    for node in stmts:
        if isinstance(node, (ast.Break, ast.Return, ast.Raise)) or _is_terminal_call(node):
            return True
        if isinstance(node, ast.Continue):
            return False
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            # Break inside a nested loop only exits that inner loop; return/raise still exits outer.
            if _has_non_break_exit(node.body) or _has_loop_exit(node.orelse):
                return True
            continue
        if isinstance(node, ast.If):
            if _is_always_false(node.test):
                if _has_loop_exit(node.orelse):
                    return True
            elif _is_always_true(node.test):
                if _has_loop_exit(node.body):
                    return True
            elif _has_loop_exit(node.body) or _has_loop_exit(node.orelse):
                return True
            continue
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt) and _has_loop_exit([child]):
                return True
            if isinstance(child, ast.ExceptHandler) and _has_loop_exit(child.body):
                return True
            if hasattr(ast, "match_case") and isinstance(child, ast.match_case) and _has_loop_exit(child.body):
                return True
    return False


def _has_non_break_exit(stmts: list[ast.stmt]) -> bool:
    """True if ``stmts`` contains a return/raise that exits an enclosing function (ignoring inner defs)."""
    for node in stmts:
        if isinstance(node, (ast.Return, ast.Raise)) or _is_terminal_call(node):
            return True
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.If):
            if _is_always_false(node.test):
                if _has_non_break_exit(node.orelse):
                    return True
            elif _is_always_true(node.test):
                if _has_non_break_exit(node.body):
                    return True
            elif _has_non_break_exit(node.body) or _has_non_break_exit(node.orelse):
                return True
            continue
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt) and _has_non_break_exit([child]):
                return True
            if isinstance(child, ast.ExceptHandler) and _has_non_break_exit(child.body):
                return True
            if hasattr(ast, "match_case") and isinstance(child, ast.match_case) and _has_non_break_exit(child.body):
                return True
    return False


def _has_yield(stmts: list[ast.stmt]) -> bool:
    """True if ``stmts`` yield: a generator loop is paced by its consumer, so it is not a hang risk."""
    stack: list[ast.AST] = list(stmts)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Yield, ast.YieldFrom)):
            return True
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        stack.extend(ast.iter_child_nodes(node))
    return False


def _is_mutable_default_expr(expr: ast.AST | None) -> bool:
    if expr is None:
        return False
    if isinstance(expr, (ast.List, ast.Dict, ast.Set)):
        return True
    return (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Name)
        and expr.func.id in _MUTABLE_CALL_NAMES
    )


def _iter_mutable_defaults(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[tuple[str, ast.AST]]:
    hits: list[tuple[str, ast.AST]] = []
    pos_args = [*fn.args.posonlyargs, *fn.args.args]
    defaults = list(fn.args.defaults)
    offset = len(pos_args) - len(defaults)
    for arg, default_expr in zip(pos_args[offset:], defaults):
        if _is_mutable_default_expr(default_expr):
            hits.append((arg.arg, default_expr))
    for arg, kw_default in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
        if kw_default is not None and _is_mutable_default_expr(kw_default):
            hits.append((arg.arg, kw_default))
    return hits


def _finally_escaping_exits(stmts: list[ast.stmt], *, in_loop: bool = False) -> list[tuple[str, int]]:
    """Find ``return`` / ``break`` / ``continue`` escaping a ``finally`` block (ignoring inner defs/loops)."""
    exits: list[tuple[str, int]] = []
    for node in stmts:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.Return):
            exits.append(("return", getattr(node, "lineno", 1)))
            continue
        if isinstance(node, ast.Break) and not in_loop:
            exits.append(("break", getattr(node, "lineno", 1)))
            continue
        if isinstance(node, ast.Continue) and not in_loop:
            exits.append(("continue", getattr(node, "lineno", 1)))
            continue
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            exits.extend(_finally_escaping_exits(node.body, in_loop=True))
            exits.extend(_finally_escaping_exits(node.orelse, in_loop=in_loop))
            continue
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt):
                exits.extend(_finally_escaping_exits([child], in_loop=in_loop))
            elif isinstance(child, ast.ExceptHandler) or (
                hasattr(ast, "match_case") and isinstance(child, ast.match_case)
            ):
                exits.extend(_finally_escaping_exits(child.body, in_loop=in_loop))
    return exits


def _bug_risk_count(findings: list[dict[str, Any]]) -> int:
    return sum(1 for f in findings if f.get("code") not in MAINTAINABILITY_CODES)


class _CFGBuilder:
    def __init__(self, lang: str = "en") -> None:
        self.lang = lang if lang in TEXT else "en"
        self.t = TEXT.get(lang, TEXT["en"])
        self.impact_t = HUMAN_IMPACT.get(lang, HUMAN_IMPACT["en"])
        self.nodes: list[dict[str, Any]] = []
        self.edges: list[dict[str, Any]] = []
        self.findings: list[dict[str, Any]] = []
        self._counter = 0
        self._loop_stack: list[tuple[str, list[tuple[str, str]]]] = []
        self.complexity = 1
        self.max_depth = 0
        self._has_value_return = False
        self._has_none_return = False

    def _add_node(self, kind: str, label: str, line: int, end_line: int | None = None) -> str:
        self._counter += 1
        nid = f"n{self._counter}"
        self.nodes.append({
            "id": nid,
            "kind": kind,
            "label": label,
            "line": line,
            "end_line": end_line or line,
        })
        return nid

    def _add_edge(self, src: str, dst: str, kind: str = "normal", label: str = "") -> None:
        self.edges.append({"from": src, "to": dst, "kind": kind, "label": label})

    def _connect_all(self, tails: list[tuple[str, str]], dst: str) -> None:
        for nid, ekind in tails:
            self._add_edge(nid, dst, kind=ekind, label="True" if ekind == "true" else ("False" if ekind == "false" else ""))

    def _emit_finding(
        self,
        severity: str,
        code: str,
        line: int,
        message: str,
        node_id: str,
        *,
        extra: dict[str, Any] | None = None,
    ) -> None:
        category = "maintainability" if code in MAINTAINABILITY_CODES else "bug_risk"
        entry: dict[str, Any] = {
            "severity": severity,
            "code": code,
            "category": category,
            "line": line,
            "message": message,
            "human_impact": self.impact_t.get(code, ""),
            "node_id": node_id,
        }
        if extra:
            entry.update(extra)
        self.findings.append(entry)

    def build_function(self, fn: ast.FunctionDef | ast.AsyncFunctionDef | ast.Module,
                       name: str, start_line: int, end_line: int) -> dict[str, Any]:
        start_id = self._add_node("start", f"{self.t['start']}: {name}", start_line, start_line)
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for arg_name, default_expr in _iter_mutable_defaults(fn):
                dline = getattr(default_expr, "lineno", start_line)
                expr_txt = f"{arg_name}={_short_expr(default_expr, 24)}"
                self._emit_finding(
                    "warn",
                    "MUTABLE_DEFAULT_ARG",
                    dline,
                    self.t["mutable_default"].format(expr=expr_txt),
                    start_id,
                )
        body = list(fn.body)
        # Skip leading docstring node in flowchart for readability
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            body = body[1:]

        tails = self._process_block(body, [(start_id, "normal")], depth=0)
        if tails:
            end_id = self._add_node("end", self.t["end"], end_line, end_line)
            if not isinstance(fn, ast.Module):
                self._has_none_return = True
            self._connect_all(tails, end_id)

        if not isinstance(fn, ast.Module) and self._has_value_return and self._has_none_return:
            self._emit_finding("warn", "INCONSISTENT_RETURN", start_line, self.t["inconsistent_return"], start_id)
        if self.max_depth >= 4:
            self._emit_finding("warn", "DEEP_NESTING", start_line, self.t["deep_nesting"].format(d=self.max_depth), start_id)
        if self.complexity >= 10:
            self._emit_finding("warn", "HIGH_COMPLEXITY", start_line, self.t["high_complexity"].format(cc=self.complexity), start_id)

        loc = max(1, end_line - start_line + 1)
        cc_x_depth = self.complexity * max(1, self.max_depth)
        refactor_tier = "" if isinstance(fn, ast.Module) else classify_refactor_tier(loc, self.complexity, self.max_depth)
        return {
            "name": name,
            "line": start_line,
            "end_line": end_line,
            "loc": loc,
            "complexity": self.complexity,
            "max_depth": self.max_depth,
            "cc_x_depth": cc_x_depth,
            "refactor_tier": refactor_tier,
            "nodes": self.nodes,
            "edges": self.edges,
            "findings": self.findings,
        }

    def _is_compound(self, stmt: ast.stmt) -> bool:
        compound: tuple[type, ...] = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith,
                                     ast.Return, ast.Raise, ast.Break, ast.Continue)
        if _MATCH_TYPE is not None:
            compound = (*compound, _MATCH_TYPE)
        if _TRY_STAR_TYPE is not None:
            compound = (*compound, _TRY_STAR_TYPE)
        return isinstance(stmt, compound) or _is_terminal_call(stmt)

    def _process_block(self, stmts: list[ast.stmt], incoming: list[tuple[str, str]], depth: int) -> list[tuple[str, str]]:
        self.max_depth = max(self.max_depth, depth)
        tails = list(incoming)
        i = 0
        while i < len(stmts):
            stmt = stmts[i]
            if not tails:
                # Unreachable code after return/raise/break/continue
                dead_line = getattr(stmt, "lineno", 1)
                dead_end = getattr(stmt, "end_lineno", dead_line) or dead_line
                dead_id = self._add_node("dead", self.t["dead_prefix"] + _short_expr(stmt, 42), dead_line, dead_end)
                self._emit_finding("error", "UNREACHABLE_CODE", dead_line, self.t["unreachable"], dead_id)
                break

            if not self._is_compound(stmt):
                group: list[ast.stmt] = [stmt]
                while len(group) < 3 and i + 1 < len(stmts) and not self._is_compound(stmts[i + 1]):
                    i += 1
                    group.append(stmts[i])
                label = "\n".join(_short_expr(s) for s in group)
                sline = getattr(group[0], "lineno", 1)
                eline = getattr(group[-1], "end_lineno", sline) or sline
                nid = self._add_node("process", label, sline, eline)
                self._connect_all(tails, nid)
                tails = [(nid, "normal")]
                i += 1
                continue

            tails = self._process_stmt(stmt, tails, depth)
            i += 1
        return tails

    def _process_stmt(self, stmt: ast.stmt, incoming: list[tuple[str, str]], depth: int) -> list[tuple[str, str]]:
        sline = getattr(stmt, "lineno", 1)
        eline = getattr(stmt, "end_lineno", sline) or sline

        if isinstance(stmt, ast.If):
            self.complexity += 1
            dec_id = self._add_node("decision", f"if {_short_expr(stmt.test)}?", sline, getattr(stmt.test, "end_lineno", sline) or sline)
            self._connect_all(incoming, dec_id)
            true_tails = self._process_block(stmt.body, [(dec_id, "true")], depth + 1)
            if stmt.orelse:
                is_elif = len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ast.If)
                false_tails = self._process_block(stmt.orelse, [(dec_id, "false")], depth if is_elif else depth + 1)
            else:
                false_tails = [(dec_id, "false")]
            return true_tails + false_tails

        if isinstance(stmt, (ast.For, ast.AsyncFor)):
            self.complexity += 1
            lbl = f"for {_short_expr(stmt.target)} in {_short_expr(stmt.iter, 30)}"
            loop_id = self._add_node("loop", lbl, sline, sline)
            self._connect_all(incoming, loop_id)
            break_tails: list[tuple[str, str]] = []
            self._loop_stack.append((loop_id, break_tails))
            body_tails = self._process_block(stmt.body, [(loop_id, "true")], depth + 1)
            self._loop_stack.pop()
            for tid, _ in body_tails:
                self._add_edge(tid, loop_id, kind="loop_back", label="next")
            has_back_edge = any(e["kind"] == "loop_back" and e["to"] == loop_id for e in self.edges)
            if not has_back_edge and not _has_yield(stmt.body) and not _is_intentional_first_item_loop(stmt):
                self._emit_finding("warn", "ONE_ITERATION_LOOP", sline, self.t["one_iteration_loop"], loop_id)
            if stmt.orelse:
                else_tails = self._process_block(stmt.orelse, [(loop_id, "false")], depth + 1)
                return else_tails + break_tails
            return [(loop_id, "false"), *break_tails]

        if isinstance(stmt, ast.While):
            self.complexity += 1
            loop_id = self._add_node("loop", f"while {_short_expr(stmt.test)}?", sline, sline)
            self._connect_all(incoming, loop_id)
            always_true = _is_always_true(stmt.test)
            if always_true and not _has_loop_exit(stmt.body) and not _has_yield(stmt.body):
                self._emit_finding("error", "INFINITE_LOOP_RISK", sline, self.t["infinite_loop"], loop_id)
            break_tails = []
            self._loop_stack.append((loop_id, break_tails))
            body_tails = self._process_block(stmt.body, [(loop_id, "true")], depth + 1)
            self._loop_stack.pop()
            for tid, _ in body_tails:
                self._add_edge(tid, loop_id, kind="loop_back", label="loop")
            has_back_edge = any(e["kind"] == "loop_back" and e["to"] == loop_id for e in self.edges)
            if not has_back_edge and not _is_always_false(stmt.test) and not _has_yield(stmt.body):
                self._emit_finding("warn", "ONE_ITERATION_LOOP", sline, self.t["one_iteration_loop"], loop_id)
            if always_true:
                return break_tails
            if stmt.orelse:
                else_tails = self._process_block(stmt.orelse, [(loop_id, "false")], depth + 1)
                return else_tails + break_tails
            return [(loop_id, "false"), *break_tails]

        if isinstance(stmt, ast.Try) or (_TRY_STAR_TYPE is not None and isinstance(stmt, _TRY_STAR_TYPE)):
            try_id = self._add_node("try", "try:", sline, sline)
            self._connect_all(incoming, try_id)
            try_info: tuple[int, list[str], bool] | None = None
            ok_tails = self._process_block(stmt.body, [(try_id, "normal")], depth + 1)
            if stmt.orelse and ok_tails:
                ok_tails = self._process_block(stmt.orelse, ok_tails, depth + 1)
            exc_tails: list[tuple[str, str]] = []
            for handler in stmt.handlers:
                self.complexity += 1
                hline = getattr(handler, "lineno", sline)
                htype = _short_expr(handler.type) if handler.type else "Exception"
                hname = f" as {handler.name}" if handler.name else ""
                hid = self._add_node("except", f"except {htype}{hname}:", hline, hline)
                self._add_edge(try_id, hid, kind="except", label="except")
                if _is_swallowed_handler(handler):
                    if try_info is None:
                        t_end = max((getattr(s, "end_lineno", sline) or sline for s in stmt.body), default=sline)
                        w_calls, h_mut = _inspect_try_body(stmt.body)
                        try_info = (t_end, w_calls, h_mut)
                    try_body_end, wrapped_calls, has_mutation = try_info
                    risk_tier, handler_label = _classify_swallowed_risk(
                        handler, wrapped_calls, has_mutation, len(stmt.body)
                    )
                    self._emit_finding(
                        "warn",
                        "SWALLOWED_EXCEPTION",
                        hline,
                        self.t["swallowed"],
                        hid,
                        extra={
                            "risk_tier": risk_tier,
                            "handler_type": handler_label,
                            "wrapped_calls": wrapped_calls,
                            "has_state_write": has_mutation,
                            "try_line": sline,
                            "try_end_line": try_body_end,
                        },
                    )
                exc_tails.extend(self._process_block(handler.body, [(hid, "normal")], depth + 1))
            all_tails = ok_tails + exc_tails
            if stmt.finalbody:
                final_start = getattr(stmt.finalbody[0], "lineno", eline)
                for exit_kind, exit_line in _finally_escaping_exits(stmt.finalbody):
                    self._emit_finding(
                        "error",
                        "FINALLY_OVERRIDES_EXIT",
                        exit_line,
                        self.t["finally_override"].format(kind=exit_kind),
                        try_id,
                        extra={"try_line": sline, "try_end_line": max(sline, final_start - 1)},
                    )
                if all_tails:
                    all_tails = self._process_block(stmt.finalbody, all_tails, depth + 1)
                else:
                    # All try/except paths exited; still render & analyze finally without reopening fallthrough.
                    self._process_block(stmt.finalbody, [(try_id, "normal")], depth + 1)
            return all_tails

        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            items = ", ".join(_short_expr(it.context_expr, 34) for it in stmt.items)
            wid = self._add_node("process", f"with {items}:", sline, sline)
            self._connect_all(incoming, wid)
            return self._process_block(stmt.body, [(wid, "normal")], depth + 1)

        if _MATCH_TYPE is not None and isinstance(stmt, _MATCH_TYPE):
            mid = self._add_node("decision", f"match {_short_expr(stmt.subject)}:", sline, sline)
            self._connect_all(incoming, mid)
            out_tails: list[tuple[str, str]] = []
            has_wildcard = False
            for case in stmt.cases:
                self.complexity += 1
                cline = getattr(case.pattern, "lineno", sline)
                pat = _short_expr(case.pattern, 36)
                if pat == "_":
                    has_wildcard = True
                cid = self._add_node("decision", f"case {pat}:", cline, cline)
                self._add_edge(mid, cid, kind="normal", label="case")
                out_tails.extend(self._process_block(case.body, [(cid, "true")], depth + 1))
            if not has_wildcard:
                out_tails.append((mid, "false"))
            return out_tails

        if isinstance(stmt, ast.Return):
            if stmt.value is None:
                self._has_none_return = True
            elif not (isinstance(stmt.value, ast.Constant) and stmt.value.value is None):
                self._has_value_return = True
            lbl = f"return {_short_expr(stmt.value)}" if stmt.value is not None else "return"
            rid = self._add_node("return", lbl, sline, eline)
            self._connect_all(incoming, rid)
            return []

        if isinstance(stmt, ast.Raise) or _is_terminal_call(stmt):
            lbl = _short_expr(stmt) if _is_terminal_call(stmt) else (f"raise {_short_expr(stmt.exc)}" if stmt.exc is not None else "raise")
            rid = self._add_node("raise", lbl, sline, eline)
            self._connect_all(incoming, rid)
            return []

        if isinstance(stmt, ast.Break):
            bid = self._add_node("process", "break", sline, eline)
            self._connect_all(incoming, bid)
            if self._loop_stack:
                self._loop_stack[-1][1].append((bid, "exit"))
            return []

        if isinstance(stmt, ast.Continue):
            cid = self._add_node("process", "continue", sline, eline)
            self._connect_all(incoming, cid)
            if self._loop_stack:
                self._add_edge(cid, self._loop_stack[-1][0], kind="loop_back", label="continue")
            return []

        nid = self._add_node("process", _short_expr(stmt), sline, eline)
        self._connect_all(incoming, nid)
        return [(nid, "normal")]


def _is_intentional_first_item_loop(stmt: ast.stmt) -> bool:
    """Allow idiomatic 1-statement ``for x in it: return x`` / ``break`` first-item extractors."""
    if not isinstance(stmt, (ast.For, ast.AsyncFor)) or len(stmt.body) != 1:
        return False
    return isinstance(stmt.body[0], (ast.Return, ast.Break, ast.Raise))


def _best_cfg_node_id(nodes: list[dict[str, Any]], line: int) -> str:
    best_id = str(nodes[0]["id"]) if nodes else "n1"
    best_span = 10**9
    for node in nodes:
        n_lo = int(node.get("line") or 0)
        n_hi = int(node.get("end_line") or n_lo)
        if n_lo <= line <= n_hi and node.get("kind") not in ("start", "end"):
            span = n_hi - n_lo
            if span <= best_span:
                best_span = span
                best_id = str(node["id"])
    return best_id


def _site_hits_iterated_param(site: LoopCallSite, callee_prof: FunctionLoopProfile) -> bool:
    if any(pos in callee_prof.iterated_param_positions for pos in site.outer_collection_positions):
        return True
    return any(kw in callee_prof.iterated_param_names for kw in site.outer_collection_keywords)


def _append_quadratic_finding(fn_dict: dict[str, Any], trap: QuadraticTrap, lang: str) -> bool:
    existing = fn_dict.setdefault("findings", [])
    if any(
        f.get("code") == "QUADRATIC_LOOP_RISK"
        and (
            (trap.callee and f.get("callee") == trap.callee)
            or (
                f.get("line") == trap.line
                and (f.get("trap_kind") == trap.trap_kind or f.get("trap_kind") != "cross_fn_linear_call")
            )
        )
        for f in existing
    ):
        return False
    eff_lang = lang if lang in TEXT else "en"
    t = TEXT[eff_lang]
    impact_t = HUMAN_IMPACT[eff_lang]
    entry: dict[str, Any] = {
        "severity": "warn",
        "code": "QUADRATIC_LOOP_RISK",
        "category": "maintainability",
        "line": trap.line,
        "message": t["quadratic_loop"].format(expr=trap.expr, hint=trap.hint),
        "human_impact": impact_t.get("QUADRATIC_LOOP_RISK", ""),
        "node_id": _best_cfg_node_id(fn_dict.get("nodes") or [], trap.line),
        "trap_kind": trap.trap_kind,
        "hint": trap.hint,
    }
    if trap.callee:
        entry["callee"] = trap.callee
    existing.append(entry)
    return True


def _collect_functions(tree: ast.Module) -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    found: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                cls_prefix = f"{prefix}.{child.name}" if prefix else child.name
                visit(child, cls_prefix)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                full = f"{prefix}.{child.name}" if prefix else child.name
                found.append((full, child))
                visit(child, full)

    visit(tree, "")
    return found


def analyze_python_source(
    source: str,
    filename: str = "<string>",
    func_name: str | None = None,
    lang: str = "en",
    *,
    _out_profiles: dict[str, FunctionLoopProfile] | None = None,
) -> dict[str, Any]:
    """Parse Python source into Visustin-style CFGs + static bug-risk findings."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(source, filename=filename)
    source_lines = source.splitlines()
    all_funcs = _collect_functions(tree)
    funcs = all_funcs

    if func_name:
        matched = [
            (n, fn) for n, fn in all_funcs
            if n == func_name or n.endswith("." + func_name) or fn.name == func_name
        ]
        if not matched:
            raise ValueError(f"Function '{func_name}' not found in {filename}")
        funcs = matched

    analyzed: list[dict[str, Any]] = []
    if funcs:
        all_profiles: dict[str, FunctionLoopProfile] = {}
        short_to_full: dict[str, list[str]] = defaultdict(list)
        for full_name, fn_node in all_funcs:
            prof = analyze_function_loops(fn_node)
            all_profiles[full_name] = prof
            short_to_full[fn_node.name].append(full_name)
            if _out_profiles is not None:
                _out_profiles[full_name] = prof

        for full_name, fn in funcs:
            end_line = getattr(fn, "end_lineno", fn.lineno) or fn.lineno
            fn_dict = _CFGBuilder(lang=lang).build_function(fn, full_name, fn.lineno, end_line)
            prof = all_profiles[full_name]
            for trap in prof.traps:
                _append_quadratic_finding(fn_dict, trap, lang)
            cls_prefix = full_name.rsplit(".", 1)[0] if "." in full_name else ""
            for site in prof.loop_calls:
                cand_names = short_to_full.get(site.callee_name) or []
                target_full = ""
                if cls_prefix and f"{cls_prefix}.{site.callee_name}" in all_profiles:
                    target_full = f"{cls_prefix}.{site.callee_name}"
                elif len(cand_names) == 1:
                    target_full = cand_names[0]
                if target_full and target_full != full_name:
                    callee_prof = all_profiles[target_full]
                    if _site_hits_iterated_param(site, callee_prof):
                        _append_quadratic_finding(
                            fn_dict,
                            QuadraticTrap(
                                line=site.line,
                                trap_kind="cross_fn_linear_call",
                                expr=site.expr,
                                hint=f"Precompute or index '{target_full}' outside the loop.",
                                callee=f"{filename}::{target_full}",
                            ),
                            lang,
                        )
            analyzed.append(fn_dict)
        # Sort genuine bug-risk candidates ahead of pure complexity/nesting hotspots
        analyzed.sort(key=lambda f: (-_bug_risk_count(f["findings"]), -len(f["findings"]), -f["complexity"], f["line"]))
    else:
        analyzed.append(_CFGBuilder(lang=lang).build_function(tree, "<module>", 1, max(1, len(source_lines))))

    return {
        "file": filename,
        "lang": lang,
        "source_lines": source_lines,
        "functions": analyzed,
    }


def analyze_python_file(file_path: str | Path, func_name: str | None = None, lang: str = "en") -> dict[str, Any]:
    """Read a Python file as text and build its CFG + static findings."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Source file not found: {file_path}")
    source = path.read_text(encoding="utf-8", errors="replace")
    return analyze_python_source(source, filename=path.as_posix(), func_name=func_name, lang=lang)


def _norm_flow_rel(raw: Any) -> str:
    rel = str(raw or "").replace("\\", "/").strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def _review_targets_fn(rev: dict[str, Any], rel: str, fn: dict[str, Any]) -> bool:
    rf = _norm_flow_rel(rev.get("file"))
    if not rf or not (rf == rel or rf.endswith("/" + rel) or rel.endswith("/" + rf)):
        return False
    target = str(rev.get("resolved_target") or rev.get("target") or "").strip()
    fn_name = str(fn["name"])
    rline = rev.get("line")
    in_span = isinstance(rline, int) and not isinstance(rline, bool) and fn["line"] <= rline <= fn["end_line"]
    if target:
        direct = target == fn_name or target.endswith("." + fn_name) or fn_name.endswith("." + target)
        cls_hit = fn_name.startswith(target + ".") and in_span
        return direct or cls_hit
    return in_span


def _fn_review_status(rel: str, fn: dict[str, Any], reviews: list[dict[str, Any]]) -> tuple[int, bool]:
    """Return ``(open_bug_or_risk_count, all_flags_verified_ok)`` for ``fn``."""
    if not reviews:
        return 0, False
    matched = [r for r in reviews if _review_targets_fn(r, rel, fn)]
    if not matched:
        return 0, False
    open_count = sum(1 for r in matched if r.get("verdict") in ("bug", "risk"))
    if open_count > 0:
        return open_count, False
    ok_revs = [r for r in matched if r.get("verdict") == "ok"]
    if not ok_revs or not fn["findings"]:
        return 0, False
    if any(not str(r.get("flag") or "").strip() for r in ok_revs):
        return 0, True
    covered_flags = {str(r.get("flag") or "").strip().upper() for r in ok_revs}
    fn_flags = {str(f["code"]).upper() for f in fn["findings"]}
    return 0, fn_flags.issubset(covered_flags)


def _compute_file_graph_metrics(
    graph_data: dict[str, Any] | None,
) -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, int]]:
    """Return ``(direct_dependents, transitive_imports, max_symbol_fan_in_by_file)``."""
    if not graph_data:
        return {}, {}, {}
    direct_dependents: dict[str, set[str]] = defaultdict(set)
    out_imports: dict[str, set[str]] = defaultdict(set)
    for edge in graph_data.get("edges") or []:
        if len(edge) >= 2 and edge[0] != edge[1]:
            src, dst = str(edge[0]), str(edge[1])
            out_imports[src].add(dst)
            direct_dependents[dst].add(src)

    trans_imports: dict[str, set[str]] = {}
    for start in list(out_imports):
        visited: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(start, 0)])
        while queue:
            cur, depth = queue.popleft()
            if depth >= 4:
                continue
            for nxt in out_imports.get(cur, ()):
                if nxt != start and nxt not in visited:
                    visited.add(nxt)
                    queue.append((nxt, depth + 1))
        trans_imports[start] = visited

    files = graph_data.get("files") or {}
    callers_by_id = graph_data.get("callers_by_id") or {}
    trunc_by_id = ((graph_data.get("truncated") or {}).get("callers_by_id")) or {}
    max_sym_fan: dict[str, int] = {}
    for rel, info in files.items():
        best = 0
        for sym in info.get("symbols") or []:
            qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else str(sym["name"])
            sid = str(sym.get("id") or f"{rel}::{qual}")
            fan = max(len(callers_by_id.get(sid) or []), int(trunc_by_id.get(sid) or 0))
            if fan > best:
                best = fan
        max_sym_fan[rel] = best
    return direct_dependents, trans_imports, max_sym_fan


_ENTRY_BASENAMES = frozenset({
    "main.py", "app.py", "cli.py", "__main__.py", "manage.py", "server.py", "wsgi.py", "asgi.py",
})


def _is_entry_file(rel: str) -> bool:
    return bool(rel) and Path(rel).name.lower() in _ENTRY_BASENAMES


def _p80(values: list[int], floor: int) -> int:
    nz = sorted(v for v in values if v > 0)
    if not nz:
        return floor
    return max(floor, nz[min(len(nz) - 1, int(0.8 * len(nz)))])


def _compute_role_thresholds(
    direct_dependents: dict[str, set[str]],
    max_sym_fan: dict[str, int],
) -> tuple[int, int]:
    file_vals = [len(deps) for deps in direct_dependents.values() if deps]
    sym_vals = list(max_sym_fan.values())
    return _p80(file_vals, 3), _p80(sym_vals, 5)


def _classify_role(
    rel: str,
    file_fan_in: int,
    sym_fan_in: int,
    hub_threshold: int,
    sym_hub_threshold: int,
) -> str:
    return classify_file_role(
        file_fan_in,
        sym_fan_in,
        is_entry=_is_entry_file(rel),
        hub_threshold=hub_threshold,
        sym_hub_threshold=sym_hub_threshold,
    )


def _entry_has_issues(e: dict[str, Any]) -> bool:
    return (e["open_review_count"] + e["bug_risk_count"] + e["flag_count"]) > 0


def _compute_fix_order_ranks(
    entries: list[dict[str, Any]],
    trans_imports: dict[str, set[str]],
) -> dict[str, int]:
    """Topological core-first fix order (flagged files first, core hubs -> services -> leaf/UI callers)."""
    by_rel = {e["file"]: e for e in entries}
    adj: dict[str, set[str]] = {e["file"]: set() for e in entries}
    in_deg: dict[str, int] = {e["file"]: 0 for e in entries}
    for caller in entries:
        c_rel = caller["file"]
        c_flagged = _entry_has_issues(caller)
        for callee_rel in trans_imports.get(c_rel, set()):
            if (
                callee_rel in by_rel
                and callee_rel != c_rel
                and _entry_has_issues(by_rel[callee_rel]) == c_flagged
                and c_rel not in trans_imports.get(callee_rel, set())
                and c_rel not in adj[callee_rel]
            ):
                adj[callee_rel].add(c_rel)
                in_deg[c_rel] += 1

    def prio(rel: str) -> tuple[int, int, int, int, int, str]:
        e = by_rel[rel]
        return (
            0 if _entry_has_issues(e) else 1,
            _ROLE_ORDER.get(e["role"], 1),
            -max(e["file_fan_in"], e["symbol_fan_in"]),
            -e["bug_risk_count"],
            -e["flag_count"],
            rel,
        )

    heap = [(prio(rel), rel) for rel, deg in in_deg.items() if deg == 0]
    heapq.heapify(heap)
    ordered: list[str] = []
    while heap:
        _, cur = heapq.heappop(heap)
        ordered.append(cur)
        for nxt in sorted(adj.get(cur, ())):
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                heapq.heappush(heap, (prio(nxt), nxt))
    if len(ordered) < len(entries):
        remaining = sorted((e["file"] for e in entries if e["file"] not in set(ordered)), key=prio)
        ordered.extend(remaining)
    return {rel: idx for idx, rel in enumerate(ordered, 1)}


def _build_file_queue_and_functions(
    by_file: dict[str, list[dict[str, Any]]],
    fn_total_by_file: dict[str, int],
    max_items: int,
    sort_key: Any,
    graph_data: dict[str, Any] | None,
    *,
    precomputed_metrics: tuple[dict[str, set[str]], dict[str, set[str]], dict[str, int]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if max_items <= 0 or not by_file:
        return [], []
    direct_dependents, trans_imports, max_sym_fan = (
        precomputed_metrics if precomputed_metrics is not None else _compute_file_graph_metrics(graph_data)
    )
    hub_t, sym_hub_t = _compute_role_thresholds(direct_dependents, max_sym_fan)

    # Single-file projects preserve exact max_functions slicing for backward compatibility
    if len(by_file) == 1:
        only_rel, fns = next(iter(by_file.items()))
        active_fns = [f for f in fns if not f.get("verified_ok")] or fns
        active_fns.sort(key=sort_key)
        shown = active_fns[:max_items]
        f_fan = len(direct_dependents.get(only_rel, set()))
        s_fan = max_sym_fan.get(only_rel, 0)
        flag_cnt = sum(len(f["findings"]) for f in shown)
        bug_cnt = sum(_bug_risk_count(f["findings"]) for f in shown)
        queue_item = {
            "file": only_rel,
            "fn_count": fn_total_by_file.get(only_rel, len(fns)),
            "shown_fn_count": len(shown),
            "flag_count": flag_cnt,
            "bug_risk_count": bug_cnt,
            "open_review_count": sum(int(f.get("open_reviews") or 0) for f in shown),
            "role": _classify_role(only_rel, f_fan, s_fan, hub_t, sym_hub_t),
            "file_fan_in": f_fan,
            "symbol_fan_in": s_fan,
            "fix_rank": 1,
            "flag_rank": 1,
            "core_deps": [],
            "dependents_sample": sorted(direct_dependents.get(only_rel, set()))[:5],
            "function_indices": list(range(len(shown))),
        }
        return shown, [queue_item]

    file_candidates: list[dict[str, Any]] = []
    for rel, fns in by_file.items():
        unverified_flagged = [f for f in fns if (f["findings"] or f.get("open_reviews")) and not f.get("verified_ok")]
        verified_ok_fns = [f for f in fns if f.get("verified_ok")]
        unverified_flagged.sort(key=sort_key)
        has_active = bool(unverified_flagged)
        resolved_ok = (not has_active) and bool(verified_ok_fns)
        if has_active:
            chosen_fns = unverified_flagged[:MAX_FUNCTIONS_PER_QUEUED_FILE]
        else:
            fallback_fns = sorted([f for f in fns if not f.get("verified_ok")] or fns, key=sort_key)
            chosen_fns = fallback_fns[:1]
        open_revs = sum(int(f.get("open_reviews") or 0) for f in unverified_flagged)
        bug_cnt = sum(_bug_risk_count(f["findings"]) for f in unverified_flagged)
        flag_cnt = sum(len(f["findings"]) for f in unverified_flagged)
        max_cc = max((f["complexity"] for f in chosen_fns), default=1)
        f_fan = len(direct_dependents.get(rel, set()))
        s_fan = max_sym_fan.get(rel, 0)
        file_candidates.append({
            "file": rel,
            "has_active": has_active,
            "resolved_ok": resolved_ok,
            "fn_count": fn_total_by_file.get(rel, len(fns)),
            "flag_count": flag_cnt,
            "bug_risk_count": bug_cnt,
            "open_review_count": open_revs,
            "max_cc": max_cc,
            "role": _classify_role(rel, f_fan, s_fan, hub_t, sym_hub_t),
            "file_fan_in": f_fan,
            "symbol_fan_in": s_fan,
            "_chosen_fns": chosen_fns,
        })

    # Files whose flagged functions are all verified "ok" drop out of the active queue so unverified files advance
    unresolved_pool = [c for c in file_candidates if not c["resolved_ok"]]
    pool = unresolved_pool if unresolved_pool else file_candidates
    pool.sort(key=lambda c: (
        -int(c["has_active"]),
        -c["open_review_count"],
        -c["bug_risk_count"],
        -c["flag_count"],
        -c["max_cc"],
        c["file"],
    ))
    top_files = pool[:max_items]
    for rank_idx, entry in enumerate(top_files, 1):
        entry["flag_rank"] = rank_idx

    fix_ranks = _compute_fix_order_ranks(top_files, trans_imports)
    for entry in top_files:
        entry["fix_rank"] = fix_ranks[entry["file"]]

    active_flagged_set = {e["file"] for e in top_files if e["flag_count"] > 0 or e["open_review_count"] > 0}
    top_files.sort(key=lambda e: e["fix_rank"])

    shown_functions: list[dict[str, Any]] = []
    file_queue: list[dict[str, Any]] = []
    for entry in top_files:
        rel = entry["file"]
        chosen = entry.pop("_chosen_fns")
        entry.pop("has_active", None)
        entry.pop("resolved_ok", None)
        indices: list[int] = []
        for fn in chosen:
            indices.append(len(shown_functions))
            shown_functions.append(fn)
        upstream_flagged = sorted(
            (dep for dep in trans_imports.get(rel, set()) if dep in active_flagged_set and dep != rel),
            key=lambda d: fix_ranks.get(d, 999),
        )
        file_queue.append({
            **entry,
            "shown_fn_count": len(indices),
            "core_deps": upstream_flagged[:6],
            "dependents_sample": sorted(direct_dependents.get(rel, set()))[:5],
            "function_indices": indices,
        })
    return shown_functions, file_queue


def _parse_project_py_files(
    root: Path,
    rel_files: list[str],
    lang: str,
) -> tuple[list[tuple[str, list[str], list[dict[str, Any]]]], dict[str, FunctionLoopProfile], dict[str, dict[str, Any]]]:
    parsed_files: list[tuple[str, list[str], list[dict[str, Any]]]] = []
    profiles_by_sid: dict[str, FunctionLoopProfile] = {}
    fn_by_sid: dict[str, dict[str, Any]] = {}
    for rel in rel_files:
        if not rel.lower().endswith((".py", ".pyw")):
            continue
        file_profiles: dict[str, FunctionLoopProfile] = {}
        try:
            source = (root / rel).read_text(encoding="utf-8", errors="ignore")
            data = analyze_python_source(source, filename=rel, lang=lang, _out_profiles=file_profiles)
        except (OSError, SyntaxError, RecursionError, ValueError):
            continue
        parsed_files.append((rel, data["source_lines"], data["functions"]))
        for fn in data["functions"]:
            sid = f"{rel}::{fn['name']}"
            fn_by_sid[sid] = fn
            if fn["name"] in file_profiles:
                profiles_by_sid[sid] = file_profiles[fn["name"]]
    return parsed_files, profiles_by_sid, fn_by_sid


def _propagate_callee_quadratic_edges(
    callee_sid: str,
    callee_prof: FunctionLoopProfile,
    c_edges: list[Any],
    profiles_by_sid: dict[str, FunctionLoopProfile],
    fn_by_sid: dict[str, dict[str, Any]],
    lang: str,
) -> None:
    callee_file = callee_sid.split("::", 1)[0]
    for c_edge in c_edges:
        if not isinstance(c_edge, dict) or c_edge.get("confidence") == "ambiguous":
            continue
        c_file = str(c_edge.get("file") or "")
        c_name = str(c_edge.get("caller") or "")
        c_line = int(c_edge.get("line") or 0)
        if not c_file or not c_name or c_file == callee_file:
            continue
        caller_sid = f"{c_file}::{c_name}"
        caller_prof = profiles_by_sid.get(caller_sid)
        caller_fn = fn_by_sid.get(caller_sid)
        if caller_prof is None or caller_fn is None:
            continue
        for site in caller_prof.loop_calls:
            if site.line == c_line and _site_hits_iterated_param(site, callee_prof):
                _append_quadratic_finding(
                    caller_fn,
                    QuadraticTrap(
                        line=site.line,
                        trap_kind="cross_fn_linear_call",
                        expr=site.expr,
                        hint=f"Precompute or index '{callee_sid}' outside the loop.",
                        callee=callee_sid,
                    ),
                    lang,
                )


def _propagate_cross_file_quadratic_calls(
    profiles_by_sid: dict[str, FunctionLoopProfile],
    fn_by_sid: dict[str, dict[str, Any]],
    callers_by_id: dict[str, Any],
    lang: str,
) -> None:
    if not callers_by_id:
        return
    for callee_sid, callee_prof in profiles_by_sid.items():
        if callee_prof.iterated_param_positions or callee_prof.iterated_param_names:
            c_edges = callers_by_id.get(callee_sid) or []
            if c_edges:
                _propagate_callee_quadratic_edges(callee_sid, callee_prof, c_edges, profiles_by_sid, fn_by_sid, lang)


def _lookup_fn_callers(
    sid: str,
    fn_name: str,
    callers_by_id: dict[str, Any],
    callers_by_name: dict[str, Any],
    has_id_index: bool,
) -> list[Any]:
    if "." in fn_name:
        return callers_by_id.get(sid) or ([] if has_id_index else (callers_by_name.get(fn_name) or []))
    return callers_by_id.get(sid) or callers_by_name.get(fn_name) or []


def _build_finding_record(f: dict[str, Any], fn: dict[str, Any], rel: str, sid: str) -> dict[str, Any]:
    code = f["code"]
    rec: dict[str, Any] = {
        "severity": f["severity"],
        "code": code,
        "category": f.get("category") or ("maintainability" if code in MAINTAINABILITY_CODES else "bug_risk"),
        "file": rel,
        "line": f["line"],
        "function": fn["name"],
        "symbol_id": sid,
        "fn_line": fn["line"],
        "fn_end": fn["end_line"],
        "fn_loc": fn["loc"],
        "complexity": fn["complexity"],
        "max_depth": fn["max_depth"],
        "cc_x_depth": fn["cc_x_depth"],
        "refactor_tier": fn["refactor_tier"],
        "human_impact": f.get("human_impact", ""),
    }
    if "try_line" in f:
        rec["try_line"] = int(f.get("try_line") or fn["line"])
        rec["try_end_line"] = int(f.get("try_end_line") or f["line"])
    if code == "SWALLOWED_EXCEPTION":
        rec["risk_tier"] = f.get("risk_tier", "medium")
        rec["handler_type"] = f.get("handler_type", "Exception")
        rec["wrapped_calls"] = list(f.get("wrapped_calls") or [])
        rec["has_state_write"] = bool(f.get("has_state_write"))
    elif code == "QUADRATIC_LOOP_RISK":
        for key in ("trap_kind", "hint", "callee"):
            if f.get(key):
                rec[key] = str(f[key])
    return rec


def analyze_project(
    root: Path,
    rel_files: list[str],
    max_functions: int = 20,
    lang: str = "en",
    *,
    reviews: list[dict[str, Any]] | None = None,
    graph_data: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Scan Python files once and return ``(hotspots, findings)``.

    * ``hotspots`` - unique file-based Top-``max_functions`` remediation queue (with per-file flagged functions,
      full CFGs, ``hub``/``service``/``leaf`` role badges, and dependency fix order), plus ``total_functions`` /
      ``flagged_functions`` counters. Functions whose flags are all verified ``"ok"`` in ``reviews`` drop out of
      the active queue so the next riskiest files advance automatically.
    * ``findings`` - a compact record for **every** static flag in the project (no code, no CFG), used for
      ``static_findings.md``. Nothing is dropped just because the Flow Map shows only the top N.
    """
    title = "Proje Risk Odakları" if lang == "tr" else "Project Hotspots"
    max_functions = max(0, max_functions)
    rev_list = list(reviews or [])

    def sort_key(f: dict[str, Any]) -> tuple[int, int, int, int, int, str, int]:
        return (
            -int(f.get("open_reviews") or 0),
            -_bug_risk_count(f["findings"]),
            -len(f["findings"]),
            -f["complexity"],
            -f["max_depth"],
            f["file"],
            f["line"],
        )

    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    fn_total_by_file: dict[str, int] = defaultdict(int)
    findings: list[dict[str, Any]] = []
    all_refactor_candidates: list[dict[str, Any]] = []
    total_functions = flagged_functions = 0
    graph_metrics = _compute_file_graph_metrics(graph_data)
    direct_deps, _, max_sym_fan_map = graph_metrics
    hub_t, sym_hub_t = _compute_role_thresholds(direct_deps, max_sym_fan_map)
    has_id_index = bool(graph_data and ("callers_by_id" in graph_data))
    callers_by_id = (graph_data or {}).get("callers_by_id") or {}
    callers_by_name = (graph_data or {}).get("callers") or {}

    parsed_files, profiles_by_sid, fn_by_sid = _parse_project_py_files(root, rel_files, lang)
    _propagate_cross_file_quadratic_calls(profiles_by_sid, fn_by_sid, callers_by_id, lang)

    for rel, src_lines, fn_list in parsed_files:
        f_fan = len(direct_deps.get(rel, set()))
        f_role = _classify_role(rel, f_fan, max_sym_fan_map.get(rel, 0), hub_t, sym_hub_t)
        for fn in fn_list:
            if fn["name"] == "<module>" and not fn["findings"] and fn["complexity"] <= 1:
                continue
            total_functions += 1
            fn_total_by_file[rel] += 1
            sid = f"{rel}::{fn['name']}"
            raw_callers = _lookup_fn_callers(sid, fn["name"], callers_by_id, callers_by_name, has_id_index)
            sym_fan = len(raw_callers)
            if fn["findings"]:
                flagged_functions += 1
                for f in fn["findings"]:
                    findings.append(_build_finding_record(f, fn, rel, sid))
            if fn["refactor_tier"] and fn["name"] != "<module>":
                all_refactor_candidates.append({
                    "file": rel,
                    "name": fn["name"],
                    "line": fn["line"],
                    "loc": fn["loc"],
                    "complexity": fn["complexity"],
                    "max_depth": fn["max_depth"],
                    "cc_x_depth": fn["cc_x_depth"],
                    "tier": fn["refactor_tier"],
                    "role": f_role,
                    "_fan": max(f_fan, sym_fan),
                })
            open_revs, verified_ok = _fn_review_status(rel, fn, rev_list)
            fn["file"] = rel
            fn["open_reviews"] = open_revs
            fn["verified_ok"] = verified_ok
            fn["callers_sample"] = [
                f"{c.get('file', '')}:{c.get('line', '')} ({c.get('caller', '<module>')})"
                for c in raw_callers[:5]
                if isinstance(c, dict) and c.get("file")
            ]
            fn["symbol_fan_in"] = sym_fan
            fn["code_slice"] = src_lines[max(0, fn["line"] - 1): fn["end_line"]]
            by_file[rel].append(fn)

    all_refactor_candidates.sort(key=lambda c: (
        _TIER_ORDER.get(c["tier"], 9),
        _ROLE_ORDER.get(c["role"], 1),
        -c["cc_x_depth"],
        -c["loc"],
        -c["_fan"],
        c["file"],
        c["line"],
    ))
    for c in all_refactor_candidates:
        c.pop("_fan", None)
    refactor_summary = build_refactor_summary(all_refactor_candidates)
    shown, file_queue = _build_file_queue_and_functions(
        by_file, fn_total_by_file, max_functions, sort_key, graph_data, precomputed_metrics=graph_metrics
    )
    # Strip repeated per-finding prose from multi-file embedded HTML payload (flow_template I18N maps by code)
    for sfn in shown:
        for sf in sfn.get("findings") or []:
            sf.pop("human_impact", None)
    bug_risk_total = sum(1 for f in findings if f["code"] not in MAINTAINABILITY_CODES)
    hotspots = {
        "file": title,
        "lang": lang,
        "multi_file": True,
        "source_lines": [],
        "functions": shown,
        "file_queue": file_queue,
        "queued_files": len(file_queue),
        "max_queue_files": max_functions,
        "total_files": len(by_file),
        "total_functions": total_functions,
        "flagged_functions": flagged_functions,
        "bug_risk_findings": bug_risk_total,
        "maintainability_findings": len(findings) - bug_risk_total,
        "refactor_summary": refactor_summary,
        "refactor_candidates": all_refactor_candidates[:MAX_EMBEDDED_REFACTOR_CANDIDATES],
    }
    return hotspots, findings
