import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hopper_suite import mcp_bridge

class TestMcpBridgeReadBoundary(unittest.TestCase):
    def test_targeted_and_default_reads_and_boundary_denials(self):
        with tempfile.TemporaryDirectory() as td:
            tr = Path(td).resolve()
            (tr / "alpha.blood").write_text("fn alpha() -> i32 { 1 }\n", encoding="utf-8")
            (tr / "README.md").write_text("# Doc\n", encoding="utf-8")
            (tr / "secret.env").write_text("KEY=123\n", encoding="utf-8")
            orig_root = mcp_bridge.ROOT
            mcp_bridge.ROOT = tr
            try:
                r_all = mcp_bridge.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "read_hopper_files", "arguments": {}}})
                txt_all = r_all["result"]["content"][0]["text"]
                self.assertIn("=== alpha.blood ===", txt_all)
                self.assertNotIn("README.md", txt_all)

                r_doc = mcp_bridge.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "read_hopper_files", "arguments": {"filename": "README.md"}}})
                self.assertEqual(r_doc["result"]["content"][0]["text"], "=== README.md ===\n# Doc\n")

                for bad in ["../outside.blood", "C:\\Windows\\System32\\drivers\\etc\\hosts", "secret.env", "sub/alpha.blood"]:
                    r_bad = mcp_bridge.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "read_hopper_files", "arguments": {"filename": bad}}})
                    self.assertTrue(r_bad["result"]["content"][0]["text"].startswith("DENIED:"))
            finally:
                mcp_bridge.ROOT = orig_root

if __name__ == "__main__":
    unittest.main(verbosity=2)
