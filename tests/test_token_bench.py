"""Tests for reproducible MCP token benchmark script (roadmap A11)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmarks.token_bench import format_markdown_table, run_benchmark  # noqa: E402
from benchmarks.token_bench import main as bench_main  # noqa: E402


class TokenBenchmarkTests(unittest.TestCase):
    def test_benchmark_runs_on_sample_shop_and_reports_both_baselines(self):
        sample = ROOT / "examples" / "sample-shop"
        report = run_benchmark(sample, label="sample-shop")
        self.assertEqual(len(report["tasks"]), 5)
        for row in report["tasks"]:
            self.assertIn("full_file_baseline", row)
            self.assertIn("targeted_slice_baseline", row)
            self.assertIn("mcp", row)
            expected_turns = 2 if row["id"] == "target_discovery_and_review" else 1
            self.assertEqual(row["mcp"]["turns"], expected_turns)
            self.assertGreater(row["full_file_baseline"]["raw_tokens"], 0)
            self.assertGreater(row["targeted_slice_baseline"]["raw_tokens"], 0)
            self.assertGreater(row["mcp"]["raw_tokens"], 0)
        self.assertTrue(report["drift_detection"]["drift_detected"])

        md = format_markdown_table(report)
        self.assertIn("Targeted-Slice Baseline", md)
        self.assertIn("sample-shop", md)

    def test_cli_synthetic_mode_writes_json_report(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            out_json = Path(tmp) / "bench.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = bench_main(["--files", "80", "--json-out", str(out_json), "--markdown"])
            self.assertEqual(rc, 0)
            self.assertIn("Targeted-Slice Baseline", buf.getvalue())
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertGreaterEqual(payload["repo_stats"]["files"], 80)
            self.assertEqual(len(payload["tasks"]), 5)


if __name__ == "__main__":
    unittest.main()
