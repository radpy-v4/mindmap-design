"""JS/TS regex-parser boundary tests (roadmap A9).

Two groups:
* ``test_supported_*``: constructs the regex parser handles and must keep handling.
* ``test_known_limit_*``: documented blind spots (see docs/reference.md, "JS/TS parser limits").
  They pin today's behaviour so a change is noticed; if you fix one, update the test *and* the doc table.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.config import Config  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def parse(src: str, api_prefixes: list[str] | None = None) -> dict:
    info = {"lang": "typescript", "role": "code", "lines": src.count("\n") + 1, "doc": "", "symbols": [],
            "imports": [], "import_lines": {}, "calls": [], "tables": [], "routes": [], "api_calls": [], "idents": []}
    CodeGraph(Config(root=ROOT, api_prefixes=api_prefixes or []))._parse_js(src, "x.ts", info)
    return info


def symbols(info: dict) -> list[tuple[str, str, int, int]]:
    return [(s["kind"], s["id"].split("::", 1)[1], s["line"], s["end_line"]) for s in info["symbols"]]


def calls(info: dict) -> list[tuple[str, str]]:
    return [(c[0], c[2]) for c in info["calls"]]


class SupportedJsConstructs(unittest.TestCase):
    def test_supported_multiline_parameter_list(self):
        info = parse("export function build(\n  a: number,\n  b: string,\n): Out {\n  return make(a);\n}\n")
        self.assertEqual(symbols(info), [("function", "build", 1, 6)])
        self.assertIn(("make", "build"), calls(info))

    def test_supported_decorated_class_method(self):
        info = parse("class Ctl {\n  @Get('/x')\n  list() {\n    return svc();\n  }\n}\n")
        self.assertEqual(symbols(info), [("class", "Ctl", 1, 6), ("method", "Ctl.list", 3, 5)])
        self.assertIn(("svc", "Ctl.list"), calls(info))

    def test_supported_braces_in_strings_and_regex_do_not_break_scopes(self):
        info = parse("function first() {\n  const s = '}}}';\n  const re = /\\{\\}/g;\n  return go();\n}\n"
                     "function after() { return 1; }\n")
        self.assertEqual(symbols(info), [("function", "first", 1, 5), ("function", "after", 6, 6)])

    def test_supported_imports_require_dynamic_import_and_reexport(self):
        info = parse("import X, { y } from './x';\nconst fs = require('fs');\n"
                     "async function load() { return import('./lazy'); }\nexport * from './barrel';\n")
        self.assertEqual(info["imports"], ["./x", "fs", "./lazy", "./barrel"])
        self.assertEqual(info["reexports"], ["./barrel"])

    def test_supported_multiline_route_and_literal_fetch(self):
        info = parse("router.get(\n  '/users/:id',\n  handler,\n);\nfunction f() { return fetch('/api/items'); }\n",
                     api_prefixes=["/api"])
        self.assertEqual([r["route"] for r in info["routes"]], ["GET /users/:id"])
        self.assertEqual([a["url"] for a in info["api_calls"]], ["/api/items"])

    def test_supported_jsx_component_and_qualified_call_flag(self):
        info = parse("export function App() {\n  return <div>{items.map(i => <Item key={i} />)}</div>;\n}\n")
        self.assertEqual(symbols(info), [("function", "App", 1, 3)])
        self.assertEqual(info["calls"], [["map", 2, "App", 1]])  # 4th element: qualified `obj.map(`

    def test_async_and_default_keywords_are_not_calls(self):
        info = parse("class Store {\n  load = async (id) => {\n    return fetchItem(id);\n  };\n}\n"
                     "export default () => runAll();\n")
        names = [c[0] for c in calls(info)]
        self.assertNotIn("async", names)
        self.assertNotIn("default", names)
        self.assertIn("fetchItem", names)
        self.assertIn("runAll", names)


class KnownJsLimits(unittest.TestCase):
    def test_known_limit_names_shorter_than_three_chars_are_not_calls(self):
        info = parse("function run() {\n  go();\n  f(1);\n  load();\n}\n")
        self.assertEqual(calls(info), [("load", "run")])

    def test_known_limit_template_literal_code_is_parsed_as_code(self):
        info = parse("const s = `\nfunction notReal() {\n  call();\n}\n`;\n")
        self.assertEqual(symbols(info), [("function", "notReal", 2, 4)])

    def test_known_limit_object_shorthand_methods_are_not_symbols(self):
        info = parse("export const api = {\n  load() {\n    return get();\n  },\n};\n")
        self.assertEqual(symbols(info), [])
        self.assertEqual(calls(info), [("load", "<module>"), ("get", "<module>")])

    def test_known_limit_anonymous_default_export_is_not_a_symbol(self):
        self.assertEqual(symbols(parse("export default function () {\n  return run();\n}\n")), [])

    def test_known_limit_generic_arrow_is_not_a_symbol(self):
        self.assertEqual(symbols(parse("export const ident = <T,>(xs: T[]) => xs.map(fn);\n")), [])

    def test_known_limit_class_field_arrow_is_not_a_method(self):
        info = parse("class Store {\n  load = async (id) => {\n    return fetchItem(id);\n  };\n}\n")
        self.assertEqual(symbols(info), [("class", "Store", 1, 5)])
        self.assertIn(("fetchItem", "Store"), calls(info))

    def test_known_limit_ts_interface_type_enum_are_not_symbols(self):
        src = "export interface User { id: string }\nexport type Id = string;\nexport enum Color { Red }\n"
        self.assertEqual(symbols(parse(src)), [])

    def test_known_limit_third_nesting_level_folds_into_parent(self):
        info = parse("function outer() {\n  function mid() {\n    function inner() { return deep(); }\n  }\n}\n")
        self.assertEqual(symbols(info), [("function", "outer", 1, 5), ("method", "outer.mid", 2, 4)])
        self.assertIn(("deep", "outer.mid"), calls(info))

    def test_known_limit_template_url_fetch_is_skipped(self):
        info = parse("async function f(id) { return fetch(`/api/items/${id}`); }\n", api_prefixes=["/api"])
        self.assertEqual(info["api_calls"], [])


if __name__ == "__main__":
    unittest.main()
