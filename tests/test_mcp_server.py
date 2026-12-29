import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.mcp_server import (  # noqa: E402
    _FORBIDDEN_SCHEMA_COMBINATORS,
    _QUERY_MODE_ALLOWED_KEYS,
    MAX_OUTPUT_CHARS,
    MAX_TOOL_INPUT_SCHEMA_BYTES,
    TOOLS,
    _bound_structured,
    _truncate_text,
    handle,
    serve,
)
from mindmap_design.query import QUERY_KINDS  # noqa: E402

SAMPLE = ROOT / "examples" / "sample-shop"


def _run_cli(argv: list[str], max_chars: int = MAX_OUTPUT_CHARS) -> str:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(argv)
    text = (out.getvalue() + err.getvalue()).strip()
    if code:
        raise RuntimeError(text or f"command failed with exit code {code}")
    return _truncate_text(text, max_chars) or "ok"


def rpc(method, params=None, mid=1):
    return handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


class McpServerTests(unittest.TestCase):
    def test_initialize_and_list(self):
        init_res = rpc("initialize")["result"]
        self.assertEqual(init_res["serverInfo"]["name"], "mindmap-design")
        self.assertTrue(init_res.get("instructions", "").strip(), "initialize must publish server instructions")
        for tool_name in ("mindmap_build", "mindmap_query", "mindmap_flow", "mindmap_findings", "mindmap_review_context", "mindmap_diff", "mindmap_audit"):
            self.assertIn(tool_name, init_res["instructions"])
        names = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
        self.assertEqual(
            names,
            {"mindmap_build", "mindmap_query", "mindmap_flow", "mindmap_findings", "mindmap_review_context", "mindmap_diff", "mindmap_audit"},
        )

    def test_notification_has_no_response(self):
        self.assertIsNone(handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_unknown_method(self):
        self.assertEqual(rpc("nope")["error"]["code"], -32601)

    def test_build_then_query(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            r = rpc("tools/call", {"name": "mindmap_build",
                                   "arguments": {"project": str(SAMPLE), "output": tmp}})
            self.assertFalse(r["result"]["isError"], r)
            self.assertTrue((Path(tmp) / "code_graph.json").is_file())
        r = rpc("tools/call", {"name": "mindmap_query",
                               "arguments": {"kind": "file", "target": "routes.py", "project": str(SAMPLE)}})
        self.assertFalse(r["result"]["isError"], r)
        self.assertIn("routes.py", r["result"]["content"][0]["text"])
        json.dumps(r)  # response must be serialisable

    def test_bad_arguments_are_in_band_errors(self):
        r = rpc("tools/call", {"name": "mindmap_query", "arguments": {}})
        self.assertTrue(r["result"]["isError"])

    def test_query_limit_and_output_cap(self):
        r = rpc("tools/call", {"name": "mindmap_query",
                               "arguments": {"kind": "callers", "target": "Order", "project": str(SAMPLE), "limit": 1}})
        self.assertFalse(r["result"]["isError"], r)
        self.assertIn("[truncated: showing 1 of", r["result"]["content"][0]["text"])

        big = _run_cli(["flow", str(SAMPLE / "src" / "shop" / "services" / "orders.py"), "--json"], max_chars=250)
        self.assertIn("chars omitted]", big)
        self.assertLessEqual(len(big), 320)

    def test_batch_and_invalid_non_dict_requests(self):
        self.assertEqual(handle("bad")["error"]["code"], -32600)
        self.assertEqual(handle([])["error"]["code"], -32600)
        batch = handle([
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "initialize"},
        ])
        self.assertIsInstance(batch, list)
        self.assertEqual(len(batch), 2)
        self.assertEqual(batch[0]["id"], 1)
        self.assertEqual(batch[1]["id"], 2)

    def test_workspace_root_confinement(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MINDMAP_MCP_ROOT", None)
            default_blocked = rpc("tools/call", {"name": "mindmap_flow", "arguments": {"file": "../outside.py"}})
            self.assertTrue(default_blocked["result"]["isError"])
            self.assertIn("escapes workspace root", default_blocked["result"]["content"][0]["text"])

        with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": str(SAMPLE)}):
            blocked = rpc("tools/call", {"name": "mindmap_flow", "arguments": {"file": "../outside.py"}})
            self.assertTrue(blocked["result"]["isError"])
            self.assertIn("escapes workspace root", blocked["result"]["content"][0]["text"])

            allowed = rpc("tools/call", {"name": "mindmap_flow",
                                         "arguments": {"file": "src/shop/services/orders.py"}})
            self.assertFalse(allowed["result"]["isError"], allowed)

    def test_protocol_version_negotiation(self):
        r1 = rpc("initialize", {"protocolVersion": "2025-03-26"})
        self.assertEqual(r1["result"]["protocolVersion"], "2025-03-26")
        r_latest = rpc("initialize", {"protocolVersion": "2025-11-25"})
        self.assertEqual(r_latest["result"]["protocolVersion"], "2025-11-25")
        r2 = rpc("initialize", {"protocolVersion": "1999-01-01"})
        self.assertEqual(r2["result"]["protocolVersion"], "2024-11-05")

    def test_build_default_output_resolves_inside_project_not_mcp_root(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as parent:
            subproj = Path(parent) / "subproj"
            subproj.mkdir()
            (subproj / "app.py").write_text("def greet():\n    return 1\n", encoding="utf-8")

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": parent}):
                res = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(subproj)}})
                self.assertFalse(res["result"]["isError"], res)
                self.assertTrue((subproj / "mindmap-out" / "code_graph.json").is_file())
                self.assertFalse((Path(parent) / "mindmap-out").exists())

                q = rpc("tools/call", {"name": "mindmap_query",
                                       "arguments": {"kind": "file", "target": "app.py", "project": str(subproj)}})
                self.assertFalse(q["result"]["isError"], q)
                self.assertIn("greet", q["result"]["content"][0]["text"])

                escaped = rpc("tools/call", {"name": "mindmap_build",
                                             "arguments": {"project": str(subproj), "output": "../../outside"}})
                self.assertTrue(escaped["result"]["isError"])
                self.assertIn("escapes workspace root", escaped["result"]["content"][0]["text"])

    def test_serve_root_cli_flag(self):
        reqs = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                        "params": {"name": "mindmap_flow", "arguments": {"file": "src/shop/services/orders.py"}}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                        "params": {"name": "mindmap_flow", "arguments": {"file": "../outside.py"}}}),
        ]) + "\n"
        stdin, stdout = io.StringIO(reqs), io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MINDMAP_MCP_ROOT", None)
            with mock.patch.object(sys, "stdin", stdin), mock.patch.object(sys, "stdout", stdout):
                rc = serve(["--root", str(SAMPLE)])
        self.assertEqual(rc, 0)
        lines = [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(lines), 2)
        self.assertFalse(lines[0]["result"]["isError"], lines[0])
        self.assertTrue(lines[1]["result"]["isError"])
        self.assertIn("escapes workspace root", lines[1]["result"]["content"][0]["text"])

    def test_build_supports_lang_hotspots_and_reviews(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "app.py").write_text(
                "def risky(x):\n"
                "    try:\n"
                "        return x + 1\n"
                "    except Exception:\n"
                "        pass\n"
                "def ok():\n"
                "    return 1\n",
                encoding="utf-8",
            )
            reviews_file = proj / "reviews.json"
            reviews_file.write_text(json.dumps([{
                "code": "REV-1",
                "verdict": "bug",
                "file": "app.py",
                "target": "risky",
                "title": "Swallows exception",
            }]), encoding="utf-8")

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                res = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {
                        "project": str(proj),
                        "lang": "tr",
                        "hotspots": 1,
                        "reviews": "reviews.json",
                    },
                })
                self.assertFalse(res["result"]["isError"], res)
                findings_text = (proj / "mindmap-out" / "static_findings.md").read_text(encoding="utf-8")
                docs_text = (proj / "mindmap-out" / "docs" / "README.md").read_text(encoding="utf-8")
                self.assertIn("Statik Bulgular", findings_text)
                self.assertIn("REV-1", findings_text)
                self.assertIn("Mimari Dokümantasyon Merkezi", docs_text)

                bad_lang = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(proj), "lang": "de"}})
                self.assertTrue(bad_lang["result"]["isError"])
                bad_hs = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(proj), "hotspots": 0}})
                self.assertTrue(bad_hs["result"]["isError"])
                esc_rev = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "reviews": "../../outside.json"},
                })
                self.assertTrue(esc_rev["result"]["isError"])
                self.assertIn("escapes workspace root", esc_rev["result"]["content"][0]["text"])

    def test_tool_schemas_have_descriptions_defaults_and_annotations(self):
        tools = {t["name"]: t for t in rpc("tools/list")["result"]["tools"]}
        for name, tool in tools.items():
            self.assertTrue(tool.get("description", "").strip(), f"{name} missing description")
            ann = tool.get("annotations") or {}
            for key in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
                self.assertIn(key, ann, f"{name} missing annotation {key}")
            for prop_name, prop in tool["inputSchema"]["properties"].items():
                self.assertTrue(
                    prop.get("description", "").strip(),
                    f"{name}.{prop_name} missing description",
                )
            for out_name, out_prop in tool["outputSchema"]["properties"].items():
                self.assertTrue(
                    out_prop.get("description", "").strip(),
                    f"{name}.outputSchema.{out_name} missing description",
                )

        self.assertFalse(tools["mindmap_build"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["mindmap_query"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["mindmap_flow"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["mindmap_findings"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["mindmap_review_context"]["annotations"]["readOnlyHint"])

        build_props = tools["mindmap_build"]["inputSchema"]["properties"]
        self.assertEqual(build_props["project"]["default"], ".")
        self.assertEqual(build_props["output"]["default"], "mindmap-out")
        self.assertEqual(build_props["lang"]["default"], "en")
        self.assertEqual(build_props["hotspots"]["default"], 20)
        self.assertEqual(build_props["hotspots"]["minimum"], 1)
        self.assertEqual(build_props["refresh_readmes"]["type"], "boolean")
        self.assertIs(build_props["refresh_readmes"]["default"], False)
        self.assertEqual(build_props["include_tests"]["type"], "boolean")
        self.assertIs(build_props["include_tests"]["default"], False)
        self.assertIn("report", build_props)
        self.assertIn("scope", build_props)

        find_props = tools["mindmap_findings"]["inputSchema"]["properties"]
        self.assertEqual(find_props["limit"]["default"], 50)
        self.assertEqual(find_props["limit"]["minimum"], 1)
        self.assertEqual(find_props["limit"]["maximum"], 200)
        self.assertIs(find_props["unreviewed_only"]["default"], False)
        self.assertEqual(find_props["lang"]["default"], "en")

        query_props = tools["mindmap_query"]["inputSchema"]["properties"]
        self.assertEqual(query_props["project"]["default"], ".")
        self.assertEqual(query_props["limit"]["default"], 40)
        self.assertEqual(query_props["limit"]["minimum"], 1)
        self.assertEqual(query_props["limit"]["maximum"], 200)
        self.assertEqual(query_props["kind"]["enum"], list(QUERY_KINDS))
        self.assertEqual(tools["mindmap_query"]["inputSchema"]["required"], ["kind"])
        self.assertEqual(query_props["depth"]["minimum"], 1)
        self.assertEqual(query_props["depth"]["maximum"], 5)

        ctx_schema = tools["mindmap_review_context"]["inputSchema"]
        self.assertEqual(ctx_schema["required"], ["symbols"])
        self.assertEqual(ctx_schema["properties"]["context_lines"]["default"], 5)
        self.assertEqual(ctx_schema["properties"]["limit"]["default"], 15)

    def test_build_refresh_readmes_preserves_and_overwrites(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                first = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(proj)}})
                self.assertFalse(first["result"]["isError"], first)
                readmes = list((proj / "mindmap-out" / "docs" / "modules").glob("**/README.md"))
                self.assertTrue(readmes, "expected module README.md to be generated")
                readme = readmes[0]
                readme.write_text(readme.read_text(encoding="utf-8") + "\nCUSTOM-NOTE\n", encoding="utf-8")

                preserved = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "refresh_readmes": False},
                })
                self.assertFalse(preserved["result"]["isError"], preserved)
                self.assertIn("CUSTOM-NOTE", readme.read_text(encoding="utf-8"))

                refreshed = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "refresh_readmes": True},
                })
                self.assertFalse(refreshed["result"]["isError"], refreshed)
                self.assertNotIn("CUSTOM-NOTE", readme.read_text(encoding="utf-8"))

                bad = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "refresh_readmes": "yes"},
                })
                self.assertTrue(bad["result"]["isError"])

    def test_flow_returns_valid_json_with_functions_on_large_files(self):
        with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": str(ROOT)}):
            r_scan = rpc("tools/call", {"name": "mindmap_flow", "arguments": {"file": "mindmap_design/scanner.py"}})
            self.assertFalse(r_scan["result"]["isError"], r_scan)
            text_scan = r_scan["result"]["content"][0]["text"]
            self.assertLessEqual(len(text_scan), 16000)
            payload_scan = json.loads(text_scan)
            self.assertNotIn("source_lines", payload_scan)
            self.assertGreaterEqual(len(payload_scan["functions"]), 5)

            r_fn = rpc("tools/call", {
                "name": "mindmap_flow",
                "arguments": {"file": "mindmap_design/cli.py", "function": "cmd_build"},
            })
            self.assertFalse(r_fn["result"]["isError"], r_fn)
            payload_fn = json.loads(r_fn["result"]["content"][0]["text"])
            self.assertEqual(payload_fn["functions"][0]["name"], "cmd_build")
            self.assertTrue(payload_fn["functions"][0]["nodes"])
            self.assertTrue(payload_fn["functions"][0]["edges"])

            with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                big_py = Path(tmp) / "many.py"
                big_py.write_text(
                    "\n".join(
                        f"def fn_{i}(x):\n    if x > {i}:\n        return x\n    return 0\n"
                        for i in range(150)
                    ),
                    encoding="utf-8",
                )
                r_big = rpc("tools/call", {"name": "mindmap_flow", "arguments": {"file": str(big_py)}})
                self.assertFalse(r_big["result"]["isError"], r_big)
                text_big = r_big["result"]["content"][0]["text"]
                self.assertLessEqual(len(text_big), 16000)
                payload_big = json.loads(text_big)
                self.assertTrue(payload_big["truncated"])
                self.assertEqual(payload_big["total_functions"], 150)
                self.assertTrue(any(f.get("cfg_omitted") for f in payload_big["functions"]))

    def test_mindmap_findings_tool_filters_freshness_and_missing_error(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "services").mkdir(parents=True)
            (proj / "services" / "worker.py").write_text(
                "def risky(x):\n"
                "    try:\n"
                "        return x + 1\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )
            (proj / "reviews.json").write_text(json.dumps([{
                "code": "AUD-1", "verdict": "bug", "file": "services/worker.py", "target": "risky", "title": "bug",
            }]), encoding="utf-8")

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                missing = rpc("tools/call", {"name": "mindmap_findings", "arguments": {"project": str(proj)}})
                self.assertTrue(missing["result"]["isError"])
                self.assertIn("mindmap_build", missing["result"]["content"][0]["text"])

                built = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(proj)}})
                self.assertFalse(built["result"]["isError"], built)
                self.assertTrue((proj / "mindmap-out" / "static_findings.json").is_file())

                with mock.patch("mindmap_design.flow.analyze_python_source", side_effect=AssertionError("must not re-parse")):
                    res = rpc("tools/call", {
                        "name": "mindmap_findings",
                        "arguments": {"project": str(proj), "scope": "services", "flag": "SWALLOWED_EXCEPTION"},
                    })
                self.assertFalse(res["result"]["isError"], res)
                txt = res["result"]["content"][0]["text"]
                self.assertIn("SWALLOWED_EXCEPTION", txt)
                self.assertIn("services/worker.py", txt)

                unrev = rpc("tools/call", {
                    "name": "mindmap_findings",
                    "arguments": {"project": str(proj), "unreviewed_only": True, "reviews": "reviews.json"},
                })
                self.assertFalse(unrev["result"]["isError"], unrev)
                self.assertIn("0/", unrev["result"]["content"][0]["text"])

                (proj / "services" / "worker.py").write_text("def risky(x):\n    return x\n", encoding="utf-8")
                stale = rpc("tools/call", {"name": "mindmap_findings", "arguments": {"project": str(proj)}})
                self.assertFalse(stale["result"]["isError"], stale)
                self.assertIn("WARNING:", stale["result"]["content"][0]["text"])

                esc = rpc("tools/call", {
                    "name": "mindmap_findings",
                    "arguments": {"project": str(proj), "output": "../../outside"},
                })
                self.assertTrue(esc["result"]["isError"])
                self.assertIn("escapes workspace root", esc["result"]["content"][0]["text"])

    def test_mindmap_build_report_parameter(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
            (proj / "reviews.json").write_text(json.dumps([{
                "code": "F-01", "verdict": "risk", "file": "app.py", "target": "run", "title": "Check edge",
            }]), encoding="utf-8")

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                no_rev = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "report": "audit.md"},
                })
                self.assertTrue(no_rev["result"]["isError"])

                esc_rep = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "reviews": "reviews.json", "report": "../../audit.md"},
                })
                self.assertTrue(esc_rep["result"]["isError"])

                ok_rep = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "reviews": "reviews.json", "report": "mindmap-out/audit.md"},
                })
                self.assertFalse(ok_rep["result"]["isError"], ok_rep)
                self.assertTrue((proj / "mindmap-out" / "audit.md").is_file())
                self.assertIn("F-01", (proj / "mindmap-out" / "audit.md").read_text(encoding="utf-8"))

    def test_mindmap_query_v232_kinds_and_validation(self):
        ov = rpc("tools/call", {"name": "mindmap_query", "arguments": {"kind": "overview", "project": str(SAMPLE)}})
        self.assertFalse(ov["result"]["isError"], ov)
        ov_txt = ov["result"]["content"][0]["text"]
        self.assertIn("Overview:", ov_txt)
        self.assertIn("Hub symbols", ov_txt)

        sr = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "search", "target": "route:/orders", "project": str(SAMPLE)},
        })
        self.assertFalse(sr["result"]["isError"], sr)
        self.assertIn("[route]", sr["result"]["content"][0]["text"])

        cal = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "callees", "target": "OrderService.process_checkout", "depth": 2, "project": str(SAMPLE)},
        })
        self.assertFalse(cal["result"]["isError"], cal)
        self.assertIn("OrderRepository.save", cal["result"]["content"][0]["text"])

        tr = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "trace", "target": "OrderRepository.save", "depth": 3, "project": str(SAMPLE)},
        })
        self.assertFalse(tr["result"]["isError"], tr)
        self.assertIn("process_checkout", tr["result"]["content"][0]["text"])

        no_tgt = rpc("tools/call", {"name": "mindmap_query", "arguments": {"kind": "search", "project": str(SAMPLE)}})
        self.assertTrue(no_tgt["result"]["isError"])

        bad_depth = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "trace", "target": "OrderRepository.save", "depth": 6, "project": str(SAMPLE)},
        })
        self.assertTrue(bad_depth["result"]["isError"])

    def test_mindmap_review_context_built_and_standalone(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "svc.py").write_text(
                "def compute(x):\n"
                "    try:\n"
                "        return x + 1\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )
            (proj / "test_svc.py").write_text(
                "from svc import compute\n\n"
                "def test_compute():\n"
                "    assert compute(1) == 2\n",
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                # Standalone (no static_findings.json yet -> falls back to flow)
                standalone = rpc("tools/call", {
                    "name": "mindmap_review_context",
                    "arguments": {"project": str(proj), "symbols": ["compute"], "lang": "tr"},
                })
                self.assertFalse(standalone["result"]["isError"], standalone)
                st_txt = standalone["result"]["content"][0]["text"]
                self.assertIn("SWALLOWED_EXCEPTION", st_txt)
                self.assertIn("test_svc.py", st_txt)
                self.assertIn("kaynak=flow", st_txt)

                # After mindmap_build -> uses static_findings.json
                bld = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(proj)}})
                self.assertFalse(bld["result"]["isError"], bld)
                built = rpc("tools/call", {
                    "name": "mindmap_review_context",
                    "arguments": {"project": str(proj), "symbols": ["compute"]},
                })
                self.assertFalse(built["result"]["isError"], built)
                b_txt = built["result"]["content"][0]["text"]
                self.assertIn("source=static_findings.json", b_txt)
                self.assertIn("SWALLOWED_EXCEPTION", b_txt)

                # Validation & confinement errors
                empty = rpc("tools/call", {"name": "mindmap_review_context", "arguments": {"project": str(proj), "symbols": []}})
                self.assertTrue(empty["result"]["isError"])
                esc = rpc("tools/call", {
                    "name": "mindmap_review_context",
                    "arguments": {"project": str(proj), "symbols": ["compute"], "output": "../../outside"},
                })
                self.assertTrue(esc["result"]["isError"])

    def test_mindmap_build_scope_and_reviews_directory(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "mod_a").mkdir(parents=True)
            (proj / "mod_b").mkdir(parents=True)
            (proj / "mod_a" / "alpha.py").write_text(
                "def alpha_fn():\n"
                "    try:\n"
                "        return 1\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )
            (proj / "mod_b" / "beta.py").write_text("def beta_fn():\n    return 2\n", encoding="utf-8")
            rev_dir = proj / "reviews"
            rev_dir.mkdir()
            (rev_dir / "mod_a.json").write_text(json.dumps([{
                "code": "F-01", "file": "mod_a/alpha.py", "target": "alpha_fn",
                "flag": "SWALLOWED_EXCEPTION", "line": 4, "verdict": "bug", "title": "Swallowed",
            }]), encoding="utf-8")
            (rev_dir / "mod_b.json").write_text(json.dumps([{
                "code": "F-01", "file": "mod_b/beta.py", "target": "beta_fn",
                "verdict": "ok", "title": "Safe",
            }]), encoding="utf-8")

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                scoped = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {"project": str(proj), "scope": "mod_a", "reviews": "reviews"},
                })
                self.assertFalse(scoped["result"]["isError"], scoped)
                self.assertTrue((proj / "mindmap-out" / "code_graph.json").is_file())
                self.assertTrue((proj / "mindmap-out" / "scopes" / "mod_a" / "index.html").is_file())
                sf_md = (proj / "mindmap-out" / "scopes" / "mod_a" / "static_findings.md").read_text(encoding="utf-8")
                self.assertIn("mod_a:F-01", sf_md)

                f_res = rpc("tools/call", {
                    "name": "mindmap_findings",
                    "arguments": {
                        "project": str(proj),
                        "output": "mindmap-out/scopes/mod_a",
                        "flag": "SWALLOWED_EXCEPTION",
                        "reviews": "reviews",
                        "unreviewed_only": True,
                    },
                })
                self.assertFalse(f_res["result"]["isError"], f_res)
                self.assertIn("No matching static findings", f_res["result"]["content"][0]["text"])

                f_unrev = rpc("tools/call", {
                    "name": "mindmap_findings",
                    "arguments": {
                        "project": str(proj),
                        "output": "mindmap-out/scopes/mod_a",
                        "reviews": "reviews",
                        "unreviewed_only": True,
                    },
                })
                self.assertFalse(f_unrev["result"]["isError"], f_unrev)
                self.assertIn("INCONSISTENT_RETURN", f_unrev["result"]["content"][0]["text"])

    def test_all_tools_define_output_schema_and_return_matching_structured_content(self):
        tools_res = rpc("tools/list")["result"]["tools"]
        by_name = {t["name"]: t for t in tools_res}
        for name, tool in by_name.items():
            self.assertIn("outputSchema", tool, f"{name} missing outputSchema")
            self.assertEqual(tool["outputSchema"].get("type"), "object")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "app").mkdir(parents=True)
            (proj / "app" / "mod.py").write_text(
                "def risky(x):\n"
                "    try:\n"
                "        return x + 1\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                calls = [
                    ("mindmap_build", {"project": str(proj)}),
                    ("mindmap_query", {"project": str(proj), "kind": "overview"}),
                    ("mindmap_flow", {"file": str(proj / "app" / "mod.py")}),
                    ("mindmap_findings", {"project": str(proj)}),
                    ("mindmap_review_context", {"project": str(proj), "symbols": ["risky"]}),
                    ("mindmap_audit", {"project": str(proj)}),
                ]
                for tool_name, arguments in calls:
                    res = rpc("tools/call", {"name": tool_name, "arguments": arguments})
                    self.assertFalse(res["result"]["isError"], f"{tool_name}: {res}")
                    self.assertIn("structuredContent", res["result"], f"{tool_name} missing structuredContent")
                    _assert_matches_schema(self, res["result"]["structuredContent"], by_name[tool_name]["outputSchema"])

    def test_mcp_schema_lean_structured_bounded_and_multi_symbol_budget(self):
        tools_len = len(json.dumps(TOOLS, ensure_ascii=False))
        self.assertLessEqual(tools_len, 12000, f"TOOLS schema too large: {tools_len}")

        big_ctx = {
            "lang": "en",
            "stale": False,
            "items": [
                {
                    "found": True,
                    "name": f"fn_{i}",
                    "source": ("line_of_code()\n" * 1200),
                    "callers": [{"caller": f"c_{j}"} for j in range(30)],
                    "callees": [{"name": f"d_{j}", "contract": "x" * 400} for j in range(20)],
                }
                for i in range(3)
            ],
        }
        bounded_ctx = _bound_structured(big_ctx, MAX_OUTPUT_CHARS)
        self.assertLessEqual(len(json.dumps(bounded_ctx, ensure_ascii=False, separators=(",", ":"))), MAX_OUTPUT_CHARS)
        self.assertTrue(bounded_ctx["truncated"])
        self.assertEqual(len(bounded_ctx["items"]), 3)

        big_generic = {"kind": "callers", "items": [{"file": "a.py", "line": i} for i in range(2000)]}
        bounded_gen = _bound_structured(big_generic, MAX_OUTPUT_CHARS)
        self.assertLessEqual(len(json.dumps(bounded_gen, ensure_ascii=False, separators=(",", ":"))), MAX_OUTPUT_CHARS)
        self.assertTrue(bounded_gen["truncated"])

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "mod.py").write_text(
                "\n".join(
                    f"def fn_{i}():\n" + "".join(f"    x_{k} = {k}\n" for k in range(110)) + "    return 1\n"
                    for i in range(3)
                ),
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                res = rpc("tools/call", {
                    "name": "mindmap_review_context",
                    "arguments": {"project": str(proj), "symbols": ["fn_0", "fn_1", "fn_2"]},
                })
                self.assertFalse(res["result"]["isError"], res)
                txt = res["result"]["content"][0]["text"]
                for fn_name in ("fn_0", "fn_1", "fn_2"):
                    self.assertIn(fn_name, txt)

    def test_each_tool_input_schema_is_flat_and_within_5kb_budget(self):
        tools = rpc("tools/list")["result"]["tools"]
        self.assertEqual(set(_QUERY_MODE_ALLOWED_KEYS), set(QUERY_KINDS))
        for tool in tools:
            name = tool["name"]
            schema = tool["inputSchema"]
            self.assertEqual(schema.get("type"), "object", f"{name} root inputSchema must be type='object'")
            for bad_key in (*_FORBIDDEN_SCHEMA_COMBINATORS, "$defs", "definitions"):
                self.assertNotIn(bad_key, schema, f"{name} root inputSchema must stay flat (found {bad_key!r})")
            for prop_name, prop_schema in (schema.get("properties") or {}).items():
                for bad_key in _FORBIDDEN_SCHEMA_COMBINATORS:
                    self.assertNotIn(bad_key, prop_schema, f"{name}.{prop_name} must not use {bad_key!r}")
            compact_bytes = len(json.dumps(schema, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            pretty_bytes = len(json.dumps(schema, ensure_ascii=False, indent=2).encode("utf-8"))
            self.assertLess(
                compact_bytes,
                MAX_TOOL_INPUT_SCHEMA_BYTES,
                f"{name} compact inputSchema exceeds 5KB budget: {compact_bytes} bytes",
            )
            self.assertLess(
                pretty_bytes,
                MAX_TOOL_INPUT_SCHEMA_BYTES,
                f"{name} indented inputSchema exceeds 5KB budget: {pretty_bytes} bytes",
            )

    def test_mode_specific_and_tool_allowed_keys_on_validation_errors(self):
        # 1. mindmap_query mode-incompatible parameter: 'depth' on kind='callers'
        r_depth = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "callers", "target": "Order", "depth": 2, "project": str(SAMPLE)},
        })
        self.assertTrue(r_depth["result"]["isError"])
        txt_depth = r_depth["result"]["content"][0]["text"]
        self.assertIn("allowed_keys: ['kind', 'target', 'project', 'limit']", txt_depth)
        self.assertIn("kind='trace'", txt_depth)

        # 2. mindmap_query mode-incompatible parameter: 'limit' on kind='file', 'depth' on kind='deps'
        r_file = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "file", "target": "routes.py", "limit": 5, "project": str(SAMPLE)},
        })
        self.assertTrue(r_file["result"]["isError"])
        self.assertIn("allowed_keys: ['kind', 'target', 'project']", r_file["result"]["content"][0]["text"])

        r_deps = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "deps", "target": "routes.py", "depth": 1, "project": str(SAMPLE)},
        })
        self.assertTrue(r_deps["result"]["isError"])
        self.assertIn("allowed_keys: ['kind', 'target', 'project']", r_deps["result"]["content"][0]["text"])

        # 3. mindmap_query hallucinated parameter name ('symbol' instead of 'target') and missing 'target'
        r_sym = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "callers", "symbol": "Order", "project": str(SAMPLE)},
        })
        self.assertTrue(r_sym["result"]["isError"])
        self.assertIn("allowed_keys: ['kind', 'target', 'project', 'limit']", r_sym["result"]["content"][0]["text"])

        r_no_tgt = rpc("tools/call", {
            "name": "mindmap_query",
            "arguments": {"kind": "search", "project": str(SAMPLE)},
        })
        self.assertTrue(r_no_tgt["result"]["isError"])
        self.assertIn("allowed_keys: ['kind', 'target', 'project', 'limit']", r_no_tgt["result"]["content"][0]["text"])

        # 4. mindmap_query missing/invalid 'kind' -> shows top-level mindmap_query allowed_keys
        r_no_kind = rpc("tools/call", {"name": "mindmap_query", "arguments": {}})
        self.assertTrue(r_no_kind["result"]["isError"])
        self.assertIn(
            "allowed_keys: ['kind', 'target', 'project', 'depth', 'limit', 'offset', 'reviews', 'unreviewed_only', 'lang']",
            r_no_kind["result"]["content"][0]["text"],
        )

        # 5. Other tools: unknown parameter and non-object arguments return tool-specific allowed_keys
        r_flow = rpc("tools/call", {"name": "mindmap_flow", "arguments": {"path": "foo.py"}})
        self.assertTrue(r_flow["result"]["isError"])
        self.assertIn("allowed_keys: ['file', 'function']", r_flow["result"]["content"][0]["text"])

        r_non_obj = rpc("tools/call", {"name": "mindmap_flow", "arguments": ["foo.py"]})
        self.assertTrue(r_non_obj["result"]["isError"])
        self.assertIn("allowed_keys: ['file', 'function']", r_non_obj["result"]["content"][0]["text"])

    def test_build_no_html_honours_strict_reviews_report_and_arch_rules(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "domain").mkdir(parents=True)
            (proj / "ui").mkdir(parents=True)
            (proj / "domain" / "core.py").write_text(
                "from ui.page import render\n\ndef compute(x):\n    return render(x)\n",
                encoding="utf-8",
            )
            (proj / "ui" / "page.py").write_text("def render(x):\n    return x\n", encoding="utf-8")
            (proj / "mindmap.config.json").write_text(
                json.dumps({
                    "modules": [
                        {"id": "domain", "title": "Domain", "include": ["domain/*"]},
                        {"id": "ui", "title": "UI", "include": ["ui/*"]},
                    ],
                    "forbid_deps": {"domain": ["ui"]},
                }),
                encoding="utf-8",
            )
            (proj / "good_reviews.json").write_text(
                json.dumps([{
                    "code": "REV-01",
                    "file": "domain/core.py",
                    "target": "compute",
                    "line": 4,
                    "verdict": "risk",
                    "before": "return render(x)",
                    "title": "Layer leak",
                }]),
                encoding="utf-8",
            )
            (proj / "bad_reviews.json").write_text(
                json.dumps([{
                    "code": "REV-BAD",
                    "file": "domain/core.py",
                    "target": "nonexistent_fn",
                    "line": 4,
                    "verdict": "bug",
                    "before": "return render(x)",
                    "title": "Missing target",
                }]),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                # 1. MCP no_html writes code_graph.json, docs, and report without HTML
                ok_res = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {
                        "project": str(proj),
                        "no_html": True,
                        "reviews": "good_reviews.json",
                        "strict_reviews": True,
                        "report": "mindmap-out/audit_report.md",
                    },
                })
                self.assertFalse(ok_res["result"]["isError"], ok_res)
                self.assertTrue((proj / "mindmap-out" / "code_graph.json").is_file())
                self.assertTrue((proj / "mindmap-out" / "docs" / "README.md").is_file())
                self.assertTrue((proj / "mindmap-out" / "audit_report.md").is_file())
                self.assertFalse((proj / "mindmap-out" / "index.html").exists())

                # 2. no_html still fails under strict_reviews when a review target is invalid
                bad_res = rpc("tools/call", {
                    "name": "mindmap_build",
                    "arguments": {
                        "project": str(proj),
                        "no_html": True,
                        "reviews": "bad_reviews.json",
                        "strict_reviews": True,
                    },
                })
                self.assertTrue(bad_res["result"]["isError"])
                self.assertIn("target 'nonexistent_fn' not found", bad_res["result"]["content"][0]["text"])

            # 3. CLI --no-html --fail-on-arch-violations still exits non-zero on forbidden dependency
            with self.assertRaises(RuntimeError) as ctx:
                _run_cli(["build", str(proj), "-o", str(proj / "mindmap-out"), "--no-html", "--fail-on-arch-violations"])
            self.assertIn("Arch violations", str(ctx.exception))

    def test_r2_mindmap_build_uses_build_result_without_regex(self):
        from mindmap_design.cli import BuildResult

        fake = BuildResult(
            files_scanned=17,
            symbols_count=42,
            modules_count=4,
            edges_count=9,
            lines=["Custom localized summary without English numbers"],
        )
        with mock.patch("mindmap_design.mcp_server.build_project", return_value=fake):
            res = rpc("tools/call", {
                "name": "mindmap_build",
                "arguments": {"project": str(SAMPLE), "output": "custom-out"},
            })
        self.assertFalse(res["result"]["isError"], res)
        sc = res["result"]["structuredContent"]
        self.assertEqual(sc["files_scanned"], 17)
        self.assertEqual(sc["modules"], 4)
        self.assertIn("Custom localized summary", sc["summary"])

    def test_r11_rejects_float_and_string_for_int_parameters(self):
        r_float = rpc("tools/call", {"name": "mindmap_query", "arguments": {"kind": "overview", "project": str(SAMPLE), "limit": 3.7}})
        self.assertTrue(r_float["result"]["isError"])
        self.assertIn("integer", r_float["result"]["content"][0]["text"])

        r_str = rpc("tools/call", {"name": "mindmap_build", "arguments": {"project": str(SAMPLE), "hotspots": "abc"}})
        self.assertTrue(r_str["result"]["isError"])
        self.assertIn("integer", r_str["result"]["content"][0]["text"])


def _assert_matches_schema(tc: unittest.TestCase, value: object, schema: dict) -> None:
    expected = schema.get("type")
    if expected == "object":
        tc.assertIsInstance(value, dict)
        for req in schema.get("required") or []:
            tc.assertIn(req, value, f"missing required field {req!r}")
        for prop, sub in (schema.get("properties") or {}).items():
            if prop in value and value[prop] is not None:
                _assert_matches_schema(tc, value[prop], sub)
    elif expected == "array":
        tc.assertIsInstance(value, list)
    elif expected == "string":
        tc.assertIsInstance(value, str)
    elif expected == "integer":
        tc.assertIsInstance(value, int)
        tc.assertNotIsInstance(value, bool)
    elif expected == "boolean":
        tc.assertIsInstance(value, bool)


if __name__ == "__main__":
    unittest.main()
