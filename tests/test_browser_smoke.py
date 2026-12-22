from __future__ import annotations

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


@unittest.skipUnless(HAS_CHROMIUM, "Playwright Chromium not available")
class BrowserSmokeTests(unittest.TestCase):
    out_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out_dir = Path(cls._tmp.name) / "sample-shop-out"
        sample_dir = ROOT / "examples" / "sample-shop"
        reviews_file = sample_dir / "reviews.json"
        cmd_build = [
            sys.executable,
            str(ROOT / "mindmap.py"),
            "build",
            str(sample_dir),
            "-o",
            str(cls.out_dir),
            "--reviews",
            str(reviews_file),
        ]
        subprocess.run(cmd_build, check=True, cwd=str(ROOT), capture_output=True, text=True)
        cmd_flow = [
            sys.executable,
            str(ROOT / "mindmap.py"),
            "flow",
            str(sample_dir / "src" / "shop" / "services" / "orders.py"),
            "-o",
            str(cls.out_dir / "orders_flow.html"),
            "--reviews",
            str(reviews_file),
        ]
        subprocess.run(cmd_flow, check=True, cwd=str(ROOT), capture_output=True, text=True)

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
        index_url = (self.out_dir / "index.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            console_errors, page_errors = self._open_and_track_errors(page, index_url)

            page.locator("#tabArchmap").click()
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
            page.locator("#tabMindmap").click()
            mind_frame = page.frame_locator("#frameMindmap")
            mind_frame.locator("body.in-studio").wait_for(state="attached", timeout=10000)
            self.assertTrue(
                mind_frame.locator("body").evaluate("el => el.classList.contains('in-studio')")
            )

            theme_btn = page.locator("#btnStudioTheme")
            before_light = page.locator("html").evaluate("el => el.classList.contains('light')")
            theme_btn.click()
            after_light = page.locator("html").evaluate("el => el.classList.contains('light')")
            self.assertNotEqual(before_light, after_light)

            browser.close()
            self.assertEqual(console_errors, [], f"Console errors: {console_errors}")
            self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

    def test_mindmap_and_flow_render_and_zoom(self) -> None:
        mind_url = (self.out_dir / "mindmap.html").as_uri()
        flow_url = (self.out_dir / "orders_flow.html").as_uri()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            page_m = browser.new_page(viewport={"width": 1440, "height": 900})
            ce_m, pe_m = self._open_and_track_errors(page_m, mind_url)
            self.assertGreater(page_m.locator("svg g").count(), 0)

            page_f = browser.new_page(viewport={"width": 1440, "height": 900})
            ce_f, pe_f = self._open_and_track_errors(page_f, flow_url)
            self.assertGreater(page_f.locator("svg g").count(), 0)
            zoom_btn = page_f.locator("#zoomOutBtn")
            if zoom_btn.count() > 0:
                lbl_before = page_f.locator("#zoomPct").inner_text()
                zoom_btn.click()
                lbl_after = page_f.locator("#zoomPct").inner_text()
                self.assertNotEqual(lbl_before, lbl_after)

            browser.close()
            self.assertEqual(ce_m, [], f"Mindmap console errors: {ce_m}")
            self.assertEqual(pe_m, [], f"Mindmap page errors: {pe_m}")
            self.assertEqual(ce_f, [], f"Flow console errors: {ce_f}")
            self.assertEqual(pe_f, [], f"Flow page errors: {pe_f}")


if __name__ == "__main__":
    unittest.main()
