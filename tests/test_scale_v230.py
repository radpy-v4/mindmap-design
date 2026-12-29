"""v2.3.0 tests: 1,000+ file scale, recursive splitting, Unicode slugs, call precision, and CFG fixes."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.config import Config, load_config, slugify  # noqa: E402
from mindmap_design.docs import write_docs  # noqa: E402
from mindmap_design.flow import analyze_python_source  # noqa: E402
from mindmap_design.modules import build_modules, flat_mega_warnings  # noqa: E402
from mindmap_design.query import _GRAPH_MEM_CACHE, format_callers_result, load_graph_data, query_callers  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402
from tests.synthetic_fixture import generate_synthetic_project  # noqa: E402


class ScaleAndModulesV230Tests(unittest.TestCase):
    def test_synthetic_1000_files_scale_splitting_cache_and_memory_hit(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "bigproj"
            out = Path(d) / "out"
            info = generate_synthetic_project(proj, file_count=1020)
            self.assertGreaterEqual(info["total_files"], 1020)

            cfg = load_config(proj)
            g = CodeGraph(cfg).scan()
            self.assertGreaterEqual(len(g.files), 1000)

            # Test files tagged role="test", hidden from default modules, visible when include_tests=True
            self.assertEqual(g.files["tests/test_svc_00.py"]["role"], "test")
            self.assertEqual(g.files["web/src/components/Panel0.test.ts"]["role"], "test")

            mods_default = build_modules(g, cfg)
            default_files = {f for m in mods_default for f in m["files"]}
            self.assertNotIn("tests/test_svc_00.py", default_files)
            self.assertNotIn("web/src/components/Panel0.test.ts", default_files)

            # Subdirectories exceeding max_auto_module_files are recursively split; flat mega warns
            for m in mods_default:
                if m.get("dir") == "src/flat_legacy":
                    self.assertEqual(len(m["files"]), 45)
                else:
                    self.assertLessEqual(len(m["files"]), cfg.max_auto_module_files, m["id"])
            warnings = flat_mega_warnings(mods_default, cfg.max_auto_module_files)
            self.assertTrue(any("Flat Legacy" in w for w in warnings), warnings)

            cfg_with_tests = load_config(proj)
            cfg_with_tests.include_tests = True
            mods_with_tests = build_modules(g, cfg_with_tests)
            self.assertIn("tests/test_svc_00.py", {f for m in mods_with_tests for f in m["files"]})

            # Save compact code_graph.json + sibling scan_cache.json
            graph_path = proj / "mindmap-out" / "code_graph.json"
            g.save(graph_path)
            scan_cache_path = proj / "mindmap-out" / "scan_cache.json"
            self.assertTrue(scan_cache_path.is_file())

            # Compare compact code_graph.json against legacy pretty-printed payload with inline file_calls
            legacy_payload = {
                **json.loads(graph_path.read_text(encoding="utf-8")),
                "file_calls": g._raw_calls,
                "file_idents": g._raw_idents,
            }
            legacy_bytes = len(json.dumps(legacy_payload, ensure_ascii=False, indent=1).encode("utf-8"))
            compact_bytes = graph_path.stat().st_size
            self.assertLessEqual(compact_bytes, legacy_bytes * 0.6)

            # Incremental cache hit on second scan
            g2 = CodeGraph(cfg).scan(cache_path=graph_path)
            self.assertEqual(g2.cache_hits, len(g.files))

            # Consecutive load_graph_data hits in-process memory cache without re-parsing JSON
            _GRAPH_MEM_CACHE.clear()
            first = load_graph_data(project_root=proj)
            self.assertIn("stats", first)
            with mock.patch("mindmap_design.query.json.loads", side_effect=AssertionError("should not re-parse")):
                second = load_graph_data(project_root=proj)
            self.assertEqual(second["root"], first["root"])
            _ = out

            # R5: unified index.html uses single studioData JSON + postMessage and stays below 2.0 MB on 1,020 files
            from mindmap_design.cli import main as cli_main
            with mock.patch("sys.stdout", new=io.StringIO()):
                rc = cli_main(["build", str(proj), "-o", str(out)])
            self.assertEqual(rc, 0)
            self.assertLessEqual((out / "index.html").stat().st_size, 2_000_000)

    def test_unicode_slug_normalization_and_readme_migration(self):
        self.assertEqual(slugify("App — Çekirdek"), "app_cekirdek")
        self.assertEqual(slugify("Başlatıcı Betikler"), "baslatici_betikler")
        self.assertEqual(slugify("Straße Łódź Øresund Æther Þór"), "strasse_lodz_oresund_aether_thor")

        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "çalışan.py").write_text("def run():\n    return 1\n", encoding="utf-8")
            (base / "mindmap.config.json").write_text(
                json.dumps({
                    "modules": [
                        {"title": "Çekirdek Modül", "include": ["*.py"]},
                        {"id": "custom_pinned", "title": "Sabit Şube", "include": ["*.py"]},
                    ]
                }),
                encoding="utf-8",
            )
            cfg = load_config(base)
            g = CodeGraph(cfg).scan()
            mods = build_modules(g, cfg)
            self.assertEqual(mods[0]["id"], "cekirdek_modul")
            self.assertEqual(mods[1]["id"], "custom_pinned")

            docs_dir = base / "docs"
            legacy_dir = docs_dir / "modules" / "ekirdek_mod_l"
            legacy_dir.mkdir(parents=True)
            (legacy_dir / "README.md").write_text("HAND EDITED TR README\n", encoding="utf-8")

            write_docs(g, mods, cfg, docs_dir, refresh_readmes=False)
            migrated = docs_dir / "modules" / "cekirdek_modul" / "README.md"
            self.assertTrue(migrated.is_file())
            self.assertEqual(migrated.read_text(encoding="utf-8"), "HAND EDITED TR README\n")

    def test_unexclude_dirs_and_respect_gitignore(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "src" / "env").mkdir(parents=True)
            (base / "src" / "build").mkdir(parents=True)
            (base / "ignored_dir").mkdir()
            (base / "src" / "env" / "settings.py").write_text("ENV = 1\n", encoding="utf-8")
            (base / "src" / "build" / "helper.py").write_text("BUILD = 1\n", encoding="utf-8")
            (base / "ignored_dir" / "secret.py").write_text("X = 1\n", encoding="utf-8")
            (base / ".gitignore").write_text("ignored_dir/\n", encoding="utf-8")
            (base / "mindmap.config.json").write_text(
                json.dumps({
                    "unexclude_dirs": ["env"],
                    "exclude_dirs": ["!build"],
                    "respect_gitignore": True,
                }),
                encoding="utf-8",
            )
            cfg = load_config(base)
            g = CodeGraph(cfg).scan()
            self.assertIn("src/env/settings.py", g.files)
            self.assertIn("src/build/helper.py", g.files)
            self.assertNotIn("ignored_dir/secret.py", g.files)


class PrecisionAndCfgV230Tests(unittest.TestCase):
    def test_symbol_identity_call_precision_and_stats(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "pkg").mkdir()
            (base / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (base / "pkg" / "mod.py").write_text(
                "def run():\n    return 1\n\nclass Repo:\n    def save(self, x):\n        return x\n",
                encoding="utf-8",
            )
            (base / "classes.py").write_text(
                "from pkg.mod import run as start\nfrom pkg.mod import Repo\n\n"
                "class A:\n"
                "    def save(self):\n        return 1\n"
                "    def work(self):\n        return self.save()\n\n"
                "class B:\n"
                "    def __init__(self, repo: Repo):\n        self.repo = repo\n"
                "    def save(self):\n        return 2\n"
                "    def persist(self):\n        start()\n        self.repo.save(1)\n        unknown_helper()\n        return self.save()\n",
                encoding="utf-8",
            )
            (base / "broken.py").write_text("def bad(:\n    pass\n", encoding="utf-8")

            g = CodeGraph(Config(root=base)).scan()
            self.assertIn("broken.py", g.stats["unparsed_files"])
            self.assertGreaterEqual(g.stats["exact_calls"], 4)
            self.assertGreaterEqual(g.stats["unresolved_calls"], 1)

            # A.save vs B.save callers are cleanly separated by <file>::Class.method
            a_callers = g.callers_by_id["classes.py::A.save"]
            b_callers = g.callers_by_id["classes.py::B.save"]
            self.assertEqual([c["caller"] for c in a_callers], ["A.work"])
            self.assertEqual([c["caller"] for c in b_callers], ["B.persist"])
            self.assertEqual([c["caller"] for c in g.callers_by_id["pkg/mod.py::run"]], ["B.persist"])
            self.assertEqual([c["caller"] for c in g.callers_by_id["pkg/mod.py::Repo.save"]], ["B.persist"])

            # Symbols carry id and end_line
            a_sym = next(s for s in g.files["classes.py"]["symbols"] if s["name"] == "A")
            self.assertEqual(a_sym["id"], "classes.py::A")
            self.assertGreater(a_sym["end_line"], a_sym["line"])

            # format_callers displays exact callers for qualified symbol
            payload = {
                "files": g.files,
                "callers": dict(g.callers),
                "callers_by_id": dict(g.callers_by_id),
                "truncated": {"callers": {}, "callers_by_id": {}},
            }
            out = format_callers_result(query_callers(payload, "A.save"))
            self.assertIn("A.work", out)
            self.assertNotIn("B.persist", out)
            self.assertIn("[exact]", out)

        # Verify sample-shop OrderService -> self.repo.save() & self.payments.charge() are exact
        sample = ROOT / "examples" / "sample-shop"
        sg = CodeGraph(load_config(sample)).scan()
        self.assertTrue(
            any(c["caller"] == "OrderService.place_order" and c["confidence"] == "exact"
                for c in sg.callers_by_id["src/shop/db/repository.py::OrderRepository.save"])
        )
        self.assertTrue(
            any(c["caller"] == "OrderService.place_order" and c["confidence"] == "exact"
                for c in sg.callers_by_id["src/shop/services/payments.py::PaymentGateway.charge"])
        )

    def test_flow_cfg_v230_regressions(self):
        # 1. finally analyzed even when try/except returns
        src_finally = (
            "def f(x):\n"
            "    try:\n"
            "        return x\n"
            "    finally:\n"
            "        try:\n"
            "            cleanup()\n"
            "        except Exception:\n"
            "            pass\n"
        )
        fn_fin = analyze_python_source(src_finally)["functions"][0]
        codes_fin = {f["code"] for f in fn_fin["findings"]}
        self.assertIn("SWALLOWED_EXCEPTION", codes_fin)
        self.assertNotIn("INCONSISTENT_RETURN", codes_fin)
        self.assertTrue(any("cleanup()" in n["label"] for n in fn_fin["nodes"]))

        # 2. Nested closure / decorator wrapper collected
        src_nested = (
            "def outer():\n"
            "    def inner():\n"
            "        try:\n"
            "            work()\n"
            "        except ValueError:\n"
            "            pass\n"
            "    return inner\n"
        )
        fns = {f["name"]: f for f in analyze_python_source(src_nested)["functions"]}
        self.assertIn("outer.inner", fns)
        self.assertIn("SWALLOWED_EXCEPTION", {f["code"] for f in fns["outer.inner"]["findings"]})

        # 3. Unreachable `if False: break` does not hide INFINITE_LOOP_RISK
        src_dead_break = (
            "def loop_dead():\n"
            "    while True:\n"
            "        if False:\n"
            "            break\n"
            "        work()\n"
        )
        codes_dead = {f["code"] for f in analyze_python_source(src_dead_break)["functions"][0]["findings"]}
        self.assertIn("INFINITE_LOOP_RISK", codes_dead)

        # 4. sys.exit() / os._exit() act as terminal exits
        src_exit = (
            "import sys\n"
            "def run_loop(cond):\n"
            "    while True:\n"
            "        if cond:\n"
            "            sys.exit(1)\n"
            "            x = 2\n"
            "def check(v):\n"
            "    if v < 0:\n"
            "        os._exit(1)\n"
            "    return v\n"
        )
        by_name = {f["name"]: f for f in analyze_python_source(src_exit)["functions"]}
        run_codes = {f["code"] for f in by_name["run_loop"]["findings"]}
        chk_codes = {f["code"] for f in by_name["check"]["findings"]}
        self.assertNotIn("INFINITE_LOOP_RISK", run_codes)
        self.assertIn("UNREACHABLE_CODE", run_codes)
        self.assertNotIn("INCONSISTENT_RETURN", chk_codes)

    def test_unified_template_lazy_srcdoc(self):
        uni = (ROOT / "mindmap_design" / "assets" / "unified_template.html").read_text(encoding="utf-8")
        self.assertIn('id="studioData"', uni)
        self.assertIn('"studio:init"', uni)
        self.assertIn("frameMindmap.srcdoc = MINDMAP_HTML", uni)
        self.assertIn("function ensureLoaded(which)", uni)
        self.assertIn("frameArchmap.srcdoc = ARCHMAP_HTML", uni)

    def test_s5_parallel_scan_and_archmap_clustering(self):
        from mindmap_design import scanner as scanner_mod

        sample = ROOT / "examples" / "sample-shop"
        seq = CodeGraph(load_config(sample)).scan()
        with mock.patch.object(scanner_mod, "_PARALLEL_THRESHOLD", 5):
            par = CodeGraph(load_config(sample)).scan()
        self.assertEqual(set(par.files.keys()), set(seq.files.keys()))
        self.assertEqual(par.graph_digest, seq.graph_digest)

        arch = (ROOT / "mindmap_design" / "assets" / "archmap_template.html").read_text(encoding="utf-8")
        self.assertIn("CLUSTER_THRESHOLD = 80", arch)
        self.assertIn("collapsedClusters", arch)
        self.assertIn("function renderClusteredMap()", arch)


if __name__ == "__main__":
    unittest.main()
