import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.autospec import build_arch_spec  # noqa: E402
from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import ConfigError, load_config  # noqa: E402
from mindmap_design.docs import write_docs  # noqa: E402
from mindmap_design.flow import analyze_project, analyze_python_source  # noqa: E402
from mindmap_design.modules import build_modules, unmatched_patterns  # noqa: E402
from mindmap_design.outline import build_outline, clean  # noqa: E402
from mindmap_design.parser import MarkdownMindMapParser  # noqa: E402
from mindmap_design.render import build_archmap, build_mindmap, load_reviews, validate_spec  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402

SAMPLE = ROOT / "examples" / "sample-shop"


def write(base: Path, files: dict) -> None:
    for rel, text in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli_main(argv)
    return rc, out.getvalue(), err.getvalue()


def scan(path: Path, **cfg) -> CodeGraph:
    config = load_config(path)
    for k, v in cfg.items():
        setattr(config, k, v)
    return CodeGraph(config).scan()


class ParserTests(unittest.TestCase):
    def test_markdown_hierarchy_and_citation(self):
        root = MarkdownMindMapParser().parse_markdown(
            "# Central Topic\n\n## Branch\n- First leaf\n  > A grounded citation\n  - Nested leaf\n")
        self.assertEqual(root.label, "Central Topic")
        leaf = root.children[0].children[0]
        self.assertEqual(leaf.citation, "A grounded citation")
        self.assertEqual(leaf.children[0].label, "Nested leaf")

    def test_accent_tag_is_removed_from_label(self):
        root = MarkdownMindMapParser().parse_markdown("# Central\n\n## Important #critical\n")
        self.assertEqual(root.children[0].label, "Important")
        self.assertTrue(root.children[0].accent)

    def test_english_and_turkish_relations(self):
        root = MarkdownMindMapParser().parse_markdown("# R\n## A\n[Related: B]\n[İlişki: C]\n## B\n")
        self.assertEqual(root.children[0].relations, ["B", "C"])


class ScannerTests(unittest.TestCase):
    def test_python_symbols_imports_and_routes(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "pkg/__init__.py": "",
                "pkg/models.py": '"""Models."""\nclass User:\n    """A user."""\n    def save(self):\n        pass\n',
                "pkg/api.py": ("from pkg.models import User\n\n@app.get('/users')\ndef users():\n"
                               "    '''List users.'''\n    return User()\n"),
            })
            g = scan(base)
            api = g.files["pkg/api.py"]
            self.assertEqual(api["routes"][0]["route"], "GET /users")
            self.assertIn(("pkg/api.py", "pkg/models.py"), g.edges)
            kinds = {(s["name"], s["kind"]) for s in g.files["pkg/models.py"]["symbols"]}
            self.assertEqual(kinds, {("User", "class"), ("save", "method")})

    def test_relative_and_js_imports_resolve(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "a/x.py": "from . import y\n", "a/y.py": "VALUE = 1\n",
                "web/index.ts": "import { f } from './lib/util';\nexport const g = () => f();\n",
                "web/lib/util.ts": "export function f() { return 1; }\n",
            })
            g = scan(base)
            self.assertIn(("a/x.py", "a/y.py"), g.edges)
            self.assertIn(("web/index.ts", "web/lib/util.ts"), g.edges)

    def test_sql_tables_detected_from_schema(self):
        g = scan(SAMPLE)
        self.assertEqual(g.files["src/shop/db/repository.py"]["tables"], ["order_items", "orders"])

    def test_excluded_dirs_and_syntax_errors_are_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {"node_modules/x.js": "function a(){}", "ok.py": "def ok(): pass\n", "bad.py": "def (:\n"})
            g = scan(base)
            self.assertIn("ok.py", g.files)
            self.assertNotIn("node_modules/x.js", g.files)
            self.assertEqual(g.files["bad.py"]["symbols"], [])


class ModuleTests(unittest.TestCase):
    def test_auto_grouping_descends_into_wrapper_directories(self):
        g = scan(SAMPLE)
        titles = {m["title"] for m in build_modules(g, g.cfg)}
        self.assertTrue({"API", "Services", "Domain", "DB", "Web"} <= titles, titles)
        self.assertNotIn("Tests", titles)
        g.cfg.include_tests = True
        titles_with_tests = {m["title"] for m in build_modules(g, g.cfg)}
        self.assertIn("Tests", titles_with_tests)

    def test_configured_modules_and_unclaimed_files(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {"a/one.py": "x=1\n", "a/skip.py": "z=3\n", "b/two.py": "y=2\n",
                         "mindmap.config.json": json.dumps({
                             "modules": [{"title": "Alpha", "include": ["a/*"], "exclude": ["a/skip.py"]},
                                         {"title": "Empty", "include": ["missing/*"]}]
                         })})
            g = scan(base)
            mods = build_modules(g, g.cfg)
            self.assertEqual([m["title"] for m in mods], ["Alpha", "Shared & Unassigned"])
            self.assertEqual(mods[0]["files"], ["a/one.py"])
            self.assertEqual(sorted(mods[1]["files"]), ["a/skip.py", "b/two.py"])
            warnings = unmatched_patterns(g, g.cfg)
            self.assertEqual(len(warnings), 1)
            self.assertIn("missing/*", warnings[0])


class ConfigTests(unittest.TestCase):
    def _load(self, data):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "mindmap.config.json").write_text(json.dumps(data), encoding="utf-8")
            return load_config(Path(d))

    def test_unknown_key_is_rejected(self):
        with self.assertRaises(ConfigError):
            self._load({"nmae": "typo"})

    def test_paths_cannot_escape_project(self):
        with self.assertRaises(ConfigError):
            self._load({"include": ["../secrets"]})
        with self.assertRaises(ConfigError):
            self._load({"schema_files": ["/etc/passwd"]})
        with self.assertRaises(ConfigError):
            self._load({"schema_files": ["\\etc\\passwd"]})

    def test_common_rules_and_layer_backslash_normalization(self):
        cfg = self._load({
            "common_rules": ["Never query SQL in UI", "  "],
            "layers": [{"name": "API", "match": ["src\\api\\*"]}],
        })
        self.assertEqual(cfg.common_rules, ["Never query SQL in UI"])
        self.assertEqual(cfg.layers[0]["match"], ["src/api/*"])

    def test_module_needs_title_and_include(self):
        with self.assertRaises(ConfigError):
            self._load({"modules": [{"title": "x"}]})


class OutlineTests(unittest.TestCase):
    def test_clean_neutralises_markdown_syntax(self):
        self.assertNotIn("#", clean("tag #critical here"))
        self.assertNotIn("[", clean("[Related: x]"))
        self.assertNotIn("\n", clean("a\nb"))

    def test_outline_round_trips_through_parser(self):
        g = scan(SAMPLE)
        cfg = g.cfg
        cfg.name = "Sample"
        text = build_outline(g, build_modules(g, cfg), cfg)
        root = MarkdownMindMapParser().parse_markdown(text)
        self.assertEqual(root.label, "Sample")
        self.assertGreaterEqual(len(root.children), 6)
        self.assertTrue(any(n.citation for m in root.children for n in m.children))


class RenderTests(unittest.TestCase):
    EVIL = "</script><script>window.__pwned=1</script>"

    def test_mindmap_escapes_title_and_data(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "m.md"
            src.write_text(f"# Root\n## Branch\n- Leaf\n  > {self.EVIL}\n", encoding="utf-8")
            html = build_mindmap(src, Path(d) / "m.html", title=f"T {self.EVIL}").read_text(encoding="utf-8")
            self.assertNotIn(self.EVIL, html)
            self.assertNotIn("<script>window.__pwned", html)

    def test_archmap_escapes_everything_and_repairs_spec(self):
        spec = {"system_name": self.EVIL, "zones": [], "nodes": [
            {"id": "a", "title": self.EVIL, "zone_id": "missing", "file": "f"}],
            "edges": [{"from": "a", "to": "ghost"}]}
        with tempfile.TemporaryDirectory() as d:
            html = build_archmap(spec, Path(d) / "a.html").read_text(encoding="utf-8")
        self.assertNotIn(self.EVIL, html)
        fixed = validate_spec(spec)
        self.assertEqual(fixed["nodes"][0]["zone_id"], "unassigned")
        self.assertEqual(fixed["edges"], [])

    def test_template_placeholders_are_all_filled(self):
        g = scan(SAMPLE)
        spec = build_arch_spec(g, build_modules(g, g.cfg), g.cfg)
        with tempfile.TemporaryDirectory() as d:
            html = build_archmap(spec, Path(d) / "a.html").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"__(TITLE|LANG|SYSTEM_NAME|VERSION|ARCH_DATA_JSON)__", html))
        self.assertNotIn("googleapis", html)  # fully offline


class EndToEndTests(unittest.TestCase):
    def test_cli_build_on_sample_project(self):
        with tempfile.TemporaryDirectory() as d:
            code, stdout, _ = _run_cli(["build", str(SAMPLE), "-o", d, "--docs", "--cache"])
            self.assertEqual(code, 0)
            self.assertIn("Scanned", stdout)
            for name in ("architecture.html", "index.html", "code_graph.json", "docs/README.md"):
                self.assertTrue((Path(d) / name).exists(), name)
            self.assertFalse((Path(d) / "mindmap.html").exists())
            self.assertFalse((Path(d) / "mindmap.md").exists())
            code_mm, _, _ = _run_cli(["build", str(SAMPLE), "-o", d, "--mindmap", "--cache"])
            self.assertEqual(code_mm, 0)
            self.assertTrue((Path(d) / "mindmap.html").exists())
            self.assertTrue((Path(d) / "mindmap.md").exists())

    def test_shorthand_and_empty_project(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as empty:
            rc_ok, out_ok, _ = _run_cli([str(SAMPLE), "-o", d])
            self.assertEqual(rc_ok, 0)
            self.assertIn("Scanned", out_ok)
            rc_empty, _, err_empty = _run_cli(["build", empty, "-o", d])
            self.assertEqual(rc_empty, 1)
            self.assertIn("no source files found", err_empty)

    def test_turkish_ui_language(self):
        with tempfile.TemporaryDirectory() as d:
            rc, _, _ = _run_cli(["build", str(SAMPLE), "-o", d, "--lang", "tr", "--mindmap"])
            self.assertEqual(rc, 0)
            self.assertIn('lang="tr"', (Path(d) / "architecture.html").read_text(encoding="utf-8"))
            self.assertIn("📋 Denetim Raporu", (Path(d) / "index.html").read_text(encoding="utf-8"))
            self.assertIn("modül", (Path(d) / "mindmap.md").read_text(encoding="utf-8"))

    def test_html_contains_ai_context_buttons(self):
        with tempfile.TemporaryDirectory() as d:
            rc, _, _ = _run_cli(["build", str(SAMPLE), "-o", d, "--mindmap"])
            self.assertEqual(rc, 0)
            mm = (Path(d) / "mindmap.html").read_text(encoding="utf-8")
            am = (Path(d) / "architecture.html").read_text(encoding="utf-8")
            idx = (Path(d) / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="btnCopyContext"', mm)
            self.assertIn('id="btnCopyArchContext"', am)
            self.assertIn('id="frameReport"', idx)
            self.assertIn("btnHeaderCopyPrompt", idx)

    def test_four_file_docs_preserve_readme_unless_refreshed(self):
        g = scan(SAMPLE)
        g.cfg.common_rules = ["Keep layers decoupled"]
        mods = build_modules(g, g.cfg)
        with tempfile.TemporaryDirectory() as d:
            docs_dir = Path(d) / "docs"
            write_docs(g, mods, g.cfg, docs_dir)
            self.assertTrue((docs_dir / "README.md").exists())
            db_mod = next(m for m in mods if any(g.files[f]["tables"] for f in m["files"]))
            mod_dir = docs_dir / "modules" / db_mod["id"]
            for fname in ("README.md", "files.md", "graph.md", "schema.md"):
                self.assertTrue((mod_dir / fname).exists(), fname)
            self.assertIn("CREATE TABLE", (mod_dir / "schema.md").read_text(encoding="utf-8"))
            self.assertIn("Keep layers decoupled", (mod_dir / "README.md").read_text(encoding="utf-8"))

            (mod_dir / "README.md").write_text("CUSTOM HAND EDITED\n", encoding="utf-8")
            write_docs(g, mods, g.cfg, docs_dir, refresh_readmes=False)
            self.assertEqual((mod_dir / "README.md").read_text(encoding="utf-8"), "CUSTOM HAND EDITED\n")
            write_docs(g, mods, g.cfg, docs_dir, refresh_readmes=True)
            self.assertNotEqual((mod_dir / "README.md").read_text(encoding="utf-8"), "CUSTOM HAND EDITED\n")

    def test_docs_turkish_output(self):
        g = scan(SAMPLE, lang="tr")
        mods = build_modules(g, g.cfg)
        with tempfile.TemporaryDirectory() as d:
            docs_dir = Path(d) / "docs"
            write_docs(g, mods, g.cfg, docs_dir)
            self.assertIn("Mimari Dokümantasyon Merkezi", (docs_dir / "README.md").read_text(encoding="utf-8"))

    def test_query_cli_callers_deps_and_file(self):
        import io
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory() as d:
            rc_b, _, _ = _run_cli(["build", str(SAMPLE), "-o", d, "--cache"])
            self.assertEqual(rc_b, 0)
            graph_file = str(Path(d) / "code_graph.json")
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli_main(["query", "deps", "repository.py", "-g", graph_file])
            self.assertEqual(code, 0)
            self.assertIn("File: src/shop/db/repository.py", buf.getvalue())

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                code2 = cli_main(["query", "file", "repository.py", "-p", str(SAMPLE)])
            self.assertEqual(code2, 0)
            self.assertIn("Tables:", buf2.getvalue())

            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                code3 = cli_main(["query", "callers", "Order", "-g", graph_file, "--limit", "1"])
            self.assertEqual(code3, 0)
            self.assertIn("[truncated: showing 1 of", buf3.getvalue())

    def test_merge_cli_and_unified_escaping(self):
        evil = "</script><script>window.__pwned=1</script>"
        with tempfile.TemporaryDirectory() as d:
            md_path = Path(d) / "o.md"
            spec_path = Path(d) / "s.json"
            out_path = Path(d) / "unified.html"
            md_path.write_text(f"# Root\n## Branch\n- Leaf\n  > {evil}\n", encoding="utf-8")
            spec_path.write_text(json.dumps({
                "system_name": f"Sys {evil}", "lang": "tr",
                "zones": [{"id": "z1", "name": "Z", "subtitle": "", "color": "#38BDF8"}],
                "nodes": [{"id": "n1", "zone_id": "z1", "title": "Node", "file": "a.py"}],
                "edges": [],
            }), encoding="utf-8")
            code, _, _ = _run_cli(["merge", str(md_path), str(spec_path), "-o", str(out_path), "--lang", "tr", "-t", f"T {evil}"])
            self.assertEqual(code, 0)
            html = out_path.read_text(encoding="utf-8")
            self.assertIn('lang="tr"', html)
            self.assertIn('id="frameMindmap"', html)
            self.assertIn('id="frameArchmap"', html)
            self.assertIn('id="frameFlow"', html)
            self.assertNotIn(evil, html)
            self.assertIsNone(re.search(r"__(TITLE|LANG|MINDMAP_HTML_JSON|ARCHMAP_HTML_JSON|FLOW_HTML_JSON)__", html))


class FlowTests(unittest.TestCase):
    def test_cfg_and_all_static_findings(self):
        src = '''
def risky(x):
    if x > 0:
        return 1
        y = 2
    elif x < 0:
        try:
            z = 1 / x
        except ZeroDivisionError:
            pass
    if x == 99:
        while True:
            x += 1

def deep_and_complex(a, b, c, d, e):
    if a:
        if b:
            if c:
                if d:
                    return 1
    if e and a or b:
        pass
    for i in range(3):
        if i == 1:
            continue
        if i == 2:
            break
    if a:
        return 2
    if b:
        return 3
    if c:
        return 4
    if d:
        return 5
    if e:
        return 6
    return 0
'''
        data = analyze_python_source(src, filename="sample.py", lang="tr")
        by_name = {f["name"]: f for f in data["functions"]}
        risky_codes = {f["code"] for f in by_name["risky"]["findings"]}
        self.assertTrue({"UNREACHABLE_CODE", "SWALLOWED_EXCEPTION", "INCONSISTENT_RETURN", "INFINITE_LOOP_RISK"} <= risky_codes, risky_codes)

        deep_codes = {f["code"] for f in by_name["deep_and_complex"]["findings"]}
        self.assertTrue({"DEEP_NESTING", "HIGH_COMPLEXITY"} <= deep_codes, deep_codes)
        kinds = {n["kind"] for n in by_name["risky"]["nodes"]}
        self.assertTrue({"start", "end", "decision", "loop", "try", "except", "dead", "return"} <= kinds, kinds)

    def test_flow_cli_html_and_json(self):
        import io
        from contextlib import redirect_stdout
        checkout = SAMPLE / "src" / "shop" / "services" / "orders.py"
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["flow", str(checkout), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertGreaterEqual(len(payload["functions"]), 1)

        with tempfile.TemporaryDirectory() as d:
            out_html = Path(d) / "flow.html"
            code2, flow_out, _ = _run_cli(["flow", str(checkout), "-o", str(out_html), "--lang", "tr"])
            self.assertEqual(code2, 0)
            self.assertIn("Flow map", flow_out)
            html = out_html.read_text(encoding="utf-8")
            self.assertIn('lang="tr"', html)
            self.assertIn('id="btnCopyBugPrompt"', html)
            self.assertIsNone(re.search(r"__(TITLE|LANG|FLOW_DATA_JSON)__", html))
            self.assertNotIn("googleapis", html)

    def test_project_hotspots_and_merge_with_flow(self):
        g = scan(SAMPLE)
        hot, _ = analyze_project(SAMPLE, list(g.files.keys()), max_functions=5, lang="tr")
        self.assertTrue(hot["multi_file"])
        self.assertGreaterEqual(len(hot["functions"]), 1)
        self.assertTrue(all("file" in f and "code_slice" in f for f in hot["functions"]))

        orders = SAMPLE / "src" / "shop" / "services" / "orders.py"
        with tempfile.TemporaryDirectory() as d:
            md_path = Path(d) / "o.md"
            spec_path = Path(d) / "s.json"
            out_path = Path(d) / "studio.html"
            md_path.write_text("# Root\n## Branch\n- Leaf\n", encoding="utf-8")
            spec_path.write_text(json.dumps({
                "system_name": "Sys", "lang": "tr",
                "zones": [{"id": "z1", "name": "Z", "subtitle": "", "color": "#38BDF8"}],
                "nodes": [{"id": "n1", "zone_id": "z1", "title": "Orders", "file": "src/shop/services/orders.py"}],
                "edges": [],
            }), encoding="utf-8")
            code, _, _ = _run_cli(["merge", str(md_path), str(spec_path), "--flow", str(orders), "-o", str(out_path), "--lang", "tr"])
            self.assertEqual(code, 0)
            html = out_path.read_text(encoding="utf-8")
            self.assertIn("FLOW-MAP", html)
            self.assertIn("btnStudioTheme", html)

    def test_flow_template_code_pane_toggle_and_splitter(self):
        orders = SAMPLE / "src" / "shop" / "services" / "orders.py"
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            flow_en = base / "flow_en.html"
            flow_tr = base / "flow_tr.html"
            self.assertEqual(_run_cli(["flow", str(orders), "-o", str(flow_en), "--lang", "en"])[0], 0)
            self.assertEqual(_run_cli(["flow", str(orders), "-o", str(flow_tr), "--lang", "tr"])[0], 0)

            for path in (flow_en, flow_tr):
                html = path.read_text(encoding="utf-8")
                for marker in (
                    'id="btnToggleCode"',
                    'aria-controls="codePane"',
                    'aria-pressed="true"',
                    'id="paneSplitter"',
                    'role="separator"',
                    'id="codePane"',
                    'id="pillRisks"',
                    ".workspace.code-hidden",
                    "--code-pane-width",
                    "function toggleCodePane",
                    "function setCodePaneHidden",
                    "function setCodePaneWidth",
                    "function refitFlow",
                    '"dblclick"',
                    '"studio:toggle-code-pane"',
                    "Code Panel",
                    "Hide code panel (P)",
                    "Kod Paneli",
                    "Kod panelini gizle (P)",
                ):
                    self.assertIn(marker, html)
                self.assertIsNone(re.search(r"__(TITLE|LANG|FLOW_DATA_JSON|REVIEWS_JSON)__", html))
                self.assertNotIn("googleapis", html)

            studio_dir = base / "studio"
            self.assertEqual(_run_cli(["build", str(SAMPLE), "-o", str(studio_dir), "--lang", "tr"])[0], 0)
            studio_html = (studio_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("studio:toggle-code-pane", studio_html)


class EdgeCaseTests(unittest.TestCase):
    def test_unicode_turkish_emoji_and_cjk_everywhere(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "şube/çalışan.py": '"""Çalışan yönetim modülü 🚀."""\ndef maaş_hesapla():\n    """日本語テスト"""\n    return 42\n',
            })
            out_dir = base / "out"
            code, _, _ = _run_cli(["build", str(base), "-o", str(out_dir), "--docs", "--lang", "tr", "--mindmap"])
            self.assertEqual(code, 0)
            for fname in ("mindmap.html", "architecture.html", "index.html"):
                html = (out_dir / fname).read_text(encoding="utf-8")
                self.assertIn("btnExportSvg", html)
                self.assertIn("maaş_hesapla", html)
            arch_html = (out_dir / "architecture.html").read_text(encoding="utf-8")
            for required_id in ("bridgeTableLayer", "bridgeApiLayer", "mstLayer", "ghostLayer", "overlayControls"):
                self.assertIn(required_id, arch_html)
            self.assertNotIn("currentY", arch_html)
            self.assertLess(arch_html.index("archMeasureCtx"), arch_html.index("fitArchText("))
            dom_ids = set(re.findall(r'id="([A-Za-z0-9_-]+)"', arch_html))
            dynamic_ids = {
                "toggleBridgeTable", "toggleBridgeApi", "toggleDiagSpof", "toggleDiagBottleneck",
                "toggleDiagMst", "toggleDiagGhosts", "btnDiagnosticsMode", "diagMetricsPill",
            }
            for used_id in re.findall(r'getElementById\("([A-Za-z0-9_-]+)"\)', arch_html):
                if used_id in dynamic_ids:
                    continue
                self.assertIn(used_id, dom_ids, f"missing DOM id={used_id!r} in architecture.html")
            self.assertNotIn("https://cdn.", arch_html)
            self.assertNotIn("http://cdn.", arch_html)

    def test_malformed_inputs_do_not_crash_unexpectedly(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            # Invalid UTF-8 bytes in a Python source file
            bad_bytes = base / "corrupt.py"
            bad_bytes.write_bytes(b"\xff\xfe# broken bytes\ndef ok():\n    return 1\n")
            g = scan(base)
            self.assertIn("corrupt.py", g.files)

            # Corrupt JSON config raises ConfigError
            (base / "mindmap.config.json").write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_config(base)

            # Syntax error in mindmap flow fails cleanly (exit 1, no traceback crash)
            syntax_err = base / "bad_syntax.py"
            syntax_err.write_text("def broken(:\n    pass\n", encoding="utf-8")
            rc_syn, _, err_syn = _run_cli(["flow", str(syntax_err)])
            self.assertEqual(rc_syn, 1)
            self.assertIn("invalid syntax", err_syn)

            # Empty Markdown outline falls back to Central Topic
            root = MarkdownMindMapParser().parse_markdown("   \n\n")
            self.assertEqual(root.label, "Central Topic")

    def test_reviews_and_bidirectional_navigation_buttons(self):
        evil = "</script><script>window.__pwned=1</script>"
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            reviews_file = base / "reviews.json"
            reviews_file.write_text(json.dumps([{
                "target": "OrderService",
                "file": "src/shop/services/orders.py",
                "line": 12,
                "verdict": "risk",
                "title": f"Review {evil}",
                "explanation": "Check transaction boundary",
                "suggestion": "Wrap in transaction",
            }]), encoding="utf-8")
            loaded = load_reviews(reviews_file)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]["verdict"], "risk")

            out_dir = base / "out"
            code, _, _ = _run_cli(["build", str(SAMPLE), "-o", str(out_dir), "--reviews", str(reviews_file), "--lang", "tr", "--mindmap"])
            self.assertEqual(code, 0)
            mm = (out_dir / "mindmap.html").read_text(encoding="utf-8")
            am = (out_dir / "architecture.html").read_text(encoding="utf-8")
            idx = (out_dir / "index.html").read_text(encoding="utf-8")
            rep_html_path = base / "audit_tr.html"
            self.assertEqual(_run_cli(["report", str(reviews_file), "-o", str(rep_html_path), "--title", "Sample Shop", "--lang", "tr"])[0], 0)
            rep_html = rep_html_path.read_text(encoding="utf-8")
            for html in (mm, am, idx, rep_html):
                self.assertNotIn(evil, html)
                self.assertIsNone(re.search(r"(\{\{REVIEWS_JSON\}\}|__REVIEWS_JSON__|__REPORT_DATA_JSON__)", html))
            self.assertIn("Denetim Şeffaflığı", rep_html)
            self.assertIn('id="btnOpenArch"', mm)
            self.assertIn('id="btnArchOpenMindmap"', am)
            self.assertIn("btnFlowOpenMindmap", idx)
            self.assertIn("btnFlowOpenArch", idx)

            rep_path = base / "audit_tr.md"
            self.assertEqual(_run_cli(["report", str(reviews_file), "-o", str(rep_path), "--title", "Sample Shop", "--lang", "tr"])[0], 0)
            rep_text = rep_path.read_text(encoding="utf-8")
            self.assertIn("Öncelikli Hata, Kural İhlali ve Çözüm Planı", rep_text)
            self.assertIn("F-01", rep_text)
            self.assertIn("🟡 Orta", rep_text)

            rep_en = base / "audit_en.md"
            reviews_file.write_text(json.dumps([
                {"code": "LOCK-01", "target": "fn_a", "file": "a.py", "line": 10, "verdict": "bug",
                 "title": "Real bug", "explanation": "Why", "suggestion": "Fix",
                 "before": "x = 1", "after": "x = 2"},
                {"target": "fn_b", "file": "b.py", "line": 20, "verdict": "ok",
                 "title": "Intentional", "explanation": "Safe"},
            ]), encoding="utf-8")
            self.assertEqual(_run_cli(["report", str(reviews_file), "-o", str(rep_en), "--lang", "en"])[0], 0)
            en_text = rep_en.read_text(encoding="utf-8")
            self.assertIn("LOCK-01", en_text)
            self.assertIn("```python", en_text)
            self.assertIn("Verified Intentional", en_text)

    def test_skill_markdown_references_exist(self):
        skill_dir = ROOT / "skills" / "mindmap-design"
        skill_md = skill_dir / "SKILL.md"
        self.assertTrue(skill_md.is_file())
        text = skill_md.read_text(encoding="utf-8")
        refs = re.findall(r"\((references/[^)]+\.md)\)", text)
        self.assertGreaterEqual(len(refs), 3)
        for rel in refs:
            self.assertTrue((skill_dir / rel).is_file(), f"Missing skill reference: {rel}")

    def test_packaged_skill_matches_source_and_install_skill_cli(self):
        from mindmap_design.cli import SKILL_FILES

        src_dir = ROOT / "skills" / "mindmap-design"
        pkg_dir = ROOT / "mindmap_design" / "assets" / "skill"
        src_rels = {p.relative_to(src_dir).as_posix() for p in src_dir.rglob("*") if p.is_file()}
        pkg_rels = {p.relative_to(pkg_dir).as_posix() for p in pkg_dir.rglob("*") if p.is_file()}
        self.assertEqual(src_rels, set(SKILL_FILES))
        self.assertEqual(pkg_rels, set(SKILL_FILES))
        for rel in SKILL_FILES:
            self.assertEqual((src_dir / rel).read_text(encoding="utf-8"), (pkg_dir / rel).read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Custom parent dir installs into <tmp>/mindmap-design/
            rc1, out1, _ = _run_cli(["install-skill", tmp])
            self.assertEqual(rc1, 0)
            self.assertIn("Installed mindmap-design skill", out1)
            for rel in SKILL_FILES:
                self.assertTrue((Path(tmp) / "mindmap-design" / rel).is_file())

            # 2. Dir already named mindmap-design does not double-nest
            direct = Path(tmp) / "custom" / "mindmap-design"
            self.assertEqual(_run_cli(["install-skill", str(direct)])[0], 0)
            self.assertTrue((direct / "SKILL.md").is_file())
            self.assertFalse((direct / "mindmap-design").exists())

            # 3. --agent antigravity --global targets ~/.gemini/config/skills/mindmap-design
            fake_home = Path(tmp) / "home"
            with mock.patch.object(Path, "home", return_value=fake_home):
                self.assertEqual(_run_cli(["install-skill", "--agent", "antigravity", "--global"])[0], 0)
            for rel in SKILL_FILES:
                self.assertTrue((fake_home / ".gemini" / "config" / "skills" / "mindmap-design" / rel).is_file())

    def test_wave1_parser_flow_scanner_and_query_regressions(self):
        # 1. Parser: code fences ignored, multiple H1 preserved, #42 not stripped
        md = "# First H1\n## Branch A\n```python\n# not a heading\n```\n- Fix bug #42 #critical\n# Second H1\n## Branch B\n"
        root = MarkdownMindMapParser().parse_markdown(md)
        self.assertEqual(root.label, "First H1")
        h1_labels = [c.label for c in root.children]
        self.assertIn("Branch A", h1_labels)
        self.assertIn("Second H1", h1_labels)
        leaf = root.children[0].children[0]
        self.assertEqual(leaf.label, "Fix bug #42")
        self.assertTrue(leaf.accent)

        # 2. Flow: nested for/break and inner def/return do not mask while True infinite loop
        loop_src = """
def trapped(xs):
    while True:
        def inner():
            return 1
        for x in xs:
            break
"""
        fdata = analyze_python_source(loop_src, filename="loop.py")
        codes = {f["code"] for f in fdata["functions"][0]["findings"]}
        self.assertIn("INFINITE_LOOP_RISK", codes)

        # 3. Scanner & Query: d.get() does not link to Cache.get; .github/x.py & ambiguity note work
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "a.py": "class Cache:\n    def get(self, k):\n        return k\n",
                "b.py": "def fn(d):\n    return d.get('x')\n",
                ".github/ci.py": "x = 1\n",
                "sub/ci.py": "y = 2\n",
            })
            g = scan(base)
            self.assertNotIn(("b.py", "a.py"), g.edges)
            payload = {
                "files": {**g.files, ".github/ci.py": {"lang": "python", "lines": 1, "symbols": []}},
                "edges": [[a, b, n] for (a, b), n in g.edges.items()],
                "callers": g.callers,
            }
            from mindmap_design.query import format_deps_result, query_deps
            self.assertIn("File: .github/ci.py", format_deps_result(query_deps(payload, ".github/ci.py")))
            self.assertIn("matched 2 files", format_deps_result(query_deps(payload, "ci.py")))

    def test_wave2_schema_include_and_hotspot_ranking(self):
        from mindmap_design.config import Config

        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "included/schema.sql": "CREATE TABLE orders (id INT);\n",
                "ignored/other_schema.sql": "CREATE TABLE secret_tbl (id INT);\n",
                "included/simple.py": "def ok_a():\n    return 1\n\ndef ok_b():\n    return 2\n",
                "included/risky.py": (
                    "def risky_fn(items):\n"
                    "    for x in items:\n"
                    "        if x > 0:\n"
                    "            try:\n"
                    "                while True:\n"
                    "                    x -= 1\n"
                    "            except:\n"
                    "                pass\n"
                    "    return 0\n"
                ),
            })
            g = CodeGraph(Config(root=base, include=["included"])).scan()
            self.assertIn("orders", g.table_schemas)
            self.assertNotIn("secret_tbl", g.table_schemas)

            hot, _ = analyze_project(base, ["included/simple.py", "included/risky.py"], max_functions=2)
            self.assertEqual(len(hot["functions"]), 2)
            self.assertEqual(hot["functions"][0]["name"], "risky_fn")

    def test_wave3_incremental_cache_and_query_freshness(self):
        from mindmap_design.config import Config
        from mindmap_design.query import load_graph_data

        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "a.py": "def alpha():\n    return 1\n",
                "b.py": "def beta():\n    return 2\n",
            })
            cache_file = base / "mindmap-out" / "code_graph.json"
            g1 = CodeGraph(Config(root=base)).scan()
            g1.save(cache_file)

            g2 = CodeGraph(Config(root=base)).scan(cache_path=cache_file)
            self.assertEqual(g2.cache_hits, 2)

            (base / "b.py").write_text("def beta():\n    return 2\n\ndef fresh_symbol():\n    return 3\n",
                                      encoding="utf-8")
            g3 = CodeGraph(Config(root=base)).scan(cache_path=cache_file)
            self.assertEqual(g3.cache_hits, 1)
            self.assertIn("fresh_symbol", g3.definitions)
            g3.save(cache_file)

            (base / "a.py").write_text("def alpha():\n    return 1\n\ndef even_newer():\n    return 4\n",
                                      encoding="utf-8")
            loaded = load_graph_data(project_root=base)
            a_syms = {s["name"] for s in loaded["files"]["a.py"]["symbols"]}
            self.assertIn("even_newer", a_syms)

    def test_wave3_js_methods_comments_and_generic_idents(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            alpha_refs = "\n".join(f"var _v{i} Alpha{i:03d}" for i in range(1, 451))
            write(base, {
                "client.ts": (
                    "class OrderClient {\n"
                    "  async fetchOrder(id: string) {\n"
                    "    helper();\n"
                    "  }\n"
                    "}\n"
                    "/* fakeCall(); */\n"
                    'const s = "stringCall()";\n'
                    "afterCall();\n"
                    "function helper() {}\n"
                    "function fakeCall() {}\n"
                    "function stringCall() {}\n"
                    "function afterCall() {}\n"
                ),
                "caller.go": f"package main\n{alpha_refs}\nvar z ZebraService\n",
                "zebra.go": "package main\ntype ZebraService struct {}\n",
            })
            g = scan(base)
            ts_syms = g.files["client.ts"]["symbols"]
            self.assertTrue(any(s["name"] == "fetchOrder" and s["kind"] == "method" and s["parent"] == "OrderClient"
                                for s in ts_syms))
            self.assertNotIn("fakeCall", g.callers)
            self.assertNotIn("stringCall", g.callers)
            self.assertEqual([c["caller"] for c in g.callers["afterCall"]], ["<module>"])
            self.assertIn("ZebraService", g.files["caller.go"]["idents"])
            self.assertIn(("caller.go", "zebra.go"), g.edges)

    def test_wave3_regressions_loop_exit_hotspots_cache_and_js_oneliner(self):
        from unittest import mock

        from mindmap_design.config import Config
        from mindmap_design.query import load_graph_data

        # 1. INFINITE_LOOP_RISK must NOT fire when break/return is in except or match_case
        except_break = (
            "def f():\n"
            "    while True:\n"
            "        try:\n"
            "            work()\n"
            "        except ValueError:\n"
            "            break\n"
        )
        except_return = (
            "def g():\n"
            "    while True:\n"
            "        try:\n"
            "            work()\n"
            "        except ValueError:\n"
            "            return 1\n"
        )
        for src in (except_break, except_return):
            codes = {f["code"] for f in analyze_python_source(src)["functions"][0]["findings"]}
            self.assertNotIn("INFINITE_LOOP_RISK", codes)
        except_ret_codes = {f["code"] for f in analyze_python_source(except_return)["functions"][0]["findings"]}
        self.assertNotIn("INCONSISTENT_RETURN", except_ret_codes)

        if sys.version_info >= (3, 10):
            match_break = (
                "def h(x):\n"
                "    while True:\n"
                "        match x:\n"
                "            case 1:\n"
                "                break\n"
            )
            codes = {f["code"] for f in analyze_python_source(match_break)["functions"][0]["findings"]}
            self.assertNotIn("INFINITE_LOOP_RISK", codes)

        # 2. Small function with UNREACHABLE_CODE must still surface in hotspots despite 30 complex clean functions
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            branches = "\n".join(f"    if x == {i}:\n        y += {i}" for i in range(5))
            complex_clean = "\n".join(
                f"def clean_{n}(x):\n    y = 0\n{branches}\n    return y\n" for n in range(30)
            )
            write(base, {
                "many_clean.py": complex_clean,
                "dead_code.py": "def tiny_dead():\n    return 1\n    x = 2\n",
            })
            hot, _ = analyze_project(base, ["many_clean.py", "dead_code.py"], max_functions=10)
            self.assertEqual(hot["functions"][0]["name"], "tiny_dead")
            self.assertEqual(hot["functions"][0]["findings"][0]["code"], "UNREACHABLE_CODE")

        # 3. load_graph_data detects newly added files; truncated_files survives cache hit
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {"a.py": "def a():\n    f1()\n    f2()\n    f3()\n"})
            cache_file = base / "mindmap-out" / "code_graph.json"
            with mock.patch("mindmap_design.scanner.MAX_CALLS_PER_FILE", 2):
                g1 = CodeGraph(Config(root=base)).scan()
                self.assertIn("a.py", g1.truncated_files)
                g1.save(cache_file)

                g2 = CodeGraph(Config(root=base)).scan(cache_path=cache_file)
                self.assertEqual(g2.cache_hits, 1)
                self.assertIn("a.py", g2.truncated_files)

            (base / "new_file.py").write_text("def brand_new():\n    return 1\n", encoding="utf-8")
            loaded = load_graph_data(project_root=base)
            self.assertIn("new_file.py", loaded["files"])

        # 4. Single-line TS method call on declaration line is recorded with line & parent.method caller
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "svc.ts": (
                    "class OrderClient {\n"
                    "  add(item: any) { return helper(item); }\n"
                    "}\n"
                    "function helper(x: any) { return x; }\n"
                ),
            })
            g = scan(base)
            self.assertEqual(
                g.callers["helper"],
                [{"file": "svc.ts", "line": 2, "caller": "OrderClient.add", "confidence": "name-only"}],
            )

    def test_cli_flow_json_omits_source_lines_by_default_and_supports_include_source(self):
        import io
        from contextlib import redirect_stdout
        checkout = SAMPLE / "src" / "shop" / "services" / "orders.py"
        buf_default = io.StringIO()
        with redirect_stdout(buf_default):
            self.assertEqual(cli_main(["flow", str(checkout), "--json"]), 0)
        payload_default = json.loads(buf_default.getvalue())
        self.assertNotIn("source_lines", payload_default)
        self.assertTrue(payload_default["functions"])

        buf_with_src = io.StringIO()
        with redirect_stdout(buf_with_src):
            self.assertEqual(cli_main(["flow", str(checkout), "--json", "--include-source"]), 0)
        payload_with_src = json.loads(buf_with_src.getvalue())
        self.assertIn("source_lines", payload_with_src)
        self.assertTrue(payload_with_src["source_lines"])

    def test_html_template_smoke_invariants_and_scanner_cjs_glob(self):
        from mindmap_design.scanner import glob_match

        assets = ROOT / "mindmap_design" / "assets"
        arch_tpl = (assets / "archmap_template.html").read_text(encoding="utf-8")
        mm_tpl = (assets / "mindmap_template.html").read_text(encoding="utf-8")
        flow_tpl = (assets / "flow_template.html").read_text(encoding="utf-8")
        uni_tpl = (assets / "unified_template.html").read_text(encoding="utf-8")

        self.assertNotIn('getElementById("archSvg")', arch_tpl)
        self.assertIn('getElementById("mapSvg")', arch_tpl)
        for tpl in (arch_tpl, mm_tpl, flow_tpl):
            self.assertIn('createElementNS("http://www.w3.org/2000/svg", "style")'
                          if '"' in tpl and "createElementNS(\"http://www.w3.org/2000/svg\", \"style\")" in tpl
                          else "createElementNS('http://www.w3.org/2000/svg', 'style')", tpl)
            self.assertIn("studio:switch-view", tpl)
        self.assertIn("studio:switch-view", uni_tpl)
        self.assertIn("function layoutTree(root, resetCamera = false)", mm_tpl)
        self.assertNotIn("function searchNode(", mm_tpl)
        self.assertIn("jumpToNodeByQuery(e.target.value)", mm_tpl)

        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            write(base, {
                "web/entry.js": "const u = require('./util');\nu();\n",
                "web/util.cjs": "function u() { return 1; }\n",
            })
            g = scan(base)
            self.assertIn(("web/entry.js", "web/util.cjs"), g.edges)
        self.assertTrue(glob_match("Src/App.py", ["Src/*"]))
        self.assertFalse(glob_match("src/app.py", ["Src/*"]))

    def test_drawer_and_panel_accordion_with_review_tabs(self):
        with tempfile.TemporaryDirectory() as d:
            out_dir = Path(d) / "out"
            code, _, _ = _run_cli(["build", str(SAMPLE), "-o", str(out_dir), "--lang", "tr", "--mindmap"])
            self.assertEqual(code, 0)

            arch_html = (out_dir / "architecture.html").read_text(encoding="utf-8")
            for marker in (
                'id="drawerAccordion"',
                'id="drawerReviewsTabs"',
                'id="drawerReviewsSummary"',
                'id="drawerOverviewSection"',
                'id="drawerMethodsCount"',
                'id="drawerRulesCount"',
                'id="drawerLinksCount"',
                "function setDrawerAccordionOpen",
                "function renderDrawerReviews",
                'lbl_overview: "Source & Responsibility"',
                'lbl_overview: "Kaynak & Sorumluluk"',
                'tab_all: "All"',
                'tab_all: "Tümü"',
            ):
                self.assertIn(marker, arch_html)

            mm_html = (out_dir / "mindmap.html").read_text(encoding="utf-8")
            for marker in (
                'id="panelAccordion"',
                'id="panelReviewsTabs"',
                'id="panelReviewsSummary"',
                'id="panelDetailsSection"',
                'id="panelCitationSection"',
                'id="panelRelationsSection"',
                'id="panelRelationsCount"',
                "function setPanelAccordionOpen",
                'lbl_details: "Details"',
                'lbl_details: "Ayrıntılar"',
                'tab_all: "All"',
                'tab_all: "Tümü"',
            ):
                self.assertIn(marker, mm_html)


if __name__ == "__main__":
    unittest.main()
