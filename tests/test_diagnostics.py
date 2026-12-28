"""Tests for Phase 12c: diagnostics.py (SPOF, centrality, MST, balance, blind spots, evidence) and mindmap_audit."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.diagnostics import (  # noqa: E402
    SCHEMA_VERSION,
    compute_centrality,
    compute_mst,
    compute_tree_balance,
    find_articulation_and_bridges,
    run_audit,
)
from mindmap_design.mcp_server import handle as mcp_handle  # noqa: E402


class TestDiagnosticsEngine(unittest.TestCase):
    def test_articulation_points_and_bridges_dumbbell(self):
        # Two triangles (a-b-c) and (d-e-f) connected by a single bridge (c-d)
        nodes = ["a", "b", "c", "d", "e", "f"]
        edges = [
            ("a", "b"), ("b", "c"), ("c", "a"),
            ("c", "d"),
            ("d", "e"), ("e", "f"), ("f", "d"),
        ]
        ap, bridges = find_articulation_and_bridges(nodes, edges)
        self.assertEqual(ap, ["c", "d"])
        self.assertEqual(bridges, [{"from": "c", "to": "d"}])

    def test_brandes_centrality_star_hub_and_mst(self):
        nodes = ["hub", "n1", "n2", "n3"]
        dir_edges = [("n1", "hub"), ("hub", "n2"), ("hub", "n3"), ("n2", "n3")]
        cent = compute_centrality(nodes, dir_edges)
        self.assertGreater(cent["hub"]["betweenness"], cent["n1"]["betweenness"])
        self.assertGreater(cent["hub"]["betweenness"], cent["n2"]["betweenness"])

        mst = compute_mst(nodes, [("n1", "hub", 5), ("hub", "n2", 4), ("hub", "n3", 3), ("n2", "n3", 1)])
        self.assertEqual(mst["edge_count"], 3)
        self.assertEqual(mst["total_weight"], 12)

    def test_tree_balance_flags_oversized_module(self):
        mods = [
            {"id": "a", "title": "A", "files": ["a1.py", "a2.py"]},
            {"id": "b", "title": "B", "files": ["b1.py", "b2.py"]},
            {"id": "mega", "title": "Mega", "files": [f"m{i}.py" for i in range(15)]},
        ]
        bal = compute_tree_balance(mods)
        self.assertEqual(bal["max_files"], 15)
        self.assertEqual(len(bal["outliers"]), 1)
        self.assertEqual(bal["outliers"][0]["id"], "mega")

    def test_large_graph_falls_back_to_module_centrality(self):
        # 305 files across 3 modules -> must fall back to centrality_level == "module"
        files = {f"m{i % 3}/f{i}.py": {"role": "code", "symbols": [], "imports": []} for i in range(305)}
        modules = [
            {"id": f"m{k}", "title": f"M{k}", "files": [f"m{k}/f{i}.py" for i in range(k, 305, 3)]}
            for k in range(3)
        ]
        data = {"files": files, "edges": [["m0/f0.py", "m1/f1.py", 1], ["m1/f1.py", "m2/f2.py", 1]]}
        res = run_audit(data, modules)
        self.assertEqual(res["schema_version"], SCHEMA_VERSION)
        self.assertEqual(res["summary"]["centrality_level"], "module")
        self.assertEqual(res["articulation_points"], [{"node": "m1", "evidence": "verified"}])

    def test_blind_spots_evidence_separation_and_cli_mcp(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            (proj / "core").mkdir(parents=True)
            (proj / "api").mkdir(parents=True)
            (proj / "core" / "hub.py").write_text(
                "def shared():\n"
                "    try:\n"
                "        return 1\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )
            (proj / "api" / "one.py").write_text("from core.hub import shared\ndef f1(): return shared()\n", encoding="utf-8")
            (proj / "api" / "two.py").write_text("from core.hub import shared\ndef f2(): return shared()\n", encoding="utf-8")
            (proj / "core" / "orphan.py").write_text("def unused(): return 0\n", encoding="utf-8")
            (proj / "reviews.json").write_text(
                json.dumps([
                    {"code": "G-1", "verdict": "gap", "file": "core/hub.py", "title": "Missing retry policy"},
                ]),
                encoding="utf-8",
            )

            build_buf = io.StringIO()
            with redirect_stdout(build_buf):
                self.assertEqual(cli_main(["build", str(proj), "-o", str(proj / "mindmap-out"), "--cache"]), 0)
            self.assertIn("Scanned", build_buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["audit", str(proj), "--reviews", str(proj / "reviews.json"), "--json"])
            self.assertEqual(rc, 0)
            audit_json = json.loads(buf.getvalue())
            self.assertTrue(any(h["file"] == "core/hub.py" for h in audit_json["blind_spots"]["untested_hubs"]))
            self.assertTrue(any(f["file"] == "core/orphan.py" for f in audit_json["blind_spots"]["isolated_files"]))
            self.assertTrue(any(s["file"] == "core/hub.py" for s in audit_json["blind_spots"]["swallowed_exception_hotspots"]))
            self.assertEqual(len(audit_json["ghost_nodes"]), 1)
            self.assertEqual(audit_json["ghost_nodes"][0]["evidence"], "ai_hypothesis")

            resp = mcp_handle(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                 "params": {"name": "mindmap_audit", "arguments": {"project": str(proj), "reviews": "reviews.json"}}},
                workspace_root=tmp,
            )
            self.assertFalse(resp["result"]["isError"], resp)
            sc = resp["result"]["structuredContent"]
            self.assertEqual(sc["schema_version"], SCHEMA_VERSION)
            self.assertEqual(sc["ghost_nodes"][0]["evidence"], "ai_hypothesis")

            # Scoped build writes static_findings.json under scopes/<dir>/; audit --scope must load it
            scoped_out = proj / "scoped-out"
            scoped_buf = io.StringIO()
            with redirect_stdout(scoped_buf):
                self.assertEqual(cli_main(["build", str(proj), "-o", str(scoped_out), "--scope", "core", "--cache"]), 0)
            self.assertIn("Scoped output", scoped_buf.getvalue())
            self.assertFalse((scoped_out / "static_findings.json").exists())
            resp_scoped = mcp_handle(
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "mindmap_audit", "arguments": {"project": str(proj), "output": str(scoped_out), "scope": "core"}}},
                workspace_root=tmp,
            )
            self.assertFalse(resp_scoped["result"]["isError"], resp_scoped)
            hotspots = resp_scoped["result"]["structuredContent"]["blind_spots"]["swallowed_exception_hotspots"]
            self.assertTrue(any(s["file"] == "core/hub.py" for s in hotspots))


if __name__ == "__main__":
    unittest.main()
