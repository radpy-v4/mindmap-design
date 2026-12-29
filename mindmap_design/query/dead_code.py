"""Evidence-backed 3-tier dead-code & dynamic/callback reference classifier."""

from __future__ import annotations

import ast
import re
import warnings
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from typing import Any

from ..scanner import _AMBIGUOUS_METHOD_NAMES, _extract_type_name, _infer_value_type, glob_match
from ._base import _stale_note, _symbol_id
from .traverse import _scope_for_symbol

_PROPERTY_DECOS = frozenset({"property", "cached_property"})
_FRAMEWORK_HOOK_DECOS = frozenset({
    "abstractmethod",
    "fixture",
    "validator",
    "field_validator",
    "model_validator",
    "root_validator",
    "receiver",
    "task",
    "shared_task",
    "on_event",
    "lifespan",
    "tool",
    "command",
    "callback",
    "Slot",
    "pyqtSlot",
    "register",
})
_VISITOR_BASES = frozenset({"NodeVisitor", "NodeTransformer"})
_HTTP_HANDLER_BASES = frozenset({"BaseHTTPRequestHandler", "SimpleHTTPRequestHandler"})
_QT_VIRTUAL_HOOKS = frozenset({
    # QObject / QThread / QRunnable
    "event", "eventFilter", "timerEvent", "childEvent", "customEvent",
    "connectNotify", "disconnectNotify", "run",
    # QWidget / QDialog / QWizard / QWizardPage
    "paintEvent", "resizeEvent", "showEvent", "hideEvent", "closeEvent",
    "moveEvent", "changeEvent", "enterEvent", "leaveEvent",
    "focusInEvent", "focusOutEvent", "focusNextPrevChild",
    "keyPressEvent", "keyReleaseEvent",
    "mousePressEvent", "mouseReleaseEvent", "mouseDoubleClickEvent", "mouseMoveEvent",
    "wheelEvent", "contextMenuEvent", "tabletEvent", "actionEvent", "nativeEvent",
    "dragEnterEvent", "dragMoveEvent", "dragLeaveEvent", "dropEvent",
    "inputMethodEvent", "inputMethodQuery",
    "sizeHint", "minimumSizeHint", "hasHeightForWidth", "heightForWidth",
    "hitButton", "checkStateSet", "nextCheckState",
    "accept", "reject", "done", "open", "exec", "exec_",
    "initializePage", "cleanupPage", "validatePage", "isComplete", "nextId",
    # QAbstractItemModel / QAbstractTableModel / QSortFilterProxyModel
    "index", "parent", "rowCount", "columnCount", "hasChildren",
    "data", "setData", "headerData", "setHeaderData", "flags",
    "insertRows", "removeRows", "insertColumns", "removeColumns",
    "fetchMore", "canFetchMore", "sort", "buddy", "match", "span", "roleNames",
    "mimeTypes", "mimeData", "canDropMimeData", "dropMimeData",
    "supportedDropActions", "supportedDragActions",
    "filterAcceptsRow", "filterAcceptsColumn", "lessThan",
    "mapFromSource", "mapToSource", "mapSelectionFromSource", "mapSelectionToSource",
    # QAbstractItemDelegate / QStyledItemDelegate / QItemDelegate
    "paint", "createEditor", "setEditorData", "setModelData",
    "updateEditorGeometry", "editorEvent", "destroyEditor",
    "displayText", "initStyleOption", "helpEvent",
    # QGraphicsView / QGraphicsScene / QGraphicsItem
    "boundingRect", "shape", "contains", "collidesWithItem", "collidesWithPath",
    "isObscuredBy", "opaqueArea", "itemChange", "sceneEvent", "sceneEventFilter",
    "hoverEnterEvent", "hoverMoveEvent", "hoverLeaveEvent",
    "drawBackground", "drawForeground", "drawItems",
    # QValidator / QSyntaxHighlighter / QHeaderView / QAbstractSpinBox
    "validate", "fixup", "highlightBlock", "paintSection", "sectionSizeFromContents",
    "stepBy", "stepEnabled", "textFromValue", "valueFromText",
})
_DEAD_REVIEW_CODE_RE = re.compile(r"^(?:DEAD[-_](?:UNREF|TEST|CODE)|UNREF[-_]|TEST[-_]ONLY)")
_PYPROJECT_SCRIPT_RE = re.compile(r'^\s*[A-Za-z0-9_.-]+\s*=\s*["\']([A-Za-z0-9_./-]+):([A-Za-z0-9_.]+)["\']')


def _is_hook_deco(dname: str) -> bool:
    return bool(
        dname in _FRAMEWORK_HOOK_DECOS
        or dname.startswith("register_")
        or dname.endswith("_register")
    )


def _is_qt_base(cls_name: str) -> bool:
    return (
        len(cls_name) >= 4
        and cls_name[0] == "Q"
        and cls_name[1].isupper()
        and any(ch.islower() for ch in cls_name)
    )


def is_dead_code_review(review: dict[str, Any]) -> bool:
    """True when ``review`` targets a dead-code or test-only candidate rather than a CFG bug/risk flag."""
    if not isinstance(review, dict):
        return False
    code = str(review.get("code") or "").strip().upper()
    flag = str(review.get("flag") or "").strip().upper()
    kind = str(review.get("kind") or review.get("category") or "").strip().lower()
    verdict = str(review.get("verdict") or "").strip().lower()
    if verdict == "dead_code" or kind.startswith("dead_code"):
        return True
    if flag in ("DEAD_CODE", "UNREFERENCED", "TEST_ONLY"):
        return True
    if verdict in ("bug", "risk"):
        return False
    return bool(_DEAD_REVIEW_CODE_RE.match(code))


def _norm_dead_path(raw: Any) -> str:
    text = str(raw or "").replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    return text.lower()


def _match_dead_code_review(
    cand: dict[str, Any],
    reviews_by_file: dict[str, list[dict[str, Any]]],
) -> dict[str, Any] | None:
    nf = _norm_dead_path(cand.get("file"))
    cands = reviews_by_file.get(nf)
    if not cands:
        return None
    qual = str(cand.get("name") or "").strip().lower()
    bare = qual.rsplit(".", 1)[-1] if "." in qual else qual
    c_line = int(cand.get("line") or 0)
    for rev in cands:
        rt = str(rev.get("resolved_target") or rev.get("target") or "").strip().lower()
        rl = int(rev.get("line") or 0)
        if rt:
            if rt == qual or rt == bare or rt.endswith("." + qual) or qual.endswith("." + rt):
                return rev
        elif c_line > 0 and rl == c_line:
            return rev
    return None


def _safe_read_text(resolved_root: Path, rel: str) -> str | None:
    rel_path = Path(rel)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        return None
    raw_p = resolved_root / rel_path
    try:
        if raw_p.is_symlink():
            return None
        for parent in raw_p.parents:
            if parent == resolved_root:
                break
            if parent.is_symlink():
                return None
        p = raw_p.resolve()
        if p.is_symlink() or not p.is_relative_to(resolved_root) or not p.is_file():
            return None
        return p.read_text(encoding="utf-8", errors="ignore")
    except (OSError, ValueError):
        return None


def _is_barrel_file(rel: str) -> bool:
    name = PurePosixPath(rel).name.lower()
    return name in ("__init__.py", "index.js", "index.ts", "index.tsx", "index.mjs")


def _deco_short_name(node: ast.AST) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    if isinstance(target, ast.Name):
        return target.id
    if isinstance(target, ast.Attribute):
        return target.attr
    return ""


def _extract_getattr_pattern(call_node: ast.Call) -> tuple[str, bool] | None:
    """Return ``(exact_or_prefix, is_prefix)`` for ``getattr(obj, 'name')`` or ``getattr(obj, f'cmd_{x}')``."""
    if not (isinstance(call_node.func, ast.Name) and call_node.func.id == "getattr" and len(call_node.args) >= 2):
        return None
    arg = call_node.args[1]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value:
        return arg.value, False
    if isinstance(arg, ast.JoinedStr) and arg.values:
        first = arg.values[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str) and len(first.value) >= 3:
            return first.value, True
    if (
        isinstance(arg, ast.BinOp)
        and isinstance(arg.op, ast.Add)
        and isinstance(arg.left, ast.Constant)
        and isinstance(arg.left.value, str)
        and len(arg.left.value) >= 3
    ):
        return arg.left.value, True
    return None


def _load_pyproject_entry_points(resolved_root: Path) -> dict[tuple[str, str], str]:
    """Map ``(rel_py_tail, qual_symbol)`` -> ``'pyproject.toml:<line>'`` for ``[project.scripts]``."""
    txt = _safe_read_text(resolved_root, "pyproject.toml")
    if not txt:
        return {}
    entries: dict[tuple[str, str], str] = {}
    in_scripts = False
    for idx, raw in enumerate(txt.splitlines(), 1):
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            sec = stripped[1:-1].strip().lower()
            in_scripts = sec in ("project.scripts", "project.gui-scripts", "tool.poetry.scripts")
            continue
        if not in_scripts or not stripped or stripped.startswith("#"):
            continue
        m = _PYPROJECT_SCRIPT_RE.match(stripped)
        if m:
            mod_tail = m.group(1).replace(".", "/").strip("/") + ".py"
            entries[(mod_tail, m.group(2))] = f"pyproject.toml:{idx} ([scripts])"
    return entries


def _matches_scope(rel: str, scope: str) -> bool:
    norm = scope.replace("\\", "/").strip()
    while norm.startswith("./"):
        norm = norm[2:]
    norm_clean = norm.rstrip("/")
    if not norm_clean:
        return True
    if rel == norm_clean or rel.startswith(norm_clean + "/"):
        return True
    if glob_match(rel, [norm]):
        return True
    return norm_clean.lower() in rel.lower()


def _ancestors_of(cls_name: str, class_bases: dict[str, set[str]]) -> list[str]:
    seen: set[str] = set()
    order: list[str] = []
    frontier = list(class_bases.get(cls_name) or ())
    depth = 0
    while frontier and depth < 6:
        nxt: list[str] = []
        for b in frontier:
            if b not in seen and b != cls_name:
                seen.add(b)
                order.append(b)
                nxt.extend(class_bases.get(b) or ())
        frontier = nxt
        depth += 1
    return order


def _collect_ast_evidence(
    resolved_root: Path,
    files: dict[str, Any],
    test_files: set[str],
    pending: list[dict[str, Any]],
    class_bases: dict[str, set[str]],
    exact_call_locs_by_name: dict[str, set[tuple[str, int]]] | None = None,
    all_project_classes: set[str] | None = None,
) -> tuple[
    dict[str, list[str]],
    dict[str, list[str]],
    dict[str, list[str]],
]:
    """Scan workspace files once for AST decorator hooks, value/callback refs, ``@property`` reads, and re-exports.

    Returns ``(prod_evidence_by_sid, test_refs_by_sid, reexports_by_sid)``.
    """
    prod_ev: dict[str, list[str]] = defaultdict(list)
    test_ev: dict[str, list[str]] = defaultdict(list)
    reexports: dict[str, list[str]] = defaultdict(list)
    if not pending:
        return prod_ev, test_ev, reexports

    cand_names = {c["bare_name"] for c in pending}
    def_files = {c["file"] for c in pending}
    by_file_qual: dict[tuple[str, str], dict[str, Any]] = {(c["file"], c["name"]): c for c in pending}
    top_by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    methods_by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in pending:
        if c["kind"] == "method":
            methods_by_name[c["bare_name"]].append(c)
        else:
            top_by_name[c["bare_name"]].append(c)

    # 1. pyproject.toml entry points
    for (mod_tail, sym_qual), cite in _load_pyproject_entry_points(resolved_root).items():
        for c in pending:
            if (c["file"] == mod_tail or c["file"].endswith("/" + mod_tail)) and c["name"] == sym_qual:
                prod_ev[c["symbol_id"]].append(cite)

    token_re = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in sorted(cand_names)) + r"|getattr|__all__)\b")
    exact_locs = exact_call_locs_by_name or {}
    proj_classes = all_project_classes if all_project_classes is not None else set(class_bases.keys())
    class_ancestors: dict[str, set[str]] = {
        cls_n: set(_ancestors_of(cls_n, class_bases)) for cls_n in proj_classes
    }
    host_cache: dict[tuple[str, str], bool] = {}

    def _shares_host(a: str, b: str) -> bool:
        """True when ``a`` and ``b`` are related or combined by a common subclass (mixin host)."""
        key = (a, b)
        if key not in host_cache:
            host_cache[key] = (
                a == b
                or b in class_ancestors.get(a, ())
                or a in class_ancestors.get(b, ())
                or any(a in ancs and b in ancs for ancs in class_ancestors.values())
            )
        return host_cache[key]
    property_sids: set[str] = set()
    stored_attrs: set[str] = set()
    name_refs: list[tuple[str, str, int, str, str, bool, dict[str, str]]] = []
    attr_refs: list[tuple[str, str, int, str, str, str, bool]] = []
    poly_call_refs: list[tuple[str, str, int, str, str, str, str, bool]] = []
    getattr_refs: list[tuple[str, bool, str, int, bool]] = []
    barrel_exports: list[tuple[str, str, int]] = []

    for rel, info in sorted(files.items()):
        text = _safe_read_text(resolved_root, rel)
        if not text:
            continue
        if rel not in def_files and not token_re.search(text):
            continue
        lang = info.get("lang")
        is_test = rel in test_files
        is_barrel = _is_barrel_file(rel)

        if lang == "python":
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", SyntaxWarning)
                    tree = ast.parse(text, filename=rel)
            except (SyntaxError, ValueError, RecursionError):
                continue

            call_func_ids: set[int] = set()
            file_imports: dict[str, str] = {}
            imported_mod_aliases: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    call_func_ids.add(id(node.func))
                    ga = _extract_getattr_pattern(node)
                    if ga is not None:
                        getattr_refs.append((ga[0], ga[1], rel, getattr(node, "lineno", 1), is_test))
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        imported_mod_aliases.add(alias.asname or alias.name.split(".", 1)[0])
                elif isinstance(node, ast.ImportFrom):
                    mod_src = (node.module or "").replace(".", "/")
                    for alias in node.names:
                        bound = alias.asname or alias.name
                        file_imports[bound] = mod_src
                        if not mod_src:
                            imported_mod_aliases.add(bound)
                        if is_barrel and alias.name in cand_names:
                            barrel_exports.append((alias.name, rel, getattr(node, "lineno", 1)))
                elif isinstance(node, ast.Assign):
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Attribute) and isinstance(tgt.ctx, ast.Store):
                            stored_attrs.add(tgt.attr)
                        elif isinstance(tgt, ast.Name) and tgt.id == "__all__" and isinstance(node.value, (ast.List, ast.Tuple, ast.Set)):
                            for elt in node.value.elts:
                                if isinstance(elt, ast.Constant) and isinstance(elt.value, str) and elt.value in cand_names:
                                    barrel_exports.append((elt.value, rel, getattr(elt, "lineno", getattr(node, "lineno", 1))))
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Attribute):
                    stored_attrs.add(node.target.attr)

            def visit_node(child: ast.AST, cur_cls: str, cur_qual: str, local_types: dict[str, str]) -> None:
                if isinstance(child, ast.ClassDef):
                    c_qual = f"{cur_cls}.{child.name}" if cur_cls else child.name
                    cls_hit = by_file_qual.get((rel, c_qual))
                    for deco in child.decorator_list:
                        dname = _deco_short_name(deco)
                        if cls_hit is not None and _is_hook_deco(dname):
                            prod_ev[cls_hit["symbol_id"]].append(
                                f"{rel}:{getattr(deco, 'lineno', child.lineno)} (@{dname})"
                            )
                        visit_node(deco, cur_cls, cur_qual, local_types)
                    for base_expr in child.bases:
                        if isinstance(base_expr, ast.Name) and base_expr.id in cand_names:
                            name_refs.append((base_expr.id, rel, getattr(base_expr, "lineno", child.lineno), cur_cls, cur_qual, is_test, file_imports))
                        else:
                            visit_node(base_expr, cur_cls, cur_qual, local_types)
                    for stmt in child.body:
                        visit_node(stmt, c_qual, c_qual, {})
                    return

                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not cur_qual or cur_qual == cur_cls:
                        f_qual = f"{cur_cls}.{child.name}" if cur_cls else child.name
                    else:
                        f_qual = cur_qual
                    cand_hit = by_file_qual.get((rel, f_qual))
                    for deco in child.decorator_list:
                        dname = _deco_short_name(deco)
                        if cand_hit is not None:
                            if dname in _PROPERTY_DECOS or dname in ("setter", "deleter"):
                                property_sids.add(cand_hit["symbol_id"])
                            elif _is_hook_deco(dname):
                                prod_ev[cand_hit["symbol_id"]].append(
                                    f"{rel}:{getattr(deco, 'lineno', child.lineno)} (@{dname})"
                                )
                        if isinstance(deco, ast.Call):
                            for d_arg in (*deco.args, *(kw.value for kw in deco.keywords)):
                                visit_node(d_arg, cur_cls, cur_qual, local_types)
                    for def_expr in (*child.args.defaults, *(d for d in child.args.kw_defaults if d is not None)):
                        visit_node(def_expr, cur_cls, cur_qual, local_types)
                    fn_locals = dict(local_types)
                    for arg in (*child.args.posonlyargs, *child.args.args, *child.args.kwonlyargs):
                        if arg.annotation is not None:
                            tname = _extract_type_name(arg.annotation)
                            if tname:
                                fn_locals[arg.arg] = tname
                            visit_node(arg.annotation, cur_cls, cur_qual, local_types)
                    if child.returns is not None:
                        visit_node(child.returns, cur_cls, cur_qual, local_types)
                    for stmt in child.body:
                        visit_node(stmt, cur_cls, f_qual, fn_locals)
                    return

                if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                    tname = _extract_type_name(child.annotation)
                    if tname:
                        local_types[child.target.id] = tname
                elif isinstance(child, ast.Assign):
                    inferred = _infer_value_type(child.value, local_types)
                    if inferred:
                        for tgt in child.targets:
                            if isinstance(tgt, ast.Name):
                                local_types[tgt.id] = inferred

                if (
                    isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                    and child.func.attr in methods_by_name
                    and child.func.attr not in _AMBIGUOUS_METHOD_NAMES
                ):
                    call_ln = getattr(child, "lineno", 1)
                    attr_n = child.func.attr
                    if (rel, call_ln) not in exact_locs.get(attr_n, ()):
                        recv_n = child.func.value.id if isinstance(child.func.value, ast.Name) else ""
                        is_mod_recv = bool(
                            recv_n
                            and (
                                recv_n in imported_mod_aliases
                                or (recv_n in file_imports and recv_n not in proj_classes)
                            )
                        )
                        if not is_mod_recv and recv_n not in ("super", "cls"):
                            ltype = local_types.get(recv_n, "") if recv_n else ""
                            poly_call_refs.append(
                                (attr_n, rel, call_ln, cur_cls, cur_qual, recv_n, ltype, is_test)
                            )

                if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                    if child.id in cand_names and id(child) not in call_func_ids:
                        if is_barrel:
                            barrel_exports.append((child.id, rel, getattr(child, "lineno", 1)))
                        else:
                            name_refs.append((child.id, rel, getattr(child, "lineno", 1), cur_cls, cur_qual, is_test, file_imports))
                elif (
                    isinstance(child, ast.Attribute)
                    and isinstance(child.ctx, ast.Load)
                    and child.attr in cand_names
                    and id(child) not in call_func_ids
                ):
                    recv = child.value.id if isinstance(child.value, ast.Name) else ""
                    attr_refs.append((child.attr, rel, getattr(child, "lineno", 1), cur_cls, cur_qual, recv, is_test))
                for sub in ast.iter_child_nodes(child):
                    visit_node(sub, cur_cls, cur_qual, local_types)

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RecursionError)
                try:
                    top_locals: dict[str, str] = {}
                    for top_stmt in tree.body:
                        visit_node(top_stmt, "", "", top_locals)
                except RecursionError:
                    continue

        elif lang in ("javascript", "typescript"):
            for ln_no, raw_ln in enumerate(text.splitlines(), 1):
                s = raw_ln.strip()
                if not s or s.startswith(("//", "/*", "*")):
                    continue
                is_imp_exp = s.startswith(("import ", "export ")) and " from " in s
                for m in token_re.finditer(raw_ln):
                    tok = m.group(0)
                    if tok not in cand_names:
                        continue
                    after = raw_ln[m.end():].lstrip()
                    if after.startswith("("):
                        if (
                            tok in methods_by_name
                            and tok not in _AMBIGUOUS_METHOD_NAMES
                            and raw_ln[:m.start()].rstrip().endswith(".")
                            and (rel, ln_no) not in exact_locs.get(tok, ())
                        ):
                            for mc in methods_by_name.get(tok, ()):
                                if mc["file"] == rel and int(mc["line"]) == ln_no:
                                    continue
                                if (files.get(mc["file"]) or {}).get("lang") not in ("javascript", "typescript"):
                                    continue  # never credit Python methods from JS/TS call sites
                                bucket = test_ev if is_test else prod_ev
                                cite = f"{rel}:{ln_no} (polymorphic .{tok}() call)"
                                if cite not in bucket[mc["symbol_id"]]:
                                    bucket[mc["symbol_id"]].append(cite)
                        continue
                    if is_imp_exp or is_barrel:
                        barrel_exports.append((tok, rel, ln_no))
                        continue
                    for c in (*top_by_name.get(tok, ()), *methods_by_name.get(tok, ())):
                        if c["file"] == rel and int(c["line"]) == ln_no:
                            continue
                        bucket = test_ev if is_test else prod_ev
                        cite = f"{rel}:{ln_no} (callback/ref)"
                        if cite not in bucket[c["symbol_id"]]:
                            bucket[c["symbol_id"]].append(cite)

    # 2. Match barrel/__all__ re-exports
    for tok, ref_rel, ln_no in barrel_exports:
        for c in top_by_name.get(tok, ()):
            cite = f"{ref_rel}:{ln_no}"
            if cite not in reexports[c["symbol_id"]]:
                reexports[c["symbol_id"]].append(cite)

    # 3. Match bare Name value references (callbacks, dispatch dicts, types, subclass bases)
    for tok, ref_rel, ln_no, ref_cls, ref_qual, is_test, f_imps in name_refs:
        cands_top = top_by_name.get(tok, ())
        for c in cands_top:
            if c["file"] == ref_rel and ref_qual == c["name"]:
                continue  # self-reference inside own body
            if c["file"] != ref_rel and len(cands_top) > 1:
                imp_src = f_imps.get(tok, "")
                c_stem = PurePosixPath(c["file"]).with_suffix("").as_posix()
                if imp_src and not (c_stem.endswith(imp_src) or imp_src.endswith(PurePosixPath(c_stem).name)):
                    continue
                if not imp_src:
                    continue
            bucket = test_ev if is_test else prod_ev
            cite = f"{ref_rel}:{ln_no} (callback/value ref)"
            if cite not in bucket[c["symbol_id"]]:
                bucket[c["symbol_id"]].append(cite)
        # Class-body reference to a method in the same class (e.g. HANDLERS = [my_method])
        for mc in methods_by_name.get(tok, ()):
            if mc["file"] == ref_rel and ref_cls == mc["parent"] and ref_qual != mc["name"]:
                bucket = test_ev if is_test else prod_ev
                cite = f"{ref_rel}:{ln_no} (class table ref)"
                if cite not in bucket[mc["symbol_id"]]:
                    bucket[mc["symbol_id"]].append(cite)

    # 4. Match Attribute references (@property reads, self.slot callbacks, module.fn refs)
    for attr_name, ref_rel, ln_no, ref_cls, ref_qual, recv, is_test in attr_refs:
        if recv == "super":
            continue
        for mc in methods_by_name.get(attr_name, ()):
            if mc["file"] == ref_rel and ref_qual == mc["name"]:
                continue
            sid = mc["symbol_id"]
            p_cls = mc["parent"]
            is_prop = sid in property_sids
            same_or_sub = bool(ref_cls and (ref_cls == p_cls or p_cls in _ancestors_of(ref_cls, class_bases)))
            if is_prop:
                if recv in ("self", "cls") and not same_or_sub:
                    continue
                kind_lbl = "@property access"
            elif recv in ("self", "cls"):
                if not same_or_sub:
                    continue
                kind_lbl = "method callback"
            elif recv == p_cls:
                kind_lbl = "class method ref"
            elif attr_name not in stored_attrs and len(methods_by_name[attr_name]) == 1 and not top_by_name.get(attr_name):
                kind_lbl = "callback/attr ref"
            else:
                continue
            bucket = test_ev if is_test else prod_ev
            cite = f"{ref_rel}:{ln_no} ({kind_lbl})"
            if cite not in bucket[sid]:
                bucket[sid].append(cite)

        for tc in top_by_name.get(attr_name, ()):
            if tc["file"] == ref_rel and ref_qual == tc["name"]:
                continue
            if attr_name in stored_attrs and recv in ("self", "cls"):
                continue
            mod_stem = PurePosixPath(tc["file"]).stem
            if len(top_by_name[attr_name]) > 1 and recv != mod_stem:
                continue
            if recv and (recv == mod_stem or attr_name not in stored_attrs):
                bucket = test_ev if is_test else prod_ev
                cite = f"{ref_rel}:{ln_no} (module attr ref)"
                if cite not in bucket[tc["symbol_id"]]:
                    bucket[tc["symbol_id"]].append(cite)

    # 5. Match unresolved polymorphic / duck-typed .method(...) calls across multi-class interfaces
    # shortcut: an untyped receiver (`def f(x): x.compute()`) keeps every same-named project method alive,
    # trading some missed dead code for zero live-code deletions; add receiver type inference if precision matters.
    for attr_n, ref_rel, ln_no, ref_cls, ref_qual, recv, ltype, is_test in poly_call_refs:
        if ltype and ltype not in proj_classes:
            continue  # known external/stdlib type (e.g. Path, MagicMock)
        for mc in methods_by_name.get(attr_n, ()):
            if mc["file"] == ref_rel and ref_qual == mc["name"]:
                continue
            p_cls = mc["parent"]
            if recv == "self":
                if not ref_cls:
                    continue
                if not _shares_host(ref_cls, p_cls):
                    continue
            elif recv in proj_classes:
                if recv != p_cls and p_cls not in class_ancestors.get(recv, ()):
                    continue
            elif ltype:
                related_type = (
                    ltype == p_cls
                    or p_cls in class_ancestors.get(ltype, ())
                    or ltype in class_ancestors.get(p_cls, ())
                )
                if not related_type:
                    continue
            bucket = test_ev if is_test else prod_ev
            cite = f"{ref_rel}:{ln_no} (polymorphic .{attr_n}() call)"
            if cite not in bucket[mc["symbol_id"]]:
                bucket[mc["symbol_id"]].append(cite)

    # 6. Match getattr(obj, "exact") and getattr(obj, f"prefix_{x}")
    for pat, is_prefix, ref_rel, ln_no, is_test in getattr_refs:
        for c in pending:
            bname = c["bare_name"]
            matched = bname.startswith(pat) if is_prefix else (bname == pat)
            if matched:
                bucket = test_ev if is_test else prod_ev
                lbl = f"getattr '{pat}*'" if is_prefix else "getattr"
                cite = f"{ref_rel}:{ln_no} ({lbl})"
                if cite not in bucket[c["symbol_id"]]:
                    bucket[c["symbol_id"]].append(cite)

    return prod_ev, test_ev, reexports


def query_dead_code_candidates(
    data: dict[str, Any],
    *,
    project_root: Path | None = None,
    target: str | None = None,
    target_files: set[str] | None = None,
    reviews: list[dict[str, Any]] | None = None,
    unreviewed_only: bool = False,
    offset: int = 0,
    limit: int | None = 100,
    kind_label: str = "dead_code_candidates",
) -> dict[str, Any]:
    """Classify symbols with zero direct production ``()`` calls into 3 evidence-backed tiers:

    * ``unreferenced``: 0 production calls, 0 callback/property/decorator refs, 0 test calls.
    * ``test_only``: 0 production calls/refs, kept alive solely by test files.
    * ``dynamic_callbacks``: 0 direct ``()`` calls, but proven alive via AST value/callback/property/hook/override evidence.
    """
    files = data.get("files") or {}
    callers = data.get("callers") or {}
    callers_by_id = data.get("callers_by_id") or {}
    has_id_index = bool(callers_by_id or "callers_by_id" in data)
    eff_offset = max(0, int(offset))
    lim: int | None = None if limit is None else max(1, int(limit))  # None = no cap (HTML reports)

    eff_root: Path | None = None
    if project_root is not None:
        eff_root = Path(project_root).resolve()
    elif data.get("_project_root"):
        eff_root = Path(str(data["_project_root"])).resolve()
    if eff_root is not None and not eff_root.is_dir():
        eff_root = None

    test_files = {rel for rel, info in files.items() if (info or {}).get("role") == "test"}
    method_def_counts: Counter[str] = Counter()
    top_def_counts: Counter[str] = Counter()
    class_bases: dict[str, set[str]] = defaultdict(set)
    all_project_classes: set[str] = set()

    for rel, info in files.items():
        if rel in test_files:
            continue
        for sym in info.get("symbols") or []:
            if sym["kind"] == "class":
                all_project_classes.add(sym["name"])
                for b in sym.get("bases") or []:
                    if b:
                        class_bases[sym["name"]].add(str(b))
            if sym["kind"] == "method":
                method_def_counts[sym["name"]] += 1
            else:
                top_def_counts[sym["name"]] += 1

    def _effective_callers(rel: str, sym: dict[str, Any], sid: str, qual: str) -> list[dict[str, Any]]:
        name = sym["name"]
        kind = sym["kind"]

        def _is_self(c: dict[str, Any]) -> bool:
            return c.get("file") == rel and c.get("caller") in (qual, name)

        if not has_id_index:
            return [c for c in (callers.get(name) or []) if not _is_self(c)]

        exact = [c for c in (callers_by_id.get(sid) or []) if not _is_self(c)]
        seen_locs = {(c.get("file"), c.get("line")) for c in exact}
        # Only unresolved ("name-only") entries can match when the symbol name is unique in its kind;
        # already-resolved "exact" entries belong strictly to their target sid in callers_by_id.
        can_use_name_only = (
            (kind != "method" and top_def_counts[name] == 1)
            or (kind == "method" and method_def_counts[name] == 1 and top_def_counts[name] == 0)
        )
        if can_use_name_only:
            for c in callers.get(name) or []:
                if c.get("confidence") != "exact" and not _is_self(c):
                    loc = (c.get("file"), c.get("line"))
                    if loc not in seen_locs:
                        seen_locs.add(loc)
                        exact.append(c)
        return exact

    # First pass over all non-test symbols: collect called base methods + filter scoped pending candidates
    called_class_methods: set[tuple[str, str]] = set()
    all_pending: list[dict[str, Any]] = []
    scope_str = str(target).strip() if target else ""

    for rel, info in sorted(files.items()):
        if rel in test_files:
            continue
        route_handlers = {str(r.get("handler") or "") for r in info.get("routes") or []}
        for sym in info.get("symbols") or []:
            name = sym["name"]
            if name.startswith("__") and name.endswith("__"):
                continue
            qual = _scope_for_symbol(sym)
            sid = _symbol_id(rel, sym)
            eff_calls = _effective_callers(rel, sym, sid, qual)
            prod_calls = [c for c in eff_calls if c.get("file") not in test_files]
            if prod_calls or qual in route_handlers or name in route_handlers:
                if sym["kind"] == "method" and sym.get("parent"):
                    called_class_methods.add((str(sym["parent"]), name))
                continue
            if target_files is not None and rel not in target_files:
                continue
            if scope_str and not _matches_scope(rel, scope_str):
                continue
            test_calls = [c for c in eff_calls if c.get("file") in test_files]
            all_pending.append({
                "symbol_id": sid,
                "name": qual,
                "bare_name": name,
                "parent": str(sym.get("parent") or ""),
                "kind": sym["kind"],
                "file": rel,
                "line": int(sym["line"]),
                "is_private": name.startswith("_"),
                "_test_calls": test_calls,
            })

    prod_ev: dict[str, list[str]] = defaultdict(list)
    test_ev: dict[str, list[str]] = defaultdict(list)
    reexports: dict[str, list[str]] = defaultdict(list)

    # Inheritance / visitor / handler / Qt virtual override check
    for item in all_pending:
        if item["kind"] == "method" and item["parent"]:
            ancs = _ancestors_of(item["parent"], class_bases)
            bname = item["bare_name"]
            for base_cls in ancs:
                if (base_cls, bname) in called_class_methods:
                    prod_ev[item["symbol_id"]].append(f"overrides {base_cls}.{bname}")
                    break
                if base_cls in _VISITOR_BASES and bname.startswith("visit_"):
                    prod_ev[item["symbol_id"]].append(f"ast.{base_cls} hook ({bname})")
                    break
                if base_cls in _HTTP_HANDLER_BASES and bname.startswith("do_"):
                    prod_ev[item["symbol_id"]].append(f"{base_cls} hook ({bname})")
                    break
                if _is_qt_base(base_cls) and base_cls not in all_project_classes and bname in _QT_VIRTUAL_HOOKS:
                    prod_ev[item["symbol_id"]].append(f"Qt {base_cls} virtual hook ({bname})")
                    break

    if eff_root is not None and all_pending:
        exact_call_locs_by_name: dict[str, set[tuple[str, int]]] = defaultdict(set)
        for sid_k, clist in callers_by_id.items():
            bare_k = sid_k.rsplit("::", 1)[-1].rsplit(".", 1)[-1]
            for c_ent in clist or ():
                if c_ent.get("file"):
                    exact_call_locs_by_name[bare_k].add((str(c_ent["file"]), int(c_ent.get("line") or 0)))
        for bname_k, clist in callers.items():
            for c_ent in clist or ():
                if c_ent.get("confidence") == "exact" and c_ent.get("file"):
                    exact_call_locs_by_name[bname_k].add((str(c_ent["file"]), int(c_ent.get("line") or 0)))
        ast_prod, ast_test, reexports = _collect_ast_evidence(
            eff_root,
            files,
            test_files,
            all_pending,
            class_bases,
            exact_call_locs_by_name=exact_call_locs_by_name,
            all_project_classes=all_project_classes,
        )
        for sid, cites in ast_prod.items():
            for cite in cites:
                if cite not in prod_ev[sid]:
                    prod_ev[sid].append(cite)
        for sid, cites in ast_test.items():
            for cite in cites:
                if cite not in test_ev[sid]:
                    test_ev[sid].append(cite)
    elif all_pending:
        # In-memory graph fallback (no disk root): credit unresolved name-only method calls on multi-class methods
        for item in all_pending:
            bname = item["bare_name"]
            if (
                item["kind"] == "method"
                and bname not in _AMBIGUOUS_METHOD_NAMES
                and method_def_counts[bname] > 1
                and top_def_counts[bname] == 0
            ):
                for c_ent in callers.get(bname) or ():
                    if c_ent.get("confidence") == "name-only" and c_ent.get("file"):
                        if c_ent["file"] == item["file"] and c_ent.get("caller") in (item["name"], bname):
                            continue
                        cite = f"{c_ent['file']}:{c_ent.get('line', 0)} (polymorphic .{bname}() call)"
                        bucket = test_ev if c_ent["file"] in test_files else prod_ev
                        if cite not in bucket[item["symbol_id"]]:
                            bucket[item["symbol_id"]].append(cite)

    dead_revs_by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    has_reviews = reviews is not None
    for rev in reviews or ():
        if is_dead_code_review(rev):
            nf = _norm_dead_path(rev.get("file"))
            if nf:
                dead_revs_by_file[nf].append(rev)

    unreferenced: list[dict[str, Any]] = []
    test_only: list[dict[str, Any]] = []
    dynamic_callbacks: list[dict[str, Any]] = []
    dismissed_ok = 0
    verified_dead = 0

    for item in all_pending:
        sid = item["symbol_id"]
        base_rec: dict[str, Any] = {
            "symbol_id": sid,
            "name": item["name"],
            "kind": item["kind"],
            "file": item["file"],
            "line": item["line"],
            "is_private": item["is_private"],
        }
        p_cites = prod_ev.get(sid) or []
        if p_cites:
            dynamic_callbacks.append({
                **base_rec,
                "classification": "dynamic_or_callback",
                "evidence": p_cites[:3],
            })
            continue

        rev_hit = _match_dead_code_review(base_rec, dead_revs_by_file) if dead_revs_by_file else None
        if rev_hit is not None:
            if str(rev_hit.get("verdict") or "").strip().lower() == "ok":
                dismissed_ok += 1
                continue
            verified_dead += 1
            if unreviewed_only:
                continue
            base_rec["verified"] = True
            if rev_hit.get("code"):
                base_rec["review_code"] = str(rev_hit["code"])

        t_cites = [f"{c['file']}:{c.get('line', 0)}" for c in item["_test_calls"] if c.get("file")]
        for tc in test_ev.get(sid) or []:
            loc_only = tc.split(" (", 1)[0]
            if loc_only not in t_cites:
                t_cites.append(loc_only)
        reexp = reexports.get(sid) or []

        if t_cites:
            rec_t = {
                **base_rec,
                "classification": "test_only",
                "test_callers": list(dict.fromkeys(t_cites))[:4],
            }
            if reexp:
                rec_t["reexported_in"] = reexp[:3]
            test_only.append(rec_t)
        else:
            rec_u = {
                **base_rec,
                "classification": "unreferenced",
            }
            if reexp:
                rec_u["reexported_in"] = reexp[:3]
            unreferenced.append(rec_u)

    # Sort private unreferenced first (highest deletion confidence), then public unreferenced
    unreferenced.sort(key=lambda r: (not r["is_private"], r["file"], r["line"]))
    test_only.sort(key=lambda r: (not r["is_private"], r["file"], r["line"]))
    dynamic_callbacks.sort(key=lambda r: (r["file"], r["line"]))

    actionable = unreferenced + test_only
    shown_candidates = actionable[eff_offset:] if lim is None else actionable[eff_offset : eff_offset + lim]
    has_more = (eff_offset + len(shown_candidates)) < len(actionable)
    shown_unref = [c for c in shown_candidates if c["classification"] == "unreferenced"]
    shown_test = [c for c in shown_candidates if c["classification"] == "test_only"]
    summary_dict: dict[str, Any] = {
        "unreferenced": len(unreferenced),
        "test_only": len(test_only),
        "dynamic_or_callback": len(dynamic_callbacks),
    }
    if has_reviews or unreviewed_only:
        summary_dict["verified"] = verified_dead
        summary_dict["dismissed_ok"] = dismissed_ok
        summary_dict["unreviewed"] = len(actionable) if unreviewed_only else max(0, len(actionable) - verified_dead)
    res_payload: dict[str, Any] = {
        "kind": kind_label,
        "target": scope_str or None,
        "experimental": True,
        "caveat": (
            "AST-classified: callbacks, dispatch tables, @property, hooks, and overrides with in-repo AST evidence "
            "are separated into dynamic_callbacks; symbols invoked solely via external config/.ui strings or "
            "out-of-repo dynamic dispatch imports may still appear unreferenced."
        ),
        "summary": summary_dict,
        "offset": eff_offset,
        "total": len(actionable),
        "shown": len(shown_candidates),
        "truncated": has_more,
        "stale": bool(data.get("_stale")),
        "candidates": shown_candidates,
        "unreferenced": shown_unref,
        "test_only": shown_test,
        "dynamic_callbacks": dynamic_callbacks[:lim] if (eff_offset == 0 and not unreviewed_only) else [],
    }
    if has_more:
        res_payload["next_offset"] = eff_offset + len(shown_candidates)
    return res_payload


def format_dead_code_candidates(res: dict[str, Any], lang: str = "en") -> str:
    is_tr = lang == "tr"
    stale = _stale_note(res, lang=lang)
    summary = res.get("summary") or {}
    unref = res.get("unreferenced")
    test_only = res.get("test_only")
    dyn = res.get("dynamic_callbacks")

    # Fallback compatibility if called with a legacy pre-classified dict
    if unref is None and test_only is None:
        cands = res.get("candidates") or []
        lines = [
            f"Deneysel Kullanılmayan Sembol Adayları ({res.get('total', len(cands))}):"
            if is_tr else f"Experimental Unreferenced Symbol Candidates ({res.get('total', len(cands))}):",
        ]
        if res.get("caveat"):
            lines.append(f"Uyarı: {res['caveat']}" if is_tr else f"Warning: {res['caveat']}")
        for c in cands:
            lines.append(f"  {c['symbol_id']} ({c['kind']} @ {c['file']}:{c['line']})")
        return "\n".join(lines) + stale

    unref_list = list(unref or [])
    test_list = list(test_only or [])
    dyn_list = list(dyn or [])
    n_unref = int(summary.get("unreferenced", len(unref_list)))
    n_test = int(summary.get("test_only", len(test_list)))
    n_dyn = int(summary.get("dynamic_or_callback", len(dyn_list)))
    scope_txt = f" [scope={res['target']}]" if res.get("target") else ""

    def _rev_tag(c: dict[str, Any]) -> str:
        if not c.get("verified"):
            return ""
        return f" [incelendi: {c.get('review_code') or 'evet'}]" if is_tr else f" [reviewed: {c.get('review_code') or 'yes'}]"

    if is_tr:
        lines = [
            f"Ölü Kod ve Referans Sınıflandırması{scope_txt}: "
            f"{n_unref} hiç referanssız, {n_test} yalnızca testte, {n_dyn} dinamik/callback (canlı)"
        ]
        if "verified" in summary:
            lines.append(
                f"İnceleme Durumu: {summary.get('verified', 0)} doğrulandı, "
                f"{summary.get('dismissed_ok', 0)} bilinçli/canlı (ok), "
                f"{summary.get('unreviewed', 0)} incelenmemiş aday"
            )
    else:
        lines = [
            f"Dead-Code & Reference Classification{scope_txt}: "
            f"{n_unref} unreferenced, {n_test} test-only, {n_dyn} dynamic/callback (live)"
        ]
        if "verified" in summary:
            lines.append(
                f"Review Status: {summary.get('verified', 0)} verified, "
                f"{summary.get('dismissed_ok', 0)} intentional/live (ok), "
                f"{summary.get('unreviewed', 0)} unreviewed candidate(s)"
            )

    lines.append(
        f"1. Gerçekten Hiç Çağrılmayanlar ({n_unref}):"
        if is_tr else f"1. Truly Unreferenced Symbols ({n_unref}):"
    )
    if not unref_list:
        if n_unref > 0:
            lines.append("  (bu sayfada yok)" if is_tr else "  (not on this page)")
        else:
            lines.append("  (yok)" if is_tr else "  (none)")
    for c in unref_list:
        vis = ("private" if c.get("is_private") else "public") if not is_tr else ("iç/_private" if c.get("is_private") else "açık/public")
        reexp = (
            (f" [yalnızca re-export: {', '.join(c['reexported_in'])}]" if is_tr else f" [re-export only: {', '.join(c['reexported_in'])}]")
            if c.get("reexported_in") else ""
        )
        lines.append(f"  {c['symbol_id']} ({c['kind']}, {vis} @ {c['file']}:{c['line']}){reexp}{_rev_tag(c)}")

    if n_test or test_list:
        lines.append(
            f"2. Üretimde Ölü, Yalnızca Testte Çağrılanlar ({n_test}):"
            if is_tr else f"2. Uncalled in Production — Test-Only ({n_test}):"
        )
        if not test_list and n_test > 0:
            lines.append("  (sonraki sayfalarda)" if is_tr else "  (on subsequent pages)")
        for c in test_list:
            t_refs = ", ".join(c.get("test_callers") or [])
            lines.append(f"  {c['symbol_id']} ({c['kind']} @ {c['file']}:{c['line']}) <- [{t_refs}]{_rev_tag(c)}")

    if (n_dyn or dyn_list) and int(res.get("offset") or 0) == 0 and dyn_list:
        lines.append(
            f"3. Dinamik Referans / Callback / Kanca Olanlar — Canlı ({n_dyn}):"
            if is_tr else f"3. Dynamic Reference / Callback / Hook — Live ({n_dyn}):"
        )
        for c in dyn_list[:25]:
            ev = ", ".join(c.get("evidence") or [])
            lines.append(f"  {c['symbol_id']} ({c['kind']} @ {c['file']}:{c['line']}) -> {ev}")
        if n_dyn > min(25, len(dyn_list)):
            rem = n_dyn - min(25, len(dyn_list))
            lines.append(f"  ... (+{rem} daha)" if is_tr else f"  ... (+{rem} more)")

    if res.get("truncated"):
        nxt = f", next_offset={res['next_offset']}" if res.get("next_offset") is not None else ""
        off = int(res.get("offset") or 0)
        rng = f"{off + 1}..{off + int(res.get('shown') or 0)}" if off > 0 else f"{res['shown']}"
        lines.append(
            f"... [kırpıldı: {res['total']} adayın {rng} dilimi gösteriliyor{nxt}]"
            if is_tr else f"... [truncated at {rng} of {res['total']}{nxt}]"
        )
    lines.append(
        "Not: Yalnızca kod dışı config/.ui metinleriyle veya başka repolardan import edilerek çağrılan açık sembolleri silmeden doğrulayın."
        if is_tr else
        "Note: Verify public symbols that might be loaded via external config/.ui strings or out-of-repo imports before deleting."
    )
    return "\n".join(lines) + stale


def find_orphaned_symbols_in_files(
    data: dict[str, Any],
    project_root: Path,
    changed_files: Iterable[str],
    *,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return ``unreferenced`` + ``test_only`` symbols inside modified non-test ``changed_files``."""
    files = data.get("files") or {}
    prod_changed = {f for f in changed_files if f in files and (files.get(f) or {}).get("role") != "test"}
    if not prod_changed:
        return []
    dc = query_dead_code_candidates(
        data,
        project_root=project_root,
        target_files=prod_changed,
        limit=limit,
    )
    return list(dc.get("candidates") or [])[:limit]
