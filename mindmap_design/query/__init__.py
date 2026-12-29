"""Instant graph queries (callers, callees, deps, file, search, overview, trace, tests_for, subclasses)
and review context.

Split from the former single ``query.py`` module (roadmap A8-c). Every name that was importable from
``mindmap_design.query`` is still re-exported here.
"""

from __future__ import annotations

# Re-exported so existing ``mock.patch("mindmap_design.query.json.loads")`` /
# ``mock.patch("mindmap_design.query.subprocess.run")`` targets keep resolving.
import json  # noqa: F401
import subprocess  # noqa: F401

from ._base import (  # noqa: F401
    _ENTRY_BASENAMES,
    _GRAPH_MEM_CACHE,
    _PY39_STDLIB,
    _SEARCH_PREFIXES,
    _STDLIB_MODULES,
    QUERY_KINDS,
    _clamp_depth,
    _find_definitions,
    _is_cache_fresh,
    _load_json_cached,
    _resolve_file_matches,
    _stale_note,
    _symbol_id,
    load_graph_data,
)
from .basic import (  # noqa: F401
    format_callers_result,
    format_deps_result,
    format_file_result,
    query_callers,
    query_deps,
    query_file,
)
from .dead_code import (  # noqa: F401
    find_orphaned_symbols_in_files,
    format_dead_code_candidates,
    query_dead_code_candidates,
)
from .diff import (  # noqa: F401
    _DIFF_FILE_RE,
    _DIFF_HUNK_RE,
    _parse_unified_diff,
    format_diff_result,
    query_diff,
)
from .dispatch import (  # noqa: F401
    format_query_result,
    run_query,
)
from .overview import (  # noqa: F401
    _internal_package_roots,
    _module_bucket,
    format_overview_result,
    query_overview,
)
from .relations import (  # noqa: F401
    _naming_matches_test,
    format_subclasses_result,
    format_tests_for_result,
    query_subclasses,
    query_tests_for,
)
from .review import (  # noqa: F401
    _extract_hub_contract,
    _read_source_slice,
    format_review_context,
    query_review_context,
)
from .search import (  # noqa: F401
    _parse_search_target,
    _split_path_line,
    format_search_result,
    query_search,
)
from .traverse import (  # noqa: F401
    _build_def_lookup,
    _scope_for_symbol,
    format_callees_result,
    format_trace_result,
    query_callees,
    query_trace,
)

__all__ = [
    "QUERY_KINDS",
    "find_orphaned_symbols_in_files",
    "format_callees_result",
    "format_callers_result",
    "format_dead_code_candidates",
    "format_deps_result",
    "format_diff_result",
    "format_file_result",
    "format_overview_result",
    "format_query_result",
    "format_review_context",
    "format_search_result",
    "format_subclasses_result",
    "format_tests_for_result",
    "format_trace_result",
    "load_graph_data",
    "query_callees",
    "query_callers",
    "query_dead_code_candidates",
    "query_deps",
    "query_diff",
    "query_file",
    "query_overview",
    "query_review_context",
    "query_search",
    "query_subclasses",
    "query_tests_for",
    "query_trace",
    "run_query",
]
