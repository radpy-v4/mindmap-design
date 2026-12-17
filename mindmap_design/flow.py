"""Visustin-inspired Control-Flow Graph (CFG) & static bug-risk analyzer for Python."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

_MATCH_TYPE = getattr(ast, "Match", None)
_TRY_STAR_TYPE = getattr(ast, "TryStar", None)

TEXT = {
    "en": {
        "start": "START",
        "end": "END",
        "dead_prefix": "DEAD: ",
        "unreachable": "Unreachable code after return/raise/break/continue.",
        "swallowed": "Swallowed exception: except block does nothing.",
        "inconsistent_return": "Inconsistent return: some paths return a value while others use bare return or fall through.",
        "infinite_loop": "Possible infinite loop: 'while True' has no break, return, or raise.",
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


class _CFGBuilder:
    def __init__(self, lang: str = "en") -> None:
        self.t = TEXT.get(lang, TEXT["en"])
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

    def build_function(self, fn: ast.FunctionDef | ast.AsyncFunctionDef | ast.Module,
                       name: str, start_line: int, end_line: int) -> dict[str, Any]:
        start_id = self._add_node("start", f"{self.t['start']}: {name}", start_line, start_line)
        body = list(fn.body)
        # Skip leading docstring node in flowchart for readability
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            body = body[1:]

        tails = self._process_block(body, [(start_id, "normal")], depth=0)
        end_id = self._add_node("end", self.t["end"], end_line, end_line)
        if tails:
            if not isinstance(fn, ast.Module):
                self._has_none_return = True
            self._connect_all(tails, end_id)

        if not isinstance(fn, ast.Module) and self._has_value_return and self._has_none_return:
            self.findings.append({
                "severity": "warn",
                "code": "INCONSISTENT_RETURN",
                "line": start_line,
                "message": self.t["inconsistent_return"],
                "node_id": start_id,
            })
        if self.max_depth >= 4:
            self.findings.append({
                "severity": "warn",
                "code": "DEEP_NESTING",
                "line": start_line,
                "message": self.t["deep_nesting"].format(d=self.max_depth),
                "node_id": start_id,
            })
        if self.complexity >= 10:
            self.findings.append({
                "severity": "warn",
                "code": "HIGH_COMPLEXITY",
                "line": start_line,
                "message": self.t["high_complexity"].format(cc=self.complexity),
                "node_id": start_id,
            })

        return {
            "name": name,
            "line": start_line,
            "end_line": end_line,
            "complexity": self.complexity,
            "max_depth": self.max_depth,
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
                self.findings.append({
                    "severity": "error",
                    "code": "UNREACHABLE_CODE",
                    "line": dead_line,
                    "message": self.t["unreachable"],
                    "node_id": dead_id,
                })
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
                self.findings.append({
                    "severity": "error",
                    "code": "INFINITE_LOOP_RISK",
                    "line": sline,
                    "message": self.t["infinite_loop"],
                    "node_id": loop_id,
                })
            break_tails = []
            self._loop_stack.append((loop_id, break_tails))
            body_tails = self._process_block(stmt.body, [(loop_id, "true")], depth + 1)
            self._loop_stack.pop()
            for tid, _ in body_tails:
                self._add_edge(tid, loop_id, kind="loop_back", label="loop")
            if always_true:
                return break_tails
            if stmt.orelse:
                else_tails = self._process_block(stmt.orelse, [(loop_id, "false")], depth + 1)
                return else_tails + break_tails
            return [(loop_id, "false"), *break_tails]

        if isinstance(stmt, ast.Try) or (_TRY_STAR_TYPE is not None and isinstance(stmt, _TRY_STAR_TYPE)):
            try_id = self._add_node("try", "try:", sline, sline)
            self._connect_all(incoming, try_id)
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
                    self.findings.append({
                        "severity": "warn",
                        "code": "SWALLOWED_EXCEPTION",
                        "line": hline,
                        "message": self.t["swallowed"],
                        "node_id": hid,
                    })
                exc_tails.extend(self._process_block(handler.body, [(hid, "normal")], depth + 1))
            all_tails = ok_tails + exc_tails
            if stmt.finalbody:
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


def analyze_python_source(source: str, filename: str = "<string>",
                          func_name: str | None = None, lang: str = "en") -> dict[str, Any]:
    """Parse Python source into Visustin-style CFGs + static bug-risk findings."""
    tree = ast.parse(source, filename=filename)
    source_lines = source.splitlines()
    funcs = _collect_functions(tree)

    if func_name:
        matched = [
            (n, fn) for n, fn in funcs
            if n == func_name or n.endswith("." + func_name) or fn.name == func_name
        ]
        if not matched:
            raise ValueError(f"Function '{func_name}' not found in {filename}")
        funcs = matched

    analyzed: list[dict[str, Any]] = []
    if funcs:
        for full_name, fn in funcs:
            end_line = getattr(fn, "end_lineno", fn.lineno) or fn.lineno
            analyzed.append(_CFGBuilder(lang=lang).build_function(fn, full_name, fn.lineno, end_line))
        # Sort highest risk / complexity first so problem hotspots surface immediately
        analyzed.sort(key=lambda f: (-len(f["findings"]), -f["complexity"], f["line"]))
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


def analyze_project(root: Path, rel_files: list[str], max_functions: int = 20,
                    lang: str = "en") -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Scan Python files once and return ``(hotspots, findings)``.

    * ``hotspots`` - the top ``max_functions`` risk/complexity functions with full CFGs (what the Flow Map
      renders), plus ``total_functions`` / ``flagged_functions`` counters so the UI can say "top N of M".
    * ``findings`` - a compact record for **every** static flag in the project (no code, no CFG), used for
      ``static_findings.md``. Nothing is dropped just because the Flow Map shows only the top N.
    """
    title = "Proje Risk Odakları" if lang == "tr" else "Project Hotspots"
    max_functions = max(0, max_functions)

    def sort_key(f: dict[str, Any]) -> tuple[int, int, int, str, int]:
        return (-len(f["findings"]), -f["complexity"], -f["max_depth"], f["file"], f["line"])

    collected: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    total_functions = flagged_functions = 0
    for rel in rel_files:
        if not rel.lower().endswith((".py", ".pyw")):
            continue
        p = root / rel
        try:
            source = p.read_text(encoding="utf-8", errors="ignore")
            data = analyze_python_source(source, filename=rel, lang=lang)
        except (OSError, SyntaxError, RecursionError, ValueError):
            continue
        src_lines = data["source_lines"]
        for fn in data["functions"]:
            if fn["name"] == "<module>" and not fn["findings"] and fn["complexity"] <= 1:
                continue
            total_functions += 1
            if fn["findings"]:
                flagged_functions += 1
                findings.extend({
                    "severity": f["severity"], "code": f["code"], "file": rel, "line": f["line"],
                    "function": fn["name"], "symbol_id": f"{rel}::{fn['name']}",
                    "fn_line": fn["line"], "fn_end": fn["end_line"],
                    "complexity": fn["complexity"], "max_depth": fn["max_depth"],
                } for f in fn["findings"])
            fn["file"] = rel
            fn["code_slice"] = src_lines[max(0, fn["line"] - 1): fn["end_line"]]
            collected.append(fn)
        if len(collected) > max_functions * 2:
            collected.sort(key=sort_key)
            collected = collected[:max_functions]

    collected.sort(key=sort_key)
    shown = collected[:max_functions]
    hotspots = {
        "file": title,
        "lang": lang,
        "multi_file": True,
        "source_lines": [],
        "functions": shown,
        "total_functions": total_functions,
        "flagged_functions": flagged_functions,
    }
    return hotspots, findings


def analyze_project_hotspots(root: Path, rel_files: list[str], max_functions: int = 20, lang: str = "en") -> dict[str, Any]:
    """Scan Python files in a project and return the top ``max_functions`` risk/complexity hotspots."""
    return analyze_project(root, rel_files, max_functions=max_functions, lang=lang)[0]
