"""``run_query`` / ``format_query_result`` dispatcher over all query kinds."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._base import QUERY_KINDS, _clamp_depth
from .basic import format_callers_result, format_deps_result, format_file_result, query_callers, query_deps, query_file
from .dead_code import format_dead_code_candidates, query_dead_code_candidates
from .overview import format_overview_result, query_overview
from .relations import format_subclasses_result, format_tests_for_result, query_subclasses, query_tests_for
from .search import format_search_result, query_search
from .traverse import format_callees_result, format_trace_result, query_callees, query_trace

# --------------------------------------------------------------------------- dispatcher


def run_query(
    data: dict[str, Any],
    kind: str,
    target: str | None = None,
    *,
    limit: int = 40,
    depth: int | None = None,
    project_root: Path | None = None,
    offset: int = 0,
    reviews: list[dict[str, Any]] | None = None,
    unreviewed_only: bool = False,
) -> dict[str, Any]:
    if kind not in QUERY_KINDS:
        raise ValueError(f"unknown query kind '{kind}'; expected one of {', '.join(QUERY_KINDS)}")
    if kind == "overview":
        return query_overview(data, target=target, limit=limit)
    if kind == "dead_code":
        return query_dead_code_candidates(
            data,
            project_root=project_root,
            target=target,
            reviews=reviews,
            unreviewed_only=unreviewed_only,
            offset=offset,
            limit=limit,
            kind_label="dead_code",
        )
    if not target or not str(target).strip():
        raise ValueError(f"'target' is required for kind='{kind}'")
    t = str(target)
    if kind == "callers":
        return query_callers(data, t, limit=limit)
    if kind == "deps":
        return query_deps(data, t)
    if kind == "file":
        return query_file(data, t)
    if kind == "search":
        return query_search(data, t, limit=limit)
    if kind == "callees":
        return query_callees(data, t, depth=_clamp_depth(depth, 1), limit=limit)
    if kind == "trace":
        return query_trace(data, t, depth=_clamp_depth(depth, 3), limit=limit)
    if kind == "tests_for":
        return query_tests_for(data, t, limit=limit)
    return query_subclasses(data, t, limit=limit)


def format_query_result(result: dict[str, Any], lang: str = "en") -> str:
    kind = result.get("kind")
    if kind == "callers":
        return format_callers_result(result, lang=lang)
    if kind == "deps":
        return format_deps_result(result, lang=lang)
    if kind == "file":
        return format_file_result(result, lang=lang)
    if kind == "search":
        return format_search_result(result, lang=lang)
    if kind == "overview":
        return format_overview_result(result, lang=lang)
    if kind == "callees":
        return format_callees_result(result, lang=lang)
    if kind == "trace":
        return format_trace_result(result, lang=lang)
    if kind == "tests_for":
        return format_tests_for_result(result, lang=lang)
    if kind == "subclasses":
        return format_subclasses_result(result, lang=lang)
    if kind in ("dead_code", "dead_code_candidates"):
        return format_dead_code_candidates(result, lang=lang)
    raise ValueError(f"unknown query result kind: {kind}")
