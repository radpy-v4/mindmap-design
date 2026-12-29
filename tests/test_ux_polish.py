"""Regression unit tests for UX polish, prioritization, localization, and HTML invariants (M1-M3)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.autospec import build_arch_spec  # noqa: E402
from mindmap_design.config import Config, load_config  # noqa: E402
from mindmap_design.flow import analyze_project, analyze_python_file, analyze_python_source  # noqa: E402
from mindmap_design.modules import (  # noqa: E402
    OTHER_LAYER,
    SHARED_TITLE,
    auto_modules,
    build_modules,
    configured_modules,
    detect_layer,
    module_edges,
    title_for,
)
from mindmap_design.outline import build_mindmap_tree, build_outline  # noqa: E402
from mindmap_design.remediation import (  # noqa: E402
    PLAN_TEXT,
    build_remediation_plan,
    build_remediation_tour,
    classify_file_role,
    format_remediation_plan_markdown,
)
from mindmap_design.render import load_reviews  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _write_files(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


class OutlineAndCliPolishTests(unittest.TestCase):
    def _build_many_symbols_project(self, proj: Path) -> tuple[CodeGraph, list[dict], Config, list[dict]]:
        methods = "\n".join(
            f"    def m_{i:02d}(self, x):\n        return x + {i}\n"
            for i in range(1, 11)
        )
        top_funcs = "\n".join(
            f"def f_{i:02d}(v):\n    return v + {i}\n"
            for i in range(1, 11)
        )
        src = (
            "class OrderBox:\n"
            f"{methods}\n"
            "    def late_risk_method(self, amount):\n"
            "        return amount * 2\n\n"
            f"{top_funcs}\n"
            "def zeta_late_bug(payload):\n"
            "    return payload\n"
        )
        _write_files(proj, {"app/core.py": src})
        (proj / "mindmap.config.json").write_text(
            json.dumps({
                "name": "SymDemo",
                "max_symbols_per_file": 4,
                "modules": [{"id": "app", "title": "App", "include": ["app/*"]}],
            }),
            encoding="utf-8",
        )
        reviews = load_reviews([
            {
                "code": "REV-1",
                "file": "app/core.py",
                "target": "zeta_late_bug",
                "line": src.splitlines().index("def zeta_late_bug(payload):") + 1,
                "verdict": "bug",
                "title": "Unchecked payload",
            },
            {
                "code": "REV-2",
                "file": "app/core.py",
                "target": "OrderBox.late_risk_method",
                "line": src.splitlines().index("    def late_risk_method(self, amount):") + 1,
                "verdict": "risk",
                "title": "Overflow on negative amount",
            },
        ])
        cfg = load_config(proj)
        graph = CodeGraph(cfg).scan()
        modules = build_modules(graph, cfg)
        return graph, modules, cfg, reviews

    def test_reviewed_symbols_prioritized_and_truncation_indicator_added(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            graph, modules, cfg, reviews = self._build_many_symbols_project(proj)

            tree = build_mindmap_tree(graph, modules, cfg, reviews=reviews)
            file_node = tree.children[0].children[0]
            child_labels = [c.label for c in file_node.children]
            self.assertIn("zeta_late_bug()", child_labels)
            self.assertIn("OrderBox", child_labels)
            more_file = [c for c in file_node.children if "more" in c.tags]
            self.assertEqual(len(more_file), 1)
            self.assertRegex(more_file[0].label, r"^… \(\+\d+ more\)$")

            cls_node = next(c for c in file_node.children if c.label == "OrderBox")
            cls_labels = [c.label for c in cls_node.children]
            self.assertIn("late_risk_method()", cls_labels)
            more_cls = [c for c in cls_node.children if "more" in c.tags]
            self.assertEqual(len(more_cls), 1)
            self.assertRegex(more_cls[0].label, r"^… \(\+\d+ more\)$")

            outline = build_outline(graph, modules, cfg, reviews=reviews)
            self.assertIn("- zeta_late_bug()", outline)
            self.assertIn("- late_risk_method()", outline)
            self.assertRegex(outline, r"… \(\+\d+ more\)")

    def test_cli_build_lang_tr_localizes_kinds_and_preserves_review_targets(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            out_dir = Path(tmp) / "out"
            proj.mkdir()
            self._build_many_symbols_project(proj)
            reviews_path = proj / "reviews.json"
            reviews_path.write_text(
                json.dumps([
                    {"code": "R1", "file": "app/core.py", "target": "zeta_late_bug", "verdict": "bug", "title": "Bug"},
                    {"code": "R2", "file": "app/core.py", "target": "OrderBox.late_risk_method", "verdict": "risk", "title": "Risk"},
                ]),
                encoding="utf-8",
            )
            cmd = [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(proj),
                "-o",
                str(out_dir),
                "--lang",
                "tr",
                "--mindmap",
                "--reviews",
                str(reviews_path),
            ]
            subprocess.run(cmd, check=True, cwd=str(ROOT), capture_output=True, text=True)

            md = (out_dir / "mindmap.md").read_text(encoding="utf-8")
            self.assertIn("zeta_late_bug()", md)
            self.assertIn("late_risk_method()", md)
            self.assertIn("sınıf · satır", md)
            self.assertIn("fonksiyon · satır", md)
            self.assertRegex(md, r"… \(\+\d+ daha\)")
            self.assertNotIn("class · line", md)
            self.assertNotIn("function · line", md)

            html = (out_dir / "mindmap.html").read_text(encoding="utf-8")
            self.assertIn("zeta_late_bug()", html)
            self.assertIn("metot · app/core.py:", html)


class ModulesPolishTests(unittest.TestCase):
    def test_auto_modules_disambiguates_duplicate_titles(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write_files(
                proj,
                {
                    "backend/utils/dates.py": "def fmt():\n    return '1'\n",
                    "backend/utils/strings.py": "def slug():\n    return 'a'\n",
                    "frontend/utils/dates.ts": "export const fmt = () => '1';\n",
                    "frontend/utils/dom.ts": "export const el = () => null;\n",
                    "packages/auth/shared/tokens.py": "def tok():\n    return 't'\n",
                    "packages/auth/shared/sessions.py": "def sess():\n    return 's'\n",
                    "packages/auth/shared/keys.py": "def key():\n    return 'k'\n",
                    "packages/auth/shared/perms.py": "def perm():\n    return 'p'\n",
                    "packages/billing/shared/money.py": "def cents():\n    return 0\n",
                    "packages/billing/shared/tax.py": "def tax():\n    return 0\n",
                    "packages/billing/shared/invoice.py": "def inv():\n    return 0\n",
                    "packages/billing/shared/refund.py": "def ref():\n    return 0\n",
                },
            )
            cfg = Config(root=proj)
            graph = CodeGraph(cfg).scan()
            mods = auto_modules(graph, target=12, lang="en")
            titles = [m["title"] for m in mods]
            self.assertEqual(len(titles), len(set(titles)), f"Duplicate module titles remain: {titles}")
            self.assertIn("Backend / Utils", titles)
            self.assertIn("Frontend / Utils", titles)
            self.assertIn("Auth / Shared", titles)
            self.assertIn("Billing / Shared", titles)

    def test_turkish_module_and_layer_localization_preserves_english_constants(self) -> None:
        self.assertEqual(SHARED_TITLE, "Shared & Unassigned")
        self.assertEqual(OTHER_LAYER[1], "Modules")
        self.assertEqual(title_for((), lang="en"), "Project Root")
        self.assertEqual(title_for((), lang="tr"), "Proje Kökü")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write_files(
                proj,
                {
                    "main.py": "def entry():\n    return 1\n",
                    "unclaimed/extra.py": "def helper():\n    return 2\n",
                    "tests/test_entry.py": "def test_it():\n    assert True\n",
                },
            )
            cfg_tr = Config(
                root=proj,
                lang="tr",
                include_tests=True,
                modules=[{"id": "core", "title": "Çekirdek", "include": ["main.py"]}],
            )
            graph = CodeGraph(cfg_tr).scan()
            mods = configured_modules(graph, cfg_tr)
            shared_mod = next(m for m in mods if m["id"] == "shared")
            self.assertEqual(shared_mod["title"], "Paylaşılan & Atanmamış")

            other_layer = detect_layer({"id": "misc_x", "title": "Alpha", "files": ["alpha/x.py"]}, cfg_tr)
            self.assertEqual(other_layer[:3], ("other", "Modüller", "Proje modülleri"))

            tooling_layer = detect_layer({"id": "tests", "title": "Tests", "files": ["tests/test_entry.py"]}, cfg_tr)
            self.assertEqual(tooling_layer[0], "tooling")
            self.assertEqual(tooling_layer[1], "Katman 5: Testler & Araçlar")


class AutospecPolishTests(unittest.TestCase):
    def test_key_functions_prioritize_reviewed_and_hub_methods_and_enrich_untested_hubs(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            early_methods = "\n".join(
                f"    def noop_{i:02d}(self):\n        return {i}\n"
                for i in range(1, 11)
            )
            _write_files(
                proj,
                {
                    "core/engine.py": (
                        "class Engine:\n"
                        f"{early_methods}\n"
                        "    def process_order(self, n):\n"
                        "        return n * 2\n"
                    ),
                    "core/helper.py": "def util_hub(x):\n    return x\n",
                    "svc/a.py": (
                        "from core.engine import Engine\n"
                        "from core.helper import util_hub\n\n"
                        "def run_a():\n"
                        "    e = Engine()\n"
                        "    return e.process_order(util_hub(1))\n"
                    ),
                    "svc/b.py": (
                        "from core.engine import Engine\n"
                        "from core.helper import util_hub\n\n"
                        "def run_b():\n"
                        "    e = Engine()\n"
                        "    return e.process_order(util_hub(2))\n"
                    ),
                },
            )
            (proj / "mindmap.config.json").write_text(
                json.dumps({
                    "modules": [
                        {"id": "core", "title": "Core", "include": ["core/*"]},
                        {"id": "svc", "title": "Services", "include": ["svc/*"]},
                    ]
                }),
                encoding="utf-8",
            )
            reviews = load_reviews([
                {
                    "code": "ENG-01",
                    "file": "core/engine.py",
                    "target": "Engine.process_order",
                    "verdict": "bug",
                    "title": "Race in process_order",
                }
            ])
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            modules = build_modules(graph, cfg)

            spec = build_arch_spec(graph, modules, cfg, reviews=reviews)
            core_node = next(n for n in spec["nodes"] if n["id"] == "mod_core")
            self.assertTrue(
                any("Engine.process_order()" in m for m in core_node["methods"]),
                f"Expected Engine.process_order() in key methods: {core_node['methods']}",
            )
            self.assertIn("🔴 Bug", core_node["methods"][0])

            untested = spec["diagnostics"]["untested_hubs"]
            self.assertTrue(untested, "Expected core files with 2 callers and no tests in untested_hubs")
            for hub in untested:
                self.assertEqual(hub.get("module_id"), "mod_core")
                self.assertEqual(hub.get("module_title"), "Core")

            # Single-module file-level zoom also surfaces reviewed method
            scoped_spec = build_arch_spec(graph, [modules[0]], cfg, all_modules=modules, reviews=reviews)
            eng_node = next(n for n in scoped_spec["nodes"] if n["file"] == "core/engine.py")
            self.assertTrue(any("Engine.process_order()" in m for m in eng_node["methods"]))


class RemediationAndFlowPolishTests(unittest.TestCase):
    def test_classify_file_role_entry_awareness_and_relative_calibration(self) -> None:
        self.assertEqual(classify_file_role(0, 15, 3), "leaf")
        self.assertEqual(classify_file_role(1, 20, 3, is_entry=True), "leaf")
        self.assertEqual(classify_file_role(4, 0, 0, hub_threshold=6), "service")
        self.assertEqual(classify_file_role(6, 0, 0, hub_threshold=6), "hub")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write_files(
                proj,
                {
                    "main.py": (
                        "from core.db import fetch\n"
                        "from svc.orders import create_order\n\n"
                        "def run():\n"
                        "    return create_order(fetch())\n"
                    ),
                    "core/db.py": "def fetch():\n    return 1\n",
                    "svc/orders.py": "from core.db import fetch\n\ndef create_order(x):\n    return fetch() + x\n",
                    "svc/billing.py": "from core.db import fetch\n\ndef bill(x):\n    return fetch() + x\n",
                    "ui/view.py": "from core.db import fetch\n\ndef render():\n    return fetch()\n",
                    "leaf/isolated.py": "def idle():\n    return 0\n",
                },
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            gdict = {
                "files": graph.files,
                "edges": [[a, b, w] for (a, b), w in sorted(graph.edges.items())],
                "callers": dict(graph.callers),
                "callers_by_id": dict(graph.callers_by_id),
                "truncated": {"callers": graph.truncated_callers, "callers_by_id": graph.truncated_callers_by_id},
            }
            hotspots, _ = analyze_project(proj, sorted(graph.files), max_functions=20, graph_data=gdict)
            roles = {item["file"]: item["role"] for item in hotspots["file_queue"]}
            self.assertEqual(roles["core/db.py"], "hub")
            self.assertEqual(roles["svc/orders.py"], "service")
            self.assertEqual(roles["main.py"], "leaf")
            self.assertEqual(roles["leaf/isolated.py"], "leaf")

    def test_fix_order_prioritizes_flagged_files_before_zero_flag_core(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write_files(
                proj,
                {
                    "core/clean.py": "def ok(x):\n    return x + 1\n",
                    "core/risky.py": (
                        "from core.clean import ok\n\n"
                        "def risky_fn(x):\n"
                        "    try:\n"
                        "        return ok(x)\n"
                        "    except Exception:\n"
                        "        pass\n"
                    ),
                    "ui/view.py": (
                        "from core.risky import risky_fn\n"
                        "from core.clean import ok\n\n"
                        "def view_fn(a=None):\n"
                        "    try:\n"
                        "        return risky_fn(ok(1))\n"
                        "    except Exception:\n"
                        "        pass\n"
                    ),
                },
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            gdict = {
                "files": graph.files,
                "edges": [[a, b, w] for (a, b), w in sorted(graph.edges.items())],
                "callers": dict(graph.callers),
                "callers_by_id": dict(graph.callers_by_id),
                "truncated": {"callers": graph.truncated_callers, "callers_by_id": graph.truncated_callers_by_id},
            }
            hotspots, _ = analyze_project(proj, sorted(graph.files), max_functions=20, graph_data=gdict)
            ordered_files = [item["file"] for item in hotspots["file_queue"]]
            self.assertEqual(ordered_files, ["core/risky.py", "ui/view.py", "core/clean.py"])

    def test_all_return_function_omits_unreachable_end_node(self) -> None:
        all_ret = (
            "def classify(x):\n"
            "    if x > 0:\n"
            "        return 'pos'\n"
            "    elif x < 0:\n"
            "        return 'neg'\n"
            "    else:\n"
            "        raise ValueError('zero')\n"
        )
        res_no_end = analyze_python_source(all_ret)
        self.assertEqual([n for n in res_no_end["functions"][0]["nodes"] if n["kind"] == "end"], [])

        fallthrough = "def maybe(x):\n    if x > 0:\n        return 1\n    y = x + 1\n"
        res_end = analyze_python_source(fallthrough)
        self.assertEqual(len([n for n in res_end["functions"][0]["nodes"] if n["kind"] == "end"]), 1)

    def test_remediation_tour_includes_findings_metadata_and_english_hub_label(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write_files(
                proj,
                {
                    "db/repo.py": "def save(x):\n    return x\n",
                    "api/routes.py": "from db.repo import save\n\ndef post(x):\n    return save(x)\n",
                },
            )
            (proj / "mindmap.config.json").write_text(
                json.dumps({
                    "modules": [
                        {"id": "db", "title": "Database", "include": ["db/*"]},
                        {"id": "api", "title": "API", "include": ["api/*"]},
                    ]
                }),
                encoding="utf-8",
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            modules = build_modules(graph, cfg)
            gdict = {
                "files": graph.files,
                "edges": [[a, b, w] for (a, b), w in sorted(graph.edges.items())],
                "callers": dict(graph.callers),
                "callers_by_id": dict(graph.callers_by_id),
                "truncated": {"callers": graph.truncated_callers, "callers_by_id": graph.truncated_callers_by_id},
            }
            reviews = load_reviews([
                {"code": "DB-1", "file": "db/repo.py", "target": "save", "line": 1, "verdict": "bug", "title": "Missing txn"},
                {"code": "API-1", "file": "api/routes.py", "target": "post", "line": 3, "verdict": "risk", "title": "No auth"},
            ])
            plan_en = build_remediation_plan(reviews, gdict, modules, cfg, lang="en")
            tour_en = build_remediation_tour(plan_en, modules, module_edges(graph, modules), lang="en")
            self.assertIsNotNone(tour_en)
            assert tour_en is not None
            step0 = tour_en["steps"][0]
            self.assertEqual(step0["target_node"], "mod_db")
            self.assertEqual(step0["findings"][0]["code"], "DB-1")
            self.assertEqual(step0["findings"][0]["title"], "Missing txn")
            self.assertIn("Missing txn", step0["text"])

            self.assertEqual(PLAN_TEXT["en"]["role_hub"], "🔴 HUB")
            md_en = format_remediation_plan_markdown(plan_en, lang="en")
            self.assertNotIn("ÇEKİRDEK", md_en)

    def test_remediation_and_flow_functions_stay_below_cc_20(self) -> None:
        rem_res = analyze_python_file(ROOT / "mindmap_design" / "remediation.py")
        rem_offenders = {fn["name"]: fn["complexity"] for fn in rem_res["functions"] if fn["complexity"] >= 20}
        self.assertEqual(rem_offenders, {}, f"remediation.py functions with CC >= 20: {rem_offenders}")

        flow_res = analyze_python_file(ROOT / "mindmap_design" / "flow.py")
        queue_helpers = {
            "_review_targets_fn",
            "_fn_review_status",
            "_compute_file_graph_metrics",
            "_compute_role_thresholds",
            "_classify_role",
            "_entry_has_issues",
            "_compute_fix_order_ranks",
            "_build_file_queue_and_functions",
            "analyze_project",
        }
        flow_offenders = {
            fn["name"]: fn["complexity"]
            for fn in flow_res["functions"]
            if fn["name"] in queue_helpers and fn["complexity"] >= 20
        }
        self.assertEqual(flow_offenders, {}, f"flow.py queue helpers with CC >= 20: {flow_offenders}")


class TurkishHtmlAuditTests(unittest.TestCase):
    def test_turkish_outputs_have_no_uppercase_transform_or_leftover_english(self) -> None:
        sample_dir = ROOT / "examples" / "sample-shop"
        reviews_file = sample_dir / "reviews.json"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "tr-out"
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "mindmap.py"),
                    "build",
                    str(sample_dir),
                    "-o",
                    str(out_dir),
                    "--lang",
                    "tr",
                    "--mindmap",
                    "--include-tests",
                    "--reviews",
                    str(reviews_file),
                    "--report",
                    str(out_dir / "audit_report.html"),
                    "--plan",
                ],
                check=True,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "mindmap.py"),
                    "flow",
                    str(sample_dir / "src" / "shop" / "services" / "orders.py"),
                    "-o",
                    str(out_dir / "flow.html"),
                    "--lang",
                    "tr",
                    "--reviews",
                    str(reviews_file),
                ],
                check=True,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )

            for fname in ("mindmap.html", "architecture.html", "index.html", "flow.html", "audit_report.html"):
                html = (out_dir / fname).read_text(encoding="utf-8")
                self.assertNotRegex(
                    html,
                    re.compile(r"text-transform\s*:\s*uppercase", re.IGNORECASE),
                    f"{fname} still contains CSS text-transform: uppercase",
                )

            mindmap_html = (out_dir / "mindmap.html").read_text(encoding="utf-8")
            raw_data_m = re.search(r"(?:const|let) RAW_DATA = (\{.*?\});\n", mindmap_html)
            self.assertIsNotNone(raw_data_m)
            assert raw_data_m is not None
            raw_data_text = json.dumps(json.loads(raw_data_m.group(1)), ensure_ascii=False)
            self.assertIn("fonksiyon · ", raw_data_text)
            self.assertIn("sınıf · ", raw_data_text)
            for tr_marker in (
                "🔍 Ara... (Ctrl+K)",
                "↕️ Dikey",
                "Sıfırla",
                "DERİNLİK: SEVİYE",
                "Eşleşme yok",
            ):
                self.assertIn(tr_marker, mindmap_html, f"Missing TR MindMap marker: {tr_marker}")

            arch_html = (out_dir / "architecture.html").read_text(encoding="utf-8")
            arch_data_m = re.search(r"(?:const|let) ARCH_DATA = (\{.*?\});\n", arch_html)
            self.assertIsNotNone(arch_data_m)
            assert arch_data_m is not None
            arch_data_text = json.dumps(json.loads(arch_data_m.group(1)), ensure_ascii=False)
            self.assertIn("Katman 5: Testler & Araçlar", arch_data_text)
            self.assertIn("Modüller", arch_data_text)
            self.assertIn("Proje modülleri", arch_data_text)
            for tr_marker in (
                "Testsiz Merkez [kanıtlanmış]",
                "SPOF [kanıtlanmış]",
                "Köprü",
                "{u} testsiz / {h} merkez",
                "Köprü: {b} · Dosya: {min}-{max}",
            ):
                self.assertIn(tr_marker, arch_html, f"Missing TR ArchMap marker: {tr_marker}")
            self.assertNotIn("LAYER 5: TESTS & TOOLING", arch_data_text)
            self.assertNotIn("Project modules", arch_data_text)
            self.assertNotIn("(in=", arch_html)

            flow_html = (out_dir / "flow.html").read_text(encoding="utf-8")
            self.assertIn("🔴 ÇEKİRDEK", flow_html)
            self.assertIn("AI Verifies Bugs", flow_html)  # EN invariant preserved
            self.assertIn("Statik Uyarılar (Adaylar & Bakım — Hataları AI Doğrular)", flow_html)
            self.assertNotIn('"Bayrak"', flow_html)
            self.assertNotIn("Statik Sinyaller", flow_html)


if __name__ == "__main__":
    unittest.main()
