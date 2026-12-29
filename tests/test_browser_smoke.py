from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

try:
    from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
    HAS_PLAYWRIGHT = True
except ImportError:
    sync_playwright = None
    HAS_PLAYWRIGHT = False


def _chromium_available() -> bool:
    if not HAS_PLAYWRIGHT or sync_playwright is None:
        return False
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            browser.close()
        return True
    except Exception:
        return False


HAS_CHROMIUM = _chromium_available()
_DOTTED_I_TRAP_RE = re.compile(
    r"\b(?:APİ|Aİ|CLİ|Uİ|FİLES|TOOLİNG|VERİFİED|SERVİCE|MAİN|İNFO|RİSK|EXİT)\b"
)


@unittest.skipUnless(HAS_CHROMIUM, "Playwright Chromium not available")
class BrowserSmokeTests(unittest.TestCase):
    out_dir: Path
    mindmap_dir: Path
    tr_dir: Path
    capped_dir: Path
    js_only_dir: Path
    edge_flow_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        cls.out_dir = base / "sample-shop-out"
        cls.mindmap_dir = base / "sample-shop-mm"
        cls.tr_dir = base / "sample-shop-tr"
        cls.capped_dir = base / "sample-shop-capped"
        cls.js_only_dir = base / "js-only"
        cls.edge_flow_dir = base / "edge-flow"

        sample_dir = ROOT / "examples" / "sample-shop"
        reviews_file = sample_dir / "reviews.json"

        subprocess.run(
            [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(sample_dir),
                "-o",
                str(cls.out_dir),
                "--reviews",
                str(reviews_file),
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
                "build",
                str(sample_dir),
                "-o",
                str(cls.mindmap_dir),
                "--mindmap",
                "--reviews",
                str(reviews_file),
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
                str(cls.out_dir / "orders_flow.html"),
                "--reviews",
                str(reviews_file),
            ],
            check=True,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

        # Turkish build with tests included so all 5 layers & TR UI strings are exercised
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(sample_dir),
                "-o",
                str(cls.tr_dir),
                "--lang",
                "tr",
                "--mindmap",
                "--include-tests",
                "--reviews",
                str(reviews_file),
            ],
            check=True,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

        # Capped Top-2 Python queue build for testing unqueued Python file banner in Tab 3
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(sample_dir),
                "-o",
                str(cls.capped_dir),
                "--hotspots",
                "2",
                "--reviews",
                str(reviews_file),
            ],
            check=True,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

        # JS/TS-only project for !FLOW_HTML fallback toast
        js_src = cls.js_only_dir / "proj"
        (js_src / "web").mkdir(parents=True, exist_ok=True)
        (js_src / "web" / "app.ts").write_text("export function boot() { return 1; }\n", encoding="utf-8")
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(js_src),
                "-o",
                str(cls.js_only_dir / "out"),
            ],
            check=True,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

        # Synthetic Python project for if-without-else lateral bypass, 0-flag outline omission,
        # all-return END omission, and long subpath FILE QUEUE counts
        edge_proj = cls.edge_flow_dir / "proj"
        long_sub = edge_proj / "very" / "deeply" / "nested" / "enterprise" / "subpackage" / "billing"
        long_sub.mkdir(parents=True, exist_ok=True)
        long_file = long_sub / "long_worker.py"
        long_file.write_text(
            "def branch_no_else(flag):\n"
            "    if flag:\n"
            "        x = 1\n"
            "        y = x + 2\n"
            "    return 0\n\n"
            "def flagged_fn(val):\n"
            "    try:\n"
            "        return val\n"
            "    except Exception:\n"
            "        pass\n\n"
            "def clean_fn(a):\n"
            "    return a + 1\n",
            encoding="utf-8",
        )
        edge_rev = edge_proj / "reviews.json"
        edge_rev.write_text(
            json.dumps([
                {
                    "code": "EDGE-1",
                    "file": "very/deeply/nested/enterprise/subpackage/billing/long_worker.py",
                    "target": "flagged_fn",
                    "line": 9,
                    "verdict": "bug",
                    "title": "Swallowed exception in worker",
                }
            ]),
            encoding="utf-8",
        )
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(edge_proj),
                "-o",
                str(cls.edge_flow_dir / "out"),
                "--reviews",
                str(edge_rev),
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
                str(long_file),
                "branch_no_else",
                "-o",
                str(cls.edge_flow_dir / "bypass_flow.html"),
            ],
            check=True,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _open_and_track_errors(self, page, url: str) -> tuple[list[str], list[str]]:
        console_errors: list[str] = []
        page_errors: list[str] = []
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(url, wait_until="load")
        return console_errors, page_errors

    def test_architecture_map_interactions(self) -> None:
        arch_url = (self.out_dir / "architecture.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            console_errors, page_errors = self._open_and_track_errors(page, arch_url)

            nodes = page.locator(".node-group")
            self.assertGreaterEqual(nodes.count(), 5)

            transform_before = page.locator("svg > g").first.get_attribute("transform")
            page.locator("#btnZoomOut").click()
            transform_after = page.locator("svg > g").first.get_attribute("transform")
            self.assertNotEqual(transform_before, transform_after)

            page.locator("#btnDiagnosticsMode").click()
            left_disp = page.locator("#diagLeftPanel").evaluate("el => getComputedStyle(el).display")
            right_disp = page.locator("#diagRightPanel").evaluate("el => getComputedStyle(el).display")
            self.assertEqual(left_disp, "flex")
            self.assertEqual(right_disp, "flex")
            self.assertGreater(page.locator("#diagGaugesBox svg").count(), 0)
            page.locator("#btnDiagnosticsMode").click()

            nodes.first.click(force=True)
            self.assertTrue(
                page.locator("#codeDrawer").evaluate("el => el.classList.contains('open')")
            )
            focus_edges = (
                page.locator(".edge-line.focus-out").count()
                + page.locator(".edge-line.focus-in").count()
            )
            self.assertGreater(focus_edges, 0)
            self.assertGreater(page.locator(".node-group.focus-dimmed").count(), 0)
            page.keyboard.press("Escape")
            self.assertFalse(
                page.locator("#codeDrawer").evaluate("el => el.classList.contains('open')")
            )
            self.assertEqual(page.locator(".node-group.focus-dimmed").count(), 0)
            self.assertEqual(
                page.locator(".edge-line.focus-out").count()
                + page.locator(".edge-line.focus-in").count(),
                0,
            )

            page.locator("#toggleBridgeApi").click()
            bridge_vis = page.locator("#bridgeApiLayer").evaluate(
                "el => getComputedStyle(el).display !== 'none'"
            )
            self.assertTrue(bridge_vis)

            ghost_toggle = page.locator("#toggleAiGhosts")
            if ghost_toggle.count() > 0:
                ghost_toggle.click()
                ghost_cards = page.locator(".ghost-card")
                if ghost_cards.count() > 0:
                    ghost_cards.first.click(force=True)
                    self.assertTrue(
                        page.locator("#codeDrawer").evaluate("el => el.classList.contains('open')")
                    )

            browser.close()
            self.assertEqual(console_errors, [], f"Console errors: {console_errors}")
            self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

    def test_studio_index_tabs_and_theme(self) -> None:
        self.assertFalse((self.out_dir / "mindmap.html").exists())
        index_url = (self.out_dir / "index.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            console_errors, page_errors = self._open_and_track_errors(page, index_url)

            self.assertEqual(
                page.locator("#tabMindmap").evaluate("el => getComputedStyle(el).display"),
                "none",
            )
            self.assertTrue(page.locator("#tabArchmap").evaluate("el => el.classList.contains('active')"))
            arch_frame = page.frame_locator("#frameArchmap")
            arch_frame.locator("body.in-studio").wait_for(state="attached", timeout=10000)
            in_studio = arch_frame.locator("body").evaluate(
                "el => el.classList.contains('in-studio')"
            )
            self.assertTrue(in_studio)
            header_disp = arch_frame.locator(".app-header").evaluate(
                "el => getComputedStyle(el).display"
            )
            self.assertEqual(header_disp, "none")

            page.locator("#tabFlow").click()
            flow_frame = page.frame_locator("#frameFlow")
            flow_frame.locator("#explorerPane").wait_for(state="attached", timeout=10000)
            self.assertGreater(flow_frame.locator("#fileList .file-item").count(), 0)
            flow_frame.locator("#btnSortFlags").click()
            flow_frame.locator("#btnSortFixOrder").click()

            page.locator("#tabReport").click()
            report_frame = page.frame_locator("#frameReport")
            report_frame.locator("#kpiGrid .kpi-card").first.wait_for(state="visible", timeout=10000)
            self.assertTrue(
                report_frame.locator("body").evaluate("el => el.classList.contains('in-studio')")
            )
            self.assertGreaterEqual(report_frame.locator("#kpiGrid .kpi-card").count(), 4)
            self.assertGreater(report_frame.locator("#secActionable .finding-card").count(), 0)

            theme_btn = page.locator("#btnStudioTheme")
            before_light = page.locator("html").evaluate("el => el.classList.contains('light')")
            theme_btn.click()
            after_light = page.locator("html").evaluate("el => el.classList.contains('light')")
            self.assertNotEqual(before_light, after_light)
            report_frame.locator("html.light").wait_for(state="attached", timeout=5000)

            browser.close()
            self.assertEqual(console_errors, [], f"Console errors: {console_errors}")
            self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

    def test_mindmap_and_flow_render_and_zoom(self) -> None:
        mind_url = (self.mindmap_dir / "mindmap.html").as_uri()
        flow_url = (self.out_dir / "orders_flow.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            page_m = browser.new_page(viewport={"width": 1440, "height": 900})
            ce_m, pe_m = self._open_and_track_errors(page_m, mind_url)
            self.assertGreater(page_m.locator("svg g").count(), 0)

            page_f = browser.new_page(viewport={"width": 1440, "height": 900})
            ce_f, pe_f = self._open_and_track_errors(page_f, flow_url)
            self.assertGreater(page_f.locator("svg g").count(), 0)
            zoom_btn = page_f.locator("#btnZoomOut")
            lbl_before = page_f.locator("#btnZoomReset").inner_text()
            zoom_btn.click()
            lbl_after = page_f.locator("#btnZoomReset").inner_text()
            self.assertNotEqual(lbl_before, lbl_after)

            browser.close()
            self.assertEqual(ce_m, [], f"Mindmap console errors: {ce_m}")
            self.assertEqual(pe_m, [], f"Mindmap page errors: {pe_m}")
            self.assertEqual(ce_f, [], f"Flow console errors: {ce_f}")
            self.assertEqual(pe_f, [], f"Flow page errors: {pe_f}")

    def test_r1_studio_topbar_shortcuts_tooltips_and_flow_dispatch_banners(self) -> None:
        capped_url = (self.capped_dir / "index.html").as_uri()
        js_only_url = (self.js_only_dir / "out" / "index.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1366, "height": 768})
            ce, pe = self._open_and_track_errors(page, capped_url)

            # Tooltips & quick guide popover
            for sel in ("#tabArchmap", "#tabFlow", "#tabReport", "#btnStudioHelp"):
                self.assertTrue(page.locator(sel).get_attribute("title"))
            page.locator("#btnStudioHelp").click()
            self.assertTrue(page.locator("#studioHelpPopover").evaluate("el => el.classList.contains('open')"))
            page.keyboard.press("Escape")
            self.assertFalse(page.locator("#studioHelpPopover").evaluate("el => el.classList.contains('open')"))

            # Clickable 1 / 2 / 3 buttons switch tabs (1=archmap, 2=flow, 3=report)
            page.locator('.studio-kbd-btn[data-view="flow"]').click()
            self.assertTrue(page.locator("#tabFlow").evaluate("el => el.classList.contains('active')"))
            self.assertTrue(page.locator("#frameFlow").evaluate("el => el.classList.contains('is-active')"))

            page.locator('.studio-kbd-btn[data-view="report"]').click()
            self.assertTrue(page.locator("#tabReport").evaluate("el => el.classList.contains('active')"))
            self.assertTrue(page.locator("#frameReport").evaluate("el => el.classList.contains('is-active')"))

            page.locator('.studio-kbd-btn[data-view="archmap"]').click()
            self.assertTrue(page.locator("#tabArchmap").evaluate("el => el.classList.contains('active')"))

            # Inspect in Flow Map on non-Python file (Cart.tsx) from Tab 1 (Architecture Map) -> Tab 2 + #flowNoticeBanner
            arch_frame = page.frame_locator("#frameArchmap")
            arch_frame.locator(".node-group").first.wait_for(state="attached", timeout=10000)
            arch_frame.locator("#searchInput").fill("Cart.tsx")
            arch_frame.locator("#codeDrawer.open #btnArchOpenFlow").wait_for(state="visible", timeout=5000)
            self.assertEqual(
                arch_frame.locator("#btnArchOpenMindmap").evaluate("el => getComputedStyle(el).display"),
                "none",
            )
            arch_frame.locator("#btnArchOpenFlow").click()
            page.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)
            flow_frame = page.frame_locator("#frameFlow")
            flow_frame.locator("#flowNoticeBanner").wait_for(state="visible", timeout=10000)
            banner_txt = flow_frame.locator("#flowNoticeText").inner_text()
            self.assertIn("Cart.tsx", banner_txt)
            self.assertIn("Python", banner_txt)

            # Inspect in Flow Map on unqueued Python file (capped at Top 2 -> pricing.py is outside Top 2)
            page.locator('.studio-kbd-btn[data-view="archmap"]').click()
            arch_frame.locator("#searchInput").fill("pricing.py")
            arch_frame.locator("#codeDrawer.open #btnArchOpenFlow").wait_for(state="visible", timeout=5000)
            arch_frame.locator("#btnArchOpenFlow").click()
            page.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)
            flow_frame.locator("#flowNoticeBanner").wait_for(state="visible", timeout=10000)
            unqueued_txt = flow_frame.locator("#flowNoticeText").inner_text()
            self.assertIn("pricing.py", unqueued_txt)
            self.assertIn("mindmap flow", unqueued_txt)

            # UX-1: --reviews present -> empty-state review banner hidden
            self.assertFalse(page.locator("#studioReviewBanner").is_visible())

            # !FLOW_HTML fallback toast on JS/TS-only project (no --reviews -> UX-1 empty-state banner visible)
            page2 = browser.new_page(viewport={"width": 1366, "height": 768})
            ce2, pe2 = self._open_and_track_errors(page2, js_only_url)
            self.assertTrue(page2.locator("#studioReviewBanner").is_visible())
            banner_msg = page2.locator("#studioReviewBannerText").inner_text()
            self.assertIn("static_findings", banner_msg)
            self.assertIn("reviews.json", banner_msg)
            page2.locator("#btnCloseReviewBanner").click()
            self.assertFalse(page2.locator("#studioReviewBanner").is_visible())
            self.assertEqual(
                page2.locator("#tabFlow").evaluate("el => getComputedStyle(el).display"),
                "none",
            )
            self.assertNotEqual(
                page2.locator("#tabReport").evaluate("el => getComputedStyle(el).display"),
                "none",
            )
            a2 = page2.frame_locator("#frameArchmap")
            a2.locator(".node-group").first.wait_for(state="attached", timeout=10000)
            a2.locator("#searchInput").fill("app.ts")
            a2.locator("#codeDrawer.open #btnArchOpenFlow").wait_for(state="visible", timeout=5000)
            a2.locator("#btnArchOpenFlow").click()
            page2.locator("#studioToast").wait_for(state="visible", timeout=5000)
            self.assertIn("Flow Map", page2.locator("#studioToastText").inner_text())

            page2.locator('.studio-kbd-btn[data-view="report"]').click()
            r2 = page2.frame_locator("#frameReport")
            r2.locator("body.in-studio").wait_for(state="attached", timeout=10000)

            browser.close()
            self.assertEqual(ce + ce2, [])
            self.assertEqual(pe + pe2, [])

    def test_r1_cold_start_cross_tab_drilldown_without_prewarming(self) -> None:
        index_url = (self.out_dir / "index.html").as_uri()
        tr_index_url = (self.tr_dir / "index.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # 1. Fresh index.html -> cold-start Tab 3 (Audit Report) -> click orders.py finding -> cold-loads Tab 2 (Flow Map)
            p1 = browser.new_page(viewport={"width": 1366, "height": 768})
            ce1, pe1 = self._open_and_track_errors(p1, index_url)
            p1.locator("#tabReport").click()
            rf1 = p1.frame_locator("#frameReport")
            orders_btn = rf1.locator("#secActionable .loc-link", has_text="orders.py").first
            orders_btn.wait_for(state="visible", timeout=10000)
            orders_btn.click()
            p1.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)
            ff1 = p1.frame_locator("#frameFlow")
            ff1.locator("#flowBreadcrumb").wait_for(state="visible", timeout=10000)
            self.assertIn("orders.py", ff1.locator("#flowBreadcrumb").get_attribute("title") or "")
            p1.close()

            # 2. Fresh index.html -> Tab 1 (Architecture Map) search Cart.tsx -> #btnArchOpenFlow -> cold-loads Tab 2 with #flowNoticeBanner
            p2 = browser.new_page(viewport={"width": 1366, "height": 768})
            ce2, pe2 = self._open_and_track_errors(p2, index_url)
            af2 = p2.frame_locator("#frameArchmap")
            af2.locator(".node-group").first.wait_for(state="attached", timeout=10000)
            af2.locator("#searchInput").fill("Cart.tsx")
            af2.locator("#codeDrawer.open #btnArchOpenFlow").wait_for(state="visible", timeout=5000)
            af2.locator("#btnArchOpenFlow").click()
            p2.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)
            ff2 = p2.frame_locator("#frameFlow")
            ff2.locator("#flowNoticeBanner").wait_for(state="visible", timeout=10000)
            self.assertIn("Cart.tsx", ff2.locator("#flowNoticeText").inner_text())
            p2.close()

            # 3. Fresh Turkish index.html -> Tab 3 (Denetim Raporu) -> verify TR strings, module drill to Tab 1, and zero dotted-İ traps
            p3 = browser.new_page(viewport={"width": 1366, "height": 768})
            ce3, pe3 = self._open_and_track_errors(p3, tr_index_url)
            p3.locator("#tabReport").click()
            rf3 = p3.frame_locator("#frameReport")
            rf3.locator("#hdrActionable").wait_for(state="visible", timeout=10000)
            rep_tr_txt = rf3.locator("body").inner_text()
            self.assertIn("Doğrulanmış Bulgular", rep_tr_txt)
            self.assertIsNone(_DOTTED_I_TRAP_RE.search(rep_tr_txt), f"Dotted-İ trap in TR Audit Report: {rep_tr_txt}")
            arch_jump = rf3.locator("#secActionable .loc-link", has_text="Mimari").first
            arch_jump.wait_for(state="visible", timeout=5000)
            arch_jump.click()
            p3.locator("#tabArchmap.active").wait_for(state="attached", timeout=5000)
            af3 = p3.frame_locator("#frameArchmap")
            af3.locator("#codeDrawer.open #btnArchOpenReport").wait_for(state="visible", timeout=10000)
            af3.locator("#btnArchOpenReport").click()
            p3.locator("#tabReport.active").wait_for(state="attached", timeout=5000)
            rf3.locator("#scopeBanner.show").wait_for(state="visible", timeout=5000)
            rf3.locator("#btnClearScope").click()
            self.assertFalse(rf3.locator("#scopeBanner").evaluate("el => el.classList.contains('show')"))

            # Drill from Report -> Flow -> Report -> Studio Back button (↩ Geri)
            rf3.locator("#secActionable .loc-link", has_text="orders.py").first.click()
            p3.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)
            ff3 = p3.frame_locator("#frameFlow")
            ff3.locator("#btnFlowOpenReport").wait_for(state="visible", timeout=10000)
            ff3.locator("#btnFlowOpenReport").click()
            p3.locator("#tabReport.active").wait_for(state="attached", timeout=5000)
            p3.locator("#btnStudioBack").click()
            p3.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)
            p3.close()

            browser.close()
            self.assertEqual(ce1 + ce2 + ce3, [])
            self.assertEqual(pe1 + pe2 + pe3, [])

    def test_r2_mindmap_colors_badges_legend_viewport_search_and_accordion(self) -> None:
        mind_en_url = (self.mindmap_dir / "mindmap.html").as_uri()
        mind_tr_url = (self.tr_dir / "mindmap.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for vp in ({"width": 1366, "height": 768}, {"width": 1440, "height": 900}):
                page = browser.new_page(viewport=vp)
                ce, pe = self._open_and_track_errors(page, mind_en_url)

                # Legend visible & toggleable
                self.assertTrue(page.locator("#mindmapLegend").is_visible())

                # Expand DB module so focal hub file node (.node.accent) is visible and stays in viewport
                db_g = page.locator("#viewport g.node", has_text="DB").first
                db_g.click()
                box = db_g.bounding_box()
                self.assertIsNotNone(box)
                assert box is not None
                self.assertGreaterEqual(box["x"], 0)
                self.assertGreaterEqual(box["y"], 44)
                self.assertLessEqual(box["x"] + box["width"], vp["width"])
                self.assertLessEqual(box["y"] + box["height"], vp["height"])

                # No coral/red (#f43f5e) on collapsed normal nodes; hub accent nodes have ★ + amber stroke
                node_audit = page.evaluate("""() => {
                  const nodes = Array.from(document.querySelectorAll('#viewport g.node'));
                  const coralHits = [];
                  const accentNodes = [];
                  const badgeNodes = [];
                  for (const g of nodes) {
                    const rect = g.querySelector('rect');
                    const dot = g.querySelector('circle');
                    const texts = Array.from(g.querySelectorAll('text')).map(t => t.textContent || '');
                    const stroke = rect ? getComputedStyle(rect).stroke : '';
                    const fill = dot ? getComputedStyle(dot).fill : '';
                    const isAccent = g.classList.contains('accent');
                    if (!isAccent && (stroke.includes('244, 63, 94') || fill.includes('244, 63, 94'))) {
                      coralHits.push({ texts, stroke, fill });
                    }
                    if (isAccent) accentNodes.push({ texts, stroke, fill });
                    const rev = texts.find(t => t === '🔴' || t === '🟡');
                    if (rev) badgeNodes.push({ label: texts[0] || '', badge: rev });
                  }
                  return { coralHits, accentNodes, badgeNodes };
                }""")
                self.assertEqual(node_audit["coralHits"], [], f"Unexpected coral stroke/fill: {node_audit['coralHits']}")
                self.assertTrue(node_audit["accentNodes"], "Expected at least one focal hub .node.accent")
                self.assertTrue(any(a["texts"][0].startswith("★ ") for a in node_audit["accentNodes"]))

                # Review badges only on reviewed bug/risk modules (Services/DB) and NOT on unreviewed modules (Domain)
                badge_labels = {b["label"]: b["badge"] for b in node_audit["badgeNodes"]}
                self.assertEqual(badge_labels.get("Services"), "🔴")
                self.assertEqual(badge_labels.get("DB"), "🔴")
                self.assertNotIn("Domain", badge_labels)

                # 0-hit search shows "No matches"
                page.locator("#searchInput").fill("definitely_no_such_symbol_xyz")
                self.assertEqual(page.locator("#searchStatus").inner_text(), "No matches")
                self.assertTrue(page.locator("#searchInput").evaluate("el => el.classList.contains('no-match')"))

                # Search for reviewed node OrderService.process_checkout -> #panelReviewsSection auto-expands
                # and stays open when #panelCitationSection is opened
                page.locator("#searchInput").fill("orders.py")
                self.assertEqual(page.locator("#searchStatus").inner_text(), "")
                self.assertTrue(page.locator("#panelReviewsSection").evaluate("el => el.classList.contains('open')"))
                cit_hdr = page.locator("#panelCitationSection .acc-header")
                if page.locator("#panelCitationSection").is_visible():
                    cit_hdr.click()
                    self.assertTrue(page.locator("#panelCitationSection").evaluate("el => el.classList.contains('open')"))
                    self.assertTrue(page.locator("#panelReviewsSection").evaluate("el => el.classList.contains('open')"))

                self.assertEqual(ce, [])
                self.assertEqual(pe, [])
                page.close()

            # Turkish search 0-hit feedback + zero dotted-İ traps
            page_tr = browser.new_page(viewport={"width": 1366, "height": 768})
            ce_tr, pe_tr = self._open_and_track_errors(page_tr, mind_tr_url)
            page_tr.locator("#searchInput").fill("yok_boyle_sembol_xyz")
            self.assertEqual(page_tr.locator("#searchStatus").inner_text(), "Eşleşme yok")
            body_text = page_tr.locator("body").inner_text()
            self.assertIsNone(_DOTTED_I_TRAP_RE.search(body_text), f"Dotted-İ trap in TR MindMap: {body_text}")
            self.assertEqual(ce_tr, [])
            self.assertEqual(pe_tr, [])

            browser.close()

    def test_r3_archmap_toolbar_tour_diagnostics_zoom_and_light_contrast(self) -> None:
        studio_en_url = (self.out_dir / "index.html").as_uri()
        studio_tr_url = (self.tr_dir / "index.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1366, "height": 768})
            ce, pe = self._open_and_track_errors(page, studio_en_url)

            page.locator("#tabArchmap").click()
            af = page.frame_locator("#frameArchmap")
            af.locator("#btnResetView").wait_for(state="visible", timeout=10000)

            # Activate Fix Order scenario -> tour controls inside #scenarioFloatingCard, toolbar stays inside 1366px
            af.locator(".scenario-tab", has_text="Fix Order").click()
            self.assertTrue(af.locator("#scenarioFloatingCard").evaluate("el => el.classList.contains('active')"))
            self.assertGreater(af.locator("#scenarioFloatingCard #stepperControls").count(), 0)
            self.assertGreater(af.locator("#scenarioFloatingCard .floating-finding-btn").count(), 0)

            for btn_sel in ("#btnResetView", "#btnExportSvg"):
                rect = af.locator(btn_sel).bounding_box()
                self.assertIsNotNone(rect)
                assert rect is not None
                self.assertLessEqual(rect["x"] + rect["width"], 1366, f"{btn_sel} clipped past 1366px: {rect}")
                self.assertGreaterEqual(rect["x"], 0)
                self.assertLess(rect["y"], 100)

            af.locator("#btnCloseScenario").click()

            # Dynamic zoom label updates on zoom
            z_before = af.locator("#btnZoomReset").inner_text()
            af.locator("#btnZoomIn").click()
            z_after = af.locator("#btnZoomReset").inner_text()
            self.assertNotEqual(z_before, z_after)

            # Diagnostics Mode: 1 default overlay, "Bridges" text, left panel doesn't bury left nodes,
            # clicking untested hub opens #codeDrawer on exact target file above Diagnostics
            af.locator("#btnDiagnosticsMode").click()
            self.assertTrue(af.locator("#swDiagSpof").evaluate("el => el.classList.contains('active')"))
            for off_id in ("#swDiagBn", "#swDiagMst", "#swDiagBlind", "#swDiagCross"):
                self.assertFalse(af.locator(off_id).evaluate("el => el.classList.contains('active')"))
            self.assertIn("Bridges", af.locator("#swDiagSpof").inner_text())

            left_panel_box = af.locator("#diagLeftPanel").bounding_box()
            right_panel_box = af.locator("#diagRightPanel").bounding_box()
            self.assertIsNotNone(left_panel_box)
            self.assertIsNotNone(right_panel_box)
            assert left_panel_box is not None and right_panel_box is not None
            node_boxes = af.locator(".node-group").evaluate_all(
                "els => els.map(e => { const r = e.getBoundingClientRect(); return { x: r.x, right: r.right, y: r.y }; })"
            )
            min_node_x = min(nb["x"] for nb in node_boxes)
            self.assertGreaterEqual(
                min_node_x,
                left_panel_box["x"] + left_panel_box["width"] - 10,
                f"Left-most node buried under diagLeftPanel: min_x={min_node_x}, panel_right={left_panel_box['x'] + left_panel_box['width']}",
            )

            # Click untested hub finding for repository.py -> opens #codeDrawer on repository.py above diagRightPanel
            repo_row = af.locator("#diagFindingsList .diag-finding-item", has_text="repository.py").first
            repo_row.click()
            self.assertTrue(af.locator("#codeDrawer").evaluate("el => el.classList.contains('open')"))
            self.assertEqual(af.locator("#drawerFilePath").inner_text(), "src/shop/db/repository.py")
            z_drawer = int(af.locator("#codeDrawer").evaluate("el => getComputedStyle(el).zIndex"))
            z_panel = int(af.locator("#diagRightPanel").evaluate("el => getComputedStyle(el).zIndex"))
            self.assertGreater(z_drawer, z_panel)

            # Close drawer & Diagnostics, switch Studio to Light Theme -> check .edge-line contrast (#64748b)
            af.locator("#btnCloseDrawer").click()
            af.locator("#btnDiagnosticsMode").click()
            page.locator("#btnStudioTheme").click()
            af.locator("body[data-theme='light']").wait_for(state="attached", timeout=5000)
            page.wait_for_timeout(350)
            edge_stroke = af.locator(".edge-line").first.evaluate("el => getComputedStyle(el).stroke")
            self.assertEqual(edge_stroke, "rgb(100, 116, 139)")

            # Turkish Studio ArchMap: check "Köprü" and zero dotted-İ traps
            page_tr = browser.new_page(viewport={"width": 1366, "height": 768})
            ce_tr, pe_tr = self._open_and_track_errors(page_tr, studio_tr_url)
            page_tr.locator("#tabArchmap").click()
            af_tr = page_tr.frame_locator("#frameArchmap")
            af_tr.locator("#btnDiagnosticsMode").wait_for(state="visible", timeout=10000)
            af_tr.locator("#btnDiagnosticsMode").click()
            self.assertIn("Köprü", af_tr.locator("#swDiagSpof").inner_text())
            tr_text = af_tr.locator("body").inner_text()
            self.assertIsNone(_DOTTED_I_TRAP_RE.search(tr_text), f"Dotted-İ trap in TR ArchMap: {tr_text}")

            browser.close()
            self.assertEqual(ce + ce_tr, [])
            self.assertEqual(pe + pe_tr, [])

    def test_r4_flowmap_layout_bypass_queue_strips_and_tr_localization(self) -> None:
        orders_en_url = (self.out_dir / "orders_flow.html").as_uri()
        bypass_url = (self.edge_flow_dir / "bypass_flow.html").as_uri()
        edge_studio_url = (self.edge_flow_dir / "out" / "index.html").as_uri()
        tr_studio_url = (self.tr_dir / "index.html").as_uri()

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # 1. At 1366x768, .metrics-bar does not overlap START, SVG fits inside #flowStage,
            #    toggling explorer/code pane refits cleanly, AI Review Verdicts separated with red .sev-bug
            page = browser.new_page(viewport={"width": 1366, "height": 768})
            ce, pe = self._open_and_track_errors(page, orders_en_url)

            metrics_box = page.locator(".metrics-bar").bounding_box()
            start_box = page.locator("#flowViewport .cfg-node").first.bounding_box()
            stage_box = page.locator("#flowStage").bounding_box()
            vp_box = page.locator("#flowViewport").bounding_box()
            self.assertIsNotNone(metrics_box)
            self.assertIsNotNone(start_box)
            self.assertIsNotNone(stage_box)
            self.assertIsNotNone(vp_box)
            assert metrics_box and start_box and stage_box and vp_box
            self.assertLessEqual(metrics_box["y"] + metrics_box["height"], start_box["y"] + 1)
            self.assertGreaterEqual(vp_box["x"], stage_box["x"] - 4)
            self.assertLessEqual(vp_box["x"] + vp_box["width"], stage_box["x"] + stage_box["width"] + 4)

            # Toggle code pane off then back on -> SVG still fits inside #flowStage
            page.locator("#btnToggleCode").click()
            page.wait_for_timeout(120)
            stage_after = page.locator("#flowStage").bounding_box()
            vp_after = page.locator("#flowViewport").bounding_box()
            assert stage_after and vp_after
            self.assertLessEqual(vp_after["x"] + vp_after["width"], stage_after["x"] + stage_after["width"] + 4)
            page.locator("#btnToggleCode").click()

            # AI Review Verdicts separated in #aiReviewsStrip with red .sev-bug
            self.assertTrue(page.locator("#aiReviewsStrip").is_visible())
            self.assertGreater(page.locator("#aiReviewsList .finding-item.sev-bug").count(), 0)
            bug_border = page.locator("#aiReviewsList .finding-item.sev-bug").first.evaluate(
                "el => getComputedStyle(el).borderLeftColor"
            )
            self.assertEqual(bug_border, "rgb(244, 63, 94)")

            # 2. if-without-else False bypass routes laterally around True box + END omitted on all-return
            page_bp = browser.new_page(viewport={"width": 1366, "height": 768})
            ce_bp, pe_bp = self._open_and_track_errors(page_bp, bypass_url)
            bypass_info = page_bp.evaluate("""() => {
              const fn = FLOW_DATA.functions[0];
              const hasEnd = fn.nodes.some(n => n.kind === 'end');
              const trueEdge = fn.edges.find(e => e.kind === 'true');
              const trueNodeId = trueEdge ? trueEdge.to : null;
              const trueEl = trueNodeId ? document.getElementById('cfg_' + trueNodeId) : null;
              const falsePath = document.querySelector('#flowViewport path.cfg-edge.false');
              const d = falsePath ? falsePath.getAttribute('d') : '';
              const trueBox = trueEl ? trueEl.getBBox() : null;
              const trueTransform = trueEl ? trueEl.getAttribute('transform') : '';
              const m = /translate\\(([-0-9.]+),\\s*([-0-9.]+)\\)/.exec(trueTransform || '');
              const tx = m ? parseFloat(m[1]) : 0;
              const trueRight = trueBox ? (tx + trueBox.width) : 0;
              // Extract X coordinates from M/L/Q path segments
              const nums = (d.match(/-?\\d+(?:\\.\\d+)?/g) || []).map(Number);
              const xs = nums.filter((_, idx) => idx % 2 === 0);
              const maxPathX = xs.length ? Math.max(...xs) : 0;
              return { hasEnd, d, trueRight, maxPathX };
            }""")
            self.assertFalse(bypass_info["hasEnd"], "All-return branch_no_else should omit unreachable END")
            self.assertGreater(
                bypass_info["maxPathX"],
                bypass_info["trueRight"] + 10,
                f"False edge did not bypass True box laterally: {bypass_info}",
            )

            # 3. Long subpath FILE QUEUE counts unclipped & FLAGGED FUNCTIONS omits 0-flag clean_fn
            page_edge = browser.new_page(viewport={"width": 1366, "height": 768})
            ce_ed, pe_ed = self._open_and_track_errors(page_edge, edge_studio_url)
            page_edge.locator("#tabFlow").click()
            ef = page_edge.frame_locator("#frameFlow")
            ef.locator("#fileList .file-item").first.wait_for(state="visible", timeout=10000)

            counts_check = ef.locator("#fileList .file-item").first.evaluate("""el => {
              const itemR = el.getBoundingClientRect();
              const cnt = el.querySelector('.item-counts');
              const cntR = cnt.getBoundingClientRect();
              return {
                text: cnt.textContent,
                rightOk: cntR.right <= itemR.right + 1,
                notTruncated: cnt.scrollWidth <= cnt.clientWidth + 1
              };
            }""")
            self.assertIn("⚠", counts_check["text"])
            self.assertIn("🐞", counts_check["text"])
            self.assertTrue(counts_check["rightOk"], f"Counts clipped past file item: {counts_check}")
            self.assertTrue(counts_check["notTruncated"], f"Counts overflowed: {counts_check}")

            outline_text = ef.locator("#fnOutlineList").inner_text()
            self.assertIn("flagged_fn", outline_text)
            self.assertNotIn("clean_fn", outline_text)
            self.assertEqual(ef.locator("#outlineCount").inner_text(), "1")

            # Adaptive breadcrumb vs fnSelect combo & Flagged | All toggle
            self.assertTrue(ef.locator("#flowBreadcrumb").is_visible())
            self.assertFalse(ef.locator("#fnSelect").is_visible())

            # Clicking a static signal card focuses & centers the target CFG node in #flowStage
            ef.locator("#findingsList .finding-item").first.click()
            page_edge.wait_for_timeout(300)
            sel_in_stage = ef.locator("#flowStage").evaluate("""stage => {
              const sr = stage.getBoundingClientRect();
              const sel = stage.querySelector('.cfg-node.selected');
              if (!sel) return null;
              const nr = sel.getBoundingClientRect();
              const cx = nr.left + nr.width / 2;
              const cy = nr.top + nr.height / 2;
              return {
                insideX: cx > sr.left + 20 && cx < sr.right - 20,
                insideY: cy > sr.top + 20 && cy < sr.bottom - 20
              };
            }""")
            self.assertIsNotNone(sel_in_stage)
            self.assertTrue(sel_in_stage["insideX"] and sel_in_stage["insideY"], f"Selected CFG node not focused in stage: {sel_in_stage}")
            ef.locator("#btnOutlineAll").click()
            self.assertIn("clean_fn", ef.locator("#fnOutlineList").inner_text())
            self.assertGreater(int(ef.locator("#outlineCount").inner_text()), 1)
            ef.locator("#btnOutlineFlagged").click()
            self.assertEqual(ef.locator("#outlineCount").inner_text(), "1")
            ef.locator("#btnToggleExplorer").click()
            self.assertTrue(ef.locator("#fnSelect").is_visible())
            self.assertFalse(ef.locator("#flowBreadcrumb").is_visible())
            ef.locator("#btnToggleExplorer").click()
            self.assertTrue(ef.locator("#flowBreadcrumb").is_visible())
            self.assertFalse(ef.locator("#fnSelect").is_visible())

            # 4. Turkish Flow Map in Studio: red sev-bug on AI: Hata, zero dotted-İ traps, zero console errors
            page_tr = browser.new_page(viewport={"width": 1366, "height": 768})
            ce_tr, pe_tr = self._open_and_track_errors(page_tr, tr_studio_url)
            page_tr.locator("#tabFlow").click()
            ff_tr = page_tr.frame_locator("#frameFlow")
            ff_tr.locator("#aiReviewsList .finding-item.sev-bug").first.wait_for(state="visible", timeout=10000)
            self.assertIn("AI: Hata", ff_tr.locator("#aiReviewsList").inner_text())
            tr_flow_txt = ff_tr.locator("body").inner_text()
            self.assertIsNone(_DOTTED_I_TRAP_RE.search(tr_flow_txt), f"Dotted-İ trap in TR FlowMap: {tr_flow_txt}")

            browser.close()
            self.assertEqual(ce + ce_bp + ce_ed + ce_tr, [])
            self.assertEqual(pe + pe_bp + pe_ed + pe_tr, [])

    def test_r5_bridge_hover_dead_code_and_report_pagination(self) -> None:
        proj = Path(self._tmp.name) / "r5-proj"
        (proj / "app").mkdir(parents=True, exist_ok=True)
        (proj / "tests").mkdir(parents=True, exist_ok=True)
        (proj / "app" / "core.py").write_text(
            "def live_entry(x):\n"
            "    return x + 1\n\n"
            "def _unused_helper():\n"
            "    return 42\n\n"
            "def only_tested_fn():\n"
            "    return 99\n",
            encoding="utf-8",
        )
        (proj / "app" / "main.py").write_text(
            "from app.core import live_entry\n\n"
            "def main():\n"
            "    return live_entry(5)\n",
            encoding="utf-8",
        )
        (proj / "tests" / "test_core.py").write_text(
            "from app.core import only_tested_fn\n\n"
            "def test_it():\n"
            "    assert only_tested_fn() == 99\n",
            encoding="utf-8",
        )
        # 28 risk reviews + 1 explicit DEAD-UNREF-01 review to exercise pagination (>25) & Dead Code tab
        reviews = [
            {
                "code": f"R5-{idx:02d}",
                "file": "app/core.py",
                "target": "live_entry",
                "line": 2,
                "verdict": "risk",
                "title": f"Synthetic risk item {idx}",
            }
            for idx in range(1, 29)
        ]
        reviews.append({
            "code": "DEAD-UNREF-01",
            "file": "app/core.py",
            "target": "_unused_helper",
            "line": 5,
            "verdict": "info",
            "kind": "dead_code_unreferenced",
            "title": "Orphan helper confirmed unused",
            "explanation": "No callers in production or UI.",
        })
        # Non-dead-code 'ok' review without flag on only_tested_fn: must NOT hide only_tested_fn from Dead Code!
        reviews.append({
            "code": "R5-OK-01",
            "file": "app/core.py",
            "target": "only_tested_fn",
            "line": 8,
            "verdict": "ok",
            "title": "Return value shape is intentional",
        })
        rev_path = proj / "reviews.json"
        rev_path.write_text(json.dumps(reviews), encoding="utf-8")
        r5_out = proj / "out"
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "mindmap.py"),
                "build",
                str(proj),
                "-o",
                str(r5_out),
                "--lang",
                "tr",
                "--reviews",
                str(rev_path),
            ],
            check=True,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # 1. Archmap bridges have zero inline pill labels / toggle, keep native tooltip, drawer click & module focus
            p_arch = browser.new_page(viewport={"width": 1440, "height": 900})
            ce_a, pe_a = self._open_and_track_errors(p_arch, (self.tr_dir / "architecture.html").as_uri())
            p_arch.locator("#toggleBridgeApi").click()
            self.assertEqual(
                p_arch.locator(".bridge-pill-rect, .bridge-pill-text, #toggleBridgeLabels").count(),
                0,
            )
            tip_txt = p_arch.locator("#bridgeApiLayer .bridge-group title").first.text_content() or ""
            self.assertIn("Eşleşen HTTP uç noktaları", tip_txt)

            # Selecting a module node activates connected bridges & dims unrelated bridges
            first_from = p_arch.locator("#bridgeApiLayer .bridge-group").first.get_attribute("data-from")
            self.assertTrue(first_from)
            p_arch.locator(f"#node_{first_from}").click(force=True)
            self.assertGreater(p_arch.locator(".bridge-group.focus-active").count(), 0)
            p_arch.keyboard.press("Escape")
            self.assertEqual(p_arch.locator(".bridge-group.focus-active").count(), 0)
            self.assertEqual(p_arch.locator(".bridge-group.focus-dimmed").count(), 0)

            # 2. Studio Report: Pagination (25/page -> Next -> All) + Dead Code tab & drill-down
            p_rep = browser.new_page(viewport={"width": 1440, "height": 900})
            ce_r, pe_r = self._open_and_track_errors(p_rep, (r5_out / "index.html").as_uri())
            p_rep.locator("#tabReport").click()
            rf = p_rep.frame_locator("#frameReport")
            rf.locator("#kpiGrid .kpi-card").first.wait_for(state="visible", timeout=10000)

            # 28 risk items paginated at 25/page; DEAD-UNREF-01 excluded from actionable
            self.assertEqual(rf.locator("#secActionable .finding-card").count(), 25)
            pager = rf.locator('.pager-bar[data-pager="actionable"]')
            self.assertIn("1–25 / 28", pager.inner_text())
            pager.locator("button.pager-btn").nth(1).click()
            self.assertEqual(rf.locator("#secActionable .finding-card").count(), 3)
            self.assertIn("26–28 / 28", pager.inner_text())

            # Switch page size to All ("0") -> all 28 cards visible, pager disappears
            rf.locator("#reportPageSize").select_option("0")
            self.assertEqual(rf.locator("#secActionable .finding-card").count(), 28)
            self.assertEqual(rf.locator('.pager-bar[data-pager="actionable"]').count(), 0)

            # Dead Code KPI separates 1 AI-verified entry from +2 unreviewed AST candidates (main & only_tested_fn)
            dead_kpi = rf.locator("#kpiGrid .kpi-card", has_text="Ölü Kod")
            self.assertEqual(dead_kpi.locator(".kpi-val").inner_text(), "1")
            self.assertIn("+2 aday", dead_kpi.locator(".kpi-lbl").inner_text())

            # Dead Code filter pill opens #secDeadCode with _unused_helper (AI Verified) & only_tested_fn (Test-Only Candidate)
            rf.locator("#filterPills .filter-pill", has_text="Ölü Kod").click()
            dead_txt = rf.locator("#wrapDeadCode").inner_text()
            self.assertIn("DEAD-UNREF-01", dead_txt)
            self.assertIn("_unused_helper", dead_txt)
            self.assertIn("AI Doğrulamalı", dead_txt)
            self.assertIn("only_tested_fn", dead_txt)

            # Unreviewed sub-filter isolates unreviewed AST candidate (only_tested_fn)
            rf.locator("#deadTierPills .filter-pill", has_text="İncelenmemiş Aday").click()
            self.assertIn("only_tested_fn", rf.locator("#wrapDeadCode").inner_text())
            self.assertNotIn("_unused_helper", rf.locator("#wrapDeadCode").inner_text())

            # Tier sub-filter isolates test_only
            rf.locator("#deadTierPills .filter-pill", has_text="Yalnız Testte").click()
            self.assertIn("only_tested_fn", rf.locator("#wrapDeadCode").inner_text())
            self.assertNotIn("_unused_helper", rf.locator("#wrapDeadCode").inner_text())

            # Drill from Dead Code row to Flow tab (tab switch arrives via async postMessage)
            rf.locator("#wrapDeadCode .loc-link", has_text="Akış").first.click()
            p_rep.locator("#tabFlow.active").wait_for(state="attached", timeout=5000)

            browser.close()
            self.assertEqual(ce_a + ce_r, [])
            self.assertEqual(pe_a + pe_r, [])


if __name__ == "__main__":
    unittest.main()
