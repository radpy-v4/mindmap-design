"""Content-hash incremental cache tests (roadmap A5)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.config import Config  # noqa: E402
from mindmap_design.scanner import CodeGraph, _git_blob_sha1  # noqa: E402


def _bump_mtime(path: Path, seconds: int = 120) -> None:
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + seconds * 1_000_000_000))


class ContentHashCacheTests(unittest.TestCase):
    def _project(self, base: Path) -> Path:
        (base / "a.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
        (base / "b.py").write_text("def beta():\n    return alpha()\n", encoding="utf-8")
        cache = base / "mindmap-out" / "code_graph.json"
        CodeGraph(Config(root=base)).scan().save(cache)
        return cache

    def test_touched_but_identical_file_is_reused_via_hash(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            cache = self._project(base)
            _bump_mtime(base / "a.py")  # e.g. git checkout rewrote the file with identical bytes

            with mock.patch.object(CodeGraph, "_parse_python", autospec=True,
                                   side_effect=AssertionError("must not re-parse")):
                g = CodeGraph(Config(root=base)).scan(cache_path=cache)
            self.assertEqual(g.cache_hits, 2)
            self.assertEqual(g.hash_hits, 1)
            self.assertIn("alpha", g.definitions)
            # the new mtime is persisted so the next run takes the fast path again
            self.assertEqual(g.files["a.py"]["mtime_ns"], (base / "a.py").stat().st_mtime_ns)
            g.save(cache)
            g2 = CodeGraph(Config(root=base)).scan(cache_path=cache)
            self.assertEqual((g2.cache_hits, g2.hash_hits), (2, 0))

    def test_same_size_different_content_is_reparsed(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            cache = self._project(base)
            (base / "a.py").write_text("def omega():\n    return 1\n", encoding="utf-8")  # same length
            _bump_mtime(base / "a.py")
            g = CodeGraph(Config(root=base)).scan(cache_path=cache)
            self.assertEqual((g.cache_hits, g.hash_hits), (1, 0))
            self.assertIn("omega", g.definitions)
            self.assertNotIn("alpha", g.definitions)

    def test_cache_without_blobs_still_works(self):
        import json

        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            cache = self._project(base)
            sc = cache.with_name("scan_cache.json")
            payload = json.loads(sc.read_text(encoding="utf-8"))
            payload.pop("file_blobs")
            sc.write_text(json.dumps(payload), encoding="utf-8")
            _bump_mtime(base / "a.py")
            g = CodeGraph(Config(root=base)).scan(cache_path=cache)
            self.assertEqual((g.cache_hits, g.hash_hits), (1, 0))
            self.assertIn("alpha", g.definitions)

    def test_crlf_content_parses_like_read_text(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "w.py").write_bytes(b"def win():\r\n    return 1\r\n\r\ndef two():\r\n    return 2\r\n")
            g = CodeGraph(Config(root=base)).scan()
            self.assertEqual(g.files["w.py"]["lines"], 6)
            self.assertEqual(sorted(g.definitions), ["two", "win"])

    def test_blob_hash_matches_git_hash_object(self):
        data = b"print('hi')\n"
        try:
            out = subprocess.run(["git", "hash-object", "--stdin"], input=data, capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git not available")
        self.assertEqual(_git_blob_sha1(data), out.stdout.decode().strip())


if __name__ == "__main__":
    unittest.main()
