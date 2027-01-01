"""Conservative static loop-bottleneck & cross-function quadratic-call analyzer for Python."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

_NESTED_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
_LIST_BUILDERS = frozenset({"list", "sorted"})
_FAST_LOOKUP_BUILDERS = frozenset({
    "set", "frozenset", "dict", "defaultdict", "Counter", "deque", "OrderedDict",
})
_IGNORED_CALLEES = _LIST_BUILDERS | _FAST_LOOKUP_BUILDERS | frozenset({"len", "range", "enumerate", "zip"})
_LIST_MUTATORS = frozenset({"append", "extend", "insert"})
_FAST_MUTATORS = frozenset({"add", "discard", "popleft", "appendleft"})
_SPLIT_METHODS = frozenset({"split", "rsplit", "splitlines"})
_LINEAR_LIST_METHODS = frozenset({"index", "remove"})
_FAST_ANN_PREFIXES = ("set", "frozenset", "dict", "mapping", "mutablemapping", "deque", "counter", "defaultdict")


@dataclass(frozen=True)
class LoopCallSite:
    """A call expression inside an active loop passing one or more outer collections."""

    line: int
    callee_name: str
    expr: str
    outer_collection_positions: tuple[int, ...] = ()
    outer_collection_keywords: tuple[str, ...] = ()


@dataclass(frozen=True)
class QuadraticTrap:
    """A proven linear-per-iteration operation inside an unbounded loop."""

    line: int
    trap_kind: str
    expr: str
    hint: str
    callee: str = ""


@dataclass
class FunctionLoopProfile:
    """Per-function summary of local quadratic traps and parameter iteration contracts."""

    param_names: tuple[str, ...] = ()
    iterated_param_positions: frozenset[int] = frozenset()
    iterated_param_names: frozenset[str] = frozenset()
    traps: list[QuadraticTrap] = field(default_factory=list)
    loop_calls: list[LoopCallSite] = field(default_factory=list)


def _short_ast(node: ast.AST, limit: int = 48) -> str:
    try:
        text = ast.unparse(node)
    except Exception:  # noqa: BLE001
        text = node.__class__.__name__
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _call_name(call: ast.Call) -> str:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return ""


def _iter_local_nodes(root: ast.AST) -> list[ast.AST]:
    """Collect AST descendants of ``root`` without descending into nested defs/classes/lambdas."""
    out: list[ast.AST] = []
    stack = list(ast.iter_child_nodes(root))
    while stack:
        cur = stack.pop()
        out.append(cur)
        if not isinstance(cur, _NESTED_SCOPES):
            stack.extend(reversed(list(ast.iter_child_nodes(cur))))
    return out


def _target_names(target: ast.AST) -> set[str]:
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        names: set[str] = set()
        for elt in target.elts:
            names.update(_target_names(elt))
        return names
    if isinstance(target, ast.Starred):
        return _target_names(target.value)
    return set()


def _is_int_zero(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and type(node.value) is int and node.value == 0


def _is_const_step(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float) and node.value != 0:
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return _is_const_step(node.operand)
    return False


def _annotation_kind(ann: ast.AST | None) -> str:
    if ann is None:
        return ""
    try:
        raw = ast.unparse(ann).strip().lower()
    except Exception:  # noqa: BLE001
        return ""
    for prefix in ("typing.", "collections.abc.", "collections."):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
    if raw == "list" or raw.startswith(("list[", "mutablesequence")):
        return "dyn_list"
    if raw.startswith(_FAST_ANN_PREFIXES):
        return "fast_lookup"
    return ""


def _assigned_targets(node: ast.AST) -> set[str]:
    if isinstance(node, ast.Assign):
        names: set[str] = set()
        for t in node.targets:
            names.update(_target_names(t))
        return names
    if isinstance(node, ast.AnnAssign) and node.value is not None:
        return _target_names(node.target)
    if isinstance(node, (ast.For, ast.AsyncFor)):
        return _target_names(node.target)
    return set()


def _collect_inner_pointer_candidates(inner_while: ast.While) -> set[str]:
    advanced: set[str] = set()
    reassigned: set[str] = set()
    for node in _iter_local_nodes(inner_while):
        if node is inner_while.test:
            continue
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            bucket = advanced if (isinstance(node.op, (ast.Add, ast.Sub)) and _is_const_step(node.value)) else reassigned
            bucket.add(node.target.id)
        else:
            reassigned.update(_assigned_targets(node))
    return advanced - reassigned


def is_amortized_two_pointer_while(outer_body: list[ast.stmt], inner_while: ast.While) -> bool:
    """Return True when ``inner_while`` monotonically advances a pointer not reset in ``outer_body``."""
    candidates = _collect_inner_pointer_candidates(inner_while)
    if not candidates:
        return False
    reset_in_outer: set[str] = set()
    stack: list[ast.AST] = [s for s in outer_body if s is not inner_while]
    while stack:
        cur = stack.pop()
        if cur is inner_while or isinstance(cur, _NESTED_SCOPES):
            continue
        reset_in_outer.update(_assigned_targets(cur))
        if (
            isinstance(cur, ast.AugAssign)
            and isinstance(cur.target, ast.Name)
            and not (isinstance(cur.op, (ast.Add, ast.Sub)) and _is_const_step(cur.value))
        ):
            reset_in_outer.add(cur.target.id)
        stack.extend(ast.iter_child_nodes(cur))
    return bool(candidates - reset_in_outer)


def _is_small_const_arg(call: ast.Call) -> bool:
    return bool(call.args and isinstance(call.args[0], (ast.List, ast.Tuple, ast.Set)) and len(call.args[0].elts) <= 8)


def _is_dynamic_list_expr(expr: ast.AST, env: dict[str, str]) -> bool:
    if isinstance(expr, ast.Name):
        return env.get(expr.id) == "dyn_list"
    if isinstance(expr, ast.ListComp):
        return True
    if isinstance(expr, ast.List):
        return any(isinstance(e, ast.Starred) and _is_dynamic_list_expr(e.value, env) for e in expr.elts)
    if isinstance(expr, ast.Call):
        if isinstance(expr.func, ast.Name) and expr.func.id in _LIST_BUILDERS:
            return not _is_small_const_arg(expr)
        return isinstance(expr.func, ast.Attribute) and expr.func.attr in _SPLIT_METHODS
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        return _is_dynamic_list_expr(expr.left, env) or _is_dynamic_list_expr(expr.right, env)
    return False


class _LoopAnalyzer:
    def __init__(self, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.fn = fn
        self.env: dict[str, str] = {}
        self.mutated_as_list: set[str] = set()
        self.mutated_as_fast: set[str] = set()
        self.iterated_names: set[str] = set()
        self.traps: list[QuadraticTrap] = []
        self.loop_calls: list[LoopCallSite] = []
        self._seen_traps: set[tuple[int, str, str]] = set()
        self._loop_stack: list[tuple[int, list[ast.stmt], set[str]]] = []

        raw_params = list(fn.args.posonlyargs) + list(fn.args.args) + list(fn.args.kwonlyargs)
        self.param_names = tuple(p.arg for p in raw_params if p.arg not in ("self", "cls"))
        self._prescan(raw_params)

    def _record_node_prescan(self, node: ast.AST) -> None:
        if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and isinstance(node.iter, ast.Name):
            self.iterated_names.add(node.iter.id)
            return
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            return
        if not isinstance(node.func.value, ast.Name):
            return
        vname = node.func.value.id
        if node.func.attr in _LIST_MUTATORS:
            self.mutated_as_list.add(vname)
        elif node.func.attr in _FAST_MUTATORS:
            self.mutated_as_fast.add(vname)

    def _prescan(self, raw_params: list[ast.arg]) -> None:
        for p in raw_params:
            kind = _annotation_kind(p.annotation)
            if kind:
                self.env[p.arg] = kind
        for node in _iter_local_nodes(self.fn):
            self._record_node_prescan(node)
        for vname in self.mutated_as_list - self.mutated_as_fast:
            self.env.setdefault(vname, "dyn_list")
        for vname in self.mutated_as_fast - self.mutated_as_list:
            self.env[vname] = "fast_lookup"

    def _classify_call_value(self, value: ast.Call) -> str:
        cname = _call_name(value)
        if cname in _FAST_LOOKUP_BUILDERS:
            return "fast_lookup"
        if isinstance(value.func, ast.Name) and value.func.id in _LIST_BUILDERS:
            return "dyn_list"
        if isinstance(value.func, ast.Attribute) and value.func.attr in _SPLIT_METHODS:
            return "dyn_list"
        return ""

    def _classify_assigned_expr(self, target_name: str, value: ast.AST, ann: ast.AST | None = None) -> str:
        ann_kind = _annotation_kind(ann)
        if ann_kind == "fast_lookup" or isinstance(value, (ast.Set, ast.Dict, ast.SetComp, ast.DictComp)):
            return "fast_lookup"
        if isinstance(value, ast.Call):
            call_kind = self._classify_call_value(value)
            if call_kind:
                return call_kind
        if isinstance(value, ast.ListComp):
            return "dyn_list"
        if isinstance(value, ast.List):
            has_dyn_star = any(isinstance(e, ast.Starred) and _is_dynamic_list_expr(e.value, self.env) for e in value.elts)
            return "dyn_list" if (target_name in self.mutated_as_list or ann_kind == "dyn_list" or has_dyn_star) else "const_seq"
        if isinstance(value, ast.Tuple):
            return "const_seq"
        if ann_kind == "dyn_list" or (target_name in self.mutated_as_list and target_name not in self.mutated_as_fast):
            return "dyn_list"
        return ""

    def _emit_trap(self, line: int, trap_kind: str, key_token: str, expr: str, hint: str) -> None:
        loop_anchor = self._loop_stack[-1][0] if self._loop_stack else line
        dedup_key = (loop_anchor, trap_kind, key_token)
        if dedup_key not in self._seen_traps:
            self._seen_traps.add(dedup_key)
            self.traps.append(QuadraticTrap(line=line, trap_kind=trap_kind, expr=expr, hint=hint))

    def _active_loop_targets(self) -> set[str]:
        targets: set[str] = set()
        for _, _, tset in self._loop_stack:
            targets.update(tset)
        return targets

    def _is_outer_collection_name(self, name: str) -> bool:
        if name in self._active_loop_targets():
            return False
        if self.env.get(name) == "dyn_list":
            return True
        return name in self.param_names and name in self.iterated_names and self.env.get(name) != "fast_lookup"

    def run(self) -> FunctionLoopProfile:
        self._visit_stmts(self.fn.body)
        iter_pos = frozenset(i for i, p in enumerate(self.param_names) if p in self.iterated_names)
        iter_names = frozenset(p for p in self.param_names if p in self.iterated_names)
        return FunctionLoopProfile(
            param_names=self.param_names,
            iterated_param_positions=iter_pos,
            iterated_param_names=iter_names,
            traps=self.traps,
            loop_calls=self.loop_calls,
        )

    def _visit_stmts(self, stmts: list[ast.stmt]) -> None:
        for stmt in stmts:
            self._visit_stmt(stmt)

    def _loop_reassigned_names(self, body: list[ast.stmt]) -> set[str]:
        all_assigned = {n for node in _iter_local_nodes(ast.Module(body=body, type_ignores=[])) for n in _assigned_targets(node)}
        return all_assigned - self.mutated_as_list

    def _visit_for(self, stmt: ast.For | ast.AsyncFor) -> None:
        self._visit_expr(stmt.iter)
        t_names = _target_names(stmt.target) | self._loop_reassigned_names(stmt.body)
        for tn in _target_names(stmt.target):
            self.env.pop(tn, None)
        self._loop_stack.append((getattr(stmt, "lineno", 1), stmt.body, t_names))
        self._visit_stmts(stmt.body)
        self._loop_stack.pop()
        self._visit_stmts(stmt.orelse)

    def _visit_while(self, stmt: ast.While) -> None:
        amortized = bool(self._loop_stack) and is_amortized_two_pointer_while(self._loop_stack[-1][1], stmt)
        if not amortized:
            self._loop_stack.append((getattr(stmt, "lineno", 1), stmt.body, self._loop_reassigned_names(stmt.body)))
        self._visit_expr(stmt.test)
        self._visit_stmts(stmt.body)
        if not amortized:
            self._loop_stack.pop()
        self._visit_stmts(stmt.orelse)

    def _visit_if(self, stmt: ast.If) -> None:
        self._visit_expr(stmt.test)
        saved = dict(self.env)
        self._visit_stmts(stmt.body)
        body_env = dict(self.env)
        self.env = saved
        self._visit_stmts(stmt.orelse)
        for k, v in body_env.items():
            if self.env.get(k) != v and "dyn_list" in (v, self.env.get(k)):
                self.env[k] = "dyn_list"

    def _visit_assign(self, stmt: ast.Assign) -> None:
        self._visit_expr(stmt.value)
        for t in stmt.targets:
            if isinstance(t, ast.Name):
                kind = self._classify_assigned_expr(t.id, stmt.value)
                if kind:
                    self.env[t.id] = kind
                elif t.id not in self.mutated_as_list:
                    self.env.pop(t.id, None)

    def _visit_ann_assign(self, stmt: ast.AnnAssign) -> None:
        if stmt.value is not None:
            self._visit_expr(stmt.value)
            if isinstance(stmt.target, ast.Name):
                kind = self._classify_assigned_expr(stmt.target.id, stmt.value, stmt.annotation)
                if kind:
                    self.env[stmt.target.id] = kind
            return
        if isinstance(stmt.target, ast.Name):
            ak = _annotation_kind(stmt.annotation)
            if ak:
                self.env[stmt.target.id] = ak

    def _visit_compound_block(self, stmt: ast.stmt) -> bool:
        if isinstance(stmt, (ast.With, ast.AsyncWith)):
            for item in stmt.items:
                self._visit_expr(item.context_expr)
            self._visit_stmts(stmt.body)
            return True
        if isinstance(stmt, ast.Try) or stmt.__class__.__name__ == "TryStar":
            self._visit_stmts(stmt.body)
            for handler in getattr(stmt, "handlers", ()):
                self._visit_stmts(handler.body)
            self._visit_stmts(getattr(stmt, "orelse", ()))
            self._visit_stmts(getattr(stmt, "finalbody", ()))
            return True
        if stmt.__class__.__name__ == "Match":
            self._visit_expr(getattr(stmt, "subject", None))
            for case in getattr(stmt, "cases", ()):
                self._visit_expr(getattr(case, "guard", None))
                self._visit_stmts(getattr(case, "body", ()))
            return True
        return False

    def _visit_stmt(self, stmt: ast.stmt) -> None:
        if isinstance(stmt, _NESTED_SCOPES):
            return
        handler = _STMT_HANDLERS.get(type(stmt))
        if handler is not None:
            handler(self, stmt)
            return
        if not self._visit_compound_block(stmt):
            for child in ast.iter_child_nodes(stmt):
                if isinstance(child, ast.expr):
                    self._visit_expr(child)

    def _visit_comprehension(self, comp: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp) -> None:
        pushed = 0
        for gen in comp.generators:
            self._visit_expr(gen.iter)
            self._loop_stack.append((getattr(comp, "lineno", 1), [], _target_names(gen.target)))
            pushed += 1
            for cond in gen.ifs:
                self._visit_expr(cond)
        if isinstance(comp, ast.DictComp):
            self._visit_expr(comp.key)
            self._visit_expr(comp.value)
        else:
            self._visit_expr(comp.elt)
        for _ in range(pushed):
            self._loop_stack.pop()

    def _check_compare_in_loop(self, expr: ast.Compare, line: int) -> None:
        for op, comp in zip(expr.ops, expr.comparators):
            if isinstance(op, (ast.In, ast.NotIn)) and _is_dynamic_list_expr(comp, self.env):
                key_tok = comp.id if isinstance(comp, ast.Name) else _short_ast(comp, 24)
                growing = isinstance(comp, ast.Name) and comp.id in self.mutated_as_list
                hint = (
                    f"Track seen items in a companion set instead of scanning growing list '{comp.id}'."
                    if growing and isinstance(comp, ast.Name)
                    else "Convert list to set/dict outside the loop for O(1) membership lookup."
                )
                self._emit_trap(line, "list_membership", key_tok, _short_ast(expr), hint)

    def _visit_expr(self, expr: ast.AST | None) -> None:
        if expr is None or isinstance(expr, _NESTED_SCOPES):
            return
        if isinstance(expr, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            self._visit_comprehension(expr)
            return
        if self._loop_stack:
            line = getattr(expr, "lineno", 1)
            if isinstance(expr, ast.Compare):
                self._check_compare_in_loop(expr, line)
            elif isinstance(expr, ast.Call):
                self._check_loop_call(expr, line)
        for child in ast.iter_child_nodes(expr):
            if isinstance(child, ast.expr):
                self._visit_expr(child)

    def _check_attr_loop_call(self, call: ast.Call, func: ast.Attribute, line: int) -> None:
        attr = func.attr
        recv = func.value
        recv_name = recv.id if isinstance(recv, ast.Name) else ""
        recv_kind = self.env.get(recv_name, "") if recv_name else ""
        key_tok = recv_name or _short_ast(recv, 20)

        if attr in ("pop", "insert") and not call.keywords and recv_kind != "fast_lookup":
            expected_arity = 1 if attr == "pop" else 2
            if len(call.args) == expected_arity and _is_int_zero(call.args[0]):
                hint = (
                    "Use collections.deque.popleft() instead of list.pop(0) inside a loop."
                    if attr == "pop"
                    else "Use collections.deque.appendleft() or reverse once after the loop instead of list.insert(0, ...)."
                )
                self._emit_trap(line, "front_pop_insert", key_tok, _short_ast(call), hint)
                return

        if attr in _LINEAR_LIST_METHODS and _is_dynamic_list_expr(recv, self.env):
            self._emit_trap(
                line,
                "list_linear_method",
                f"{recv_name}.{attr}",
                _short_ast(call),
                f"Avoid list.{attr}() inside a loop; index with a dict/set outside the loop.",
            )
        elif attr == "sort" and _is_dynamic_list_expr(recv, self.env) and recv_name not in self._active_loop_targets():
            self._emit_trap(
                line,
                "loop_sort",
                key_tok,
                _short_ast(call),
                "Hoist list.sort() outside the loop or maintain order with heapq/bisect.",
            )

    def _record_cross_call_candidate(self, call: ast.Call, line: int) -> None:
        callee_name = _call_name(call)
        if not callee_name or callee_name in _IGNORED_CALLEES:
            return
        pos_hits = tuple(
            idx for idx, arg in enumerate(call.args)
            if isinstance(arg, ast.Name) and self._is_outer_collection_name(arg.id)
        )
        kw_hits = tuple(
            kw.arg for kw in call.keywords
            if kw.arg and isinstance(kw.value, ast.Name) and self._is_outer_collection_name(kw.value.id)
        )
        if pos_hits or kw_hits:
            self.loop_calls.append(
                LoopCallSite(
                    line=line,
                    callee_name=callee_name,
                    expr=_short_ast(call),
                    outer_collection_positions=pos_hits,
                    outer_collection_keywords=kw_hits,
                )
            )

    def _check_loop_call(self, call: ast.Call, line: int) -> None:
        if isinstance(call.func, ast.Attribute):
            self._check_attr_loop_call(call, call.func, line)
        elif isinstance(call.func, ast.Name) and call.func.id == "sorted" and call.args:
            first_arg = call.args[0]
            if _is_dynamic_list_expr(first_arg, self.env) and not (
                isinstance(first_arg, ast.Name) and first_arg.id in self._active_loop_targets()
            ):
                key_tok = first_arg.id if isinstance(first_arg, ast.Name) else _short_ast(first_arg, 20)
                self._emit_trap(
                    line,
                    "loop_sort",
                    key_tok,
                    _short_ast(call),
                    "Hoist sorted() outside the loop or maintain order incrementally.",
                )
        self._record_cross_call_candidate(call, line)


_STMT_HANDLERS = {
    ast.For: _LoopAnalyzer._visit_for,
    ast.AsyncFor: _LoopAnalyzer._visit_for,
    ast.While: _LoopAnalyzer._visit_while,
    ast.If: _LoopAnalyzer._visit_if,
    ast.Assign: _LoopAnalyzer._visit_assign,
    ast.AnnAssign: _LoopAnalyzer._visit_ann_assign,
}


def analyze_function_loops(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> FunctionLoopProfile:
    """Analyze a single Python function AST for deterministic quadratic loop bottlenecks."""
    return _LoopAnalyzer(fn).run()
