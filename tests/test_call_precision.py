"""Caller-precision regression tests (roadmap A1): name-only noise must not leak into impact analysis."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.query import format_query_result, load_graph_data, run_query  # noqa: E402


def _write(proj: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def _callers(proj: Path, symbol: str) -> tuple[dict, list[dict]]:
    data = load_graph_data(project_root=proj)
    res = run_query(data, "callers", symbol)
    calls = [c for g in res.get("groups") or [] for c in g.get("callers") or []]
    return res, calls


class CallPrecisionTests(unittest.TestCase):
    def test_dict_get_is_not_attributed_to_project_get_method(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write(proj, {
                "pkg/repo.py": "class Repo:\n    def get(self, key):\n        return key\n",
                "pkg/util.py": (
                    "def read_cfg(cfg: dict, payload):\n"
                    "    a = cfg.get('a')\n"
                    "    b = payload.get('b')\n"
                    "    return a, b\n"
                ),
            })
            res, calls = _callers(proj, "Repo.get")
            self.assertEqual(calls, [], calls)
            self.assertEqual(res["groups"][0]["ambiguous_hidden"], 2)
            self.assertIn("ambiguous call(s) hidden", format_query_result(res))

    def test_typed_receivers_resolve_exactly(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write(proj, {
                "pkg/__init__.py": "",
                "pkg/repo.py": "class Repo:\n    def get(self, key):\n        return key\n",
                "pkg/svc.py": (
                    "from pkg.repo import Repo\n\n"
                    "def by_local(key):\n"
                    "    repo = Repo()\n"
                    "    return repo.get(key)\n\n"
                    "def by_chain(key):\n"
                    "    return Repo().get(key)\n\n"
                    "def by_closure(key):\n"
                    "    repo = Repo()\n"
                    "    def inner():\n"
                    "        return repo.get(key)\n"
                    "    return inner()\n"
                ),
            })
            _, calls = _callers(proj, "Repo.get")
            lines = sorted(c["line"] for c in calls)
            self.assertEqual(lines, [5, 8, 13], calls)
            self.assertTrue(all(c["confidence"] == "exact" for c in calls), calls)

    def test_builtins_and_external_modules_are_not_project_callers(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write(proj, {
                "pkg/io_helpers.py": "def open(path):\n    return path\n\ndef dumps(obj):\n    return obj\n",
                "pkg/app.py": (
                    "import json\n"
                    "from os.path import join\n\n"
                    "def run(path):\n"
                    "    fh = open(path)\n"
                    "    return json.dumps(join('a', 'b')), fh\n"
                ),
            })
            _, open_calls = _callers(proj, "open")
            _, dumps_calls = _callers(proj, "dumps")
            self.assertEqual(open_calls, [], open_calls)
            self.assertEqual(dumps_calls, [], dumps_calls)
            ov = run_query(load_graph_data(project_root=proj), "overview")
            self.assertGreaterEqual(ov["stats"]["external_calls"], 2)

    def test_unknown_receiver_with_project_specific_name_stays_name_only(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write(proj, {
                "pkg/orders.py": "class OrderService:\n    def place_order(self, x):\n        return x\n",
                "pkg/api.py": "def handler(service, x):\n    return service.place_order(x)\n",
            })
            _, calls = _callers(proj, "place_order")
            self.assertEqual([(c["file"], c["confidence"]) for c in calls], [("pkg/api.py", "name-only")])

    def test_js_bare_function_named_like_builtin_method_is_kept(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write(proj, {
                "web/i18n.js": "export function format(s) {\n  return s;\n}\n",
                "web/app.js": (
                    "import { format } from './i18n';\n"
                    "export function render(x, cfg) {\n"
                    "  const a = format(x);\n"
                    "  const b = cfg.format(x);\n"
                    "  return a + b;\n"
                    "}\n"
                ),
            })
            res, calls = _callers(proj, "format")
            self.assertEqual([(c["file"], c["line"]) for c in calls], [("web/app.js", 3)], calls)
            self.assertEqual(res["groups"][0]["ambiguous_hidden"], 1)

    def test_same_named_methods_group_by_definition_without_exact_calls(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write(proj, {
                "pkg/a.py": "class A:\n    def frobnicate(self):\n        return 1\n",
                "pkg/b.py": "class B:\n    def frobnicate(self):\n        return 2\n",
                "pkg/use.py": "def go(x):\n    return x.frobnicate()\n",
            })
            res, _ = _callers(proj, "frobnicate")
            self.assertTrue(res["uses_id_index"])
            self.assertEqual(sorted(g["label"] for g in res["groups"]), ["pkg/a.py::A.frobnicate", "pkg/b.py::B.frobnicate"])

    def test_exact_callers_survive_name_only_truncation(self):
        from mindmap_design.scanner import MAX_CALLERS_PER_SYMBOL

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            files = {
                "pkg/__init__.py": "",
                "pkg/svc.py": "class Svc:\n    def execute(self):\n        return 1\n",
                # alphabetically first: fills the bucket with name-only calls
                "pkg/a_noise.py": "".join(
                    f"def n{i}(x):\n    return x.execute()\n\n" for i in range(MAX_CALLERS_PER_SYMBOL + 5)
                ),
                "pkg/z_real.py": "from pkg.svc import Svc\n\ndef real():\n    return Svc().execute()\n",
            }
            _write(proj, files)
            data = load_graph_data(project_root=proj)
            bucket = data["callers"]["execute"]
            self.assertEqual(len(bucket), MAX_CALLERS_PER_SYMBOL)
            self.assertIn(("pkg/z_real.py", "exact"), [(c["file"], c["confidence"]) for c in bucket])


if __name__ == "__main__":
    unittest.main()
