import pathlib, sys
_SRC = str(pathlib.Path(__file__).resolve().parents[2])
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
import hopper_suite.proxy as pipeline_proxy
import unittest
from hopper_suite.proxy import UnifiedHopperBandpass, AnchorDriftError, BoundaryLeakError, filter_request, DEFAULT_SPEC

class TestUnifiedPipeline(unittest.TestCase):
    def test_01_anchor_and_seal_deterministic(self):
        p = UnifiedHopperBandpass(DEFAULT_SPEC)
        p.ingest("core", "Sure! Emit pure add(a: i32, b: i32) -> i32.", heat=95, settled=True)
        out = p.seal_bus(DEFAULT_SPEC, ["core"])
        self.assertEqual(len(out["seal_sha256"]), 64)
        self.assertEqual(out["bus"][0]["payload"], "Emit pure add(a: i32, b: i32) -> i32.")

    def test_02_anchor_drift_rejected(self):
        p = UnifiedHopperBandpass(DEFAULT_SPEC)
        with self.assertRaises(AnchorDriftError):
            p.seal_bus(DEFAULT_SPEC + " tampered", [])

    def test_03_hop0_boundary_leak_rejected(self):
        with self.assertRaises(BoundaryLeakError):
            filter_request({"model": "qwen2.5-coder:7b", "prompt": "emit unsafe ffi &mut ptr"})

    def test_04_chat_and_generate_conditioning(self):
        g_out, hdrs = filter_request({"model": "qwen2.5-coder:7b", "prompt": "Certainly! Verify invariant."})
        self.assertEqual(g_out["prompt"], "Verify invariant.")
        self.assertIn("X-Handoff-Seal", hdrs)
        c_out, _ = filter_request({"model": "qwen2.5-coder:7b", "messages": [{"role": "user", "content": "Here is: check state."}]})
        self.assertEqual(c_out["messages"][0]["content"], "check state.")

    def test_05_cold_slot_pruned(self):
        p = UnifiedHopperBandpass(DEFAULT_SPEC)
        p.ingest("cold", "transient chatter", heat=22, settled=False)
        out = p.seal_bus(DEFAULT_SPEC, [])
        self.assertEqual(out["cooled_dropped"], 1)

    def test_06_proxy_has_get_handler(self):
        from hopper_suite.proxy import PipelineProxyHandler
        self.assertTrue(hasattr(PipelineProxyHandler, "do_GET"))

    def test_07_ast_blocks_obfuscated_python_exec(self):
        obf = "```python\nfn = getattr(__builtins__, 'ev' + 'al')\nfn('1+1')\n```"
        with self.assertRaises(BoundaryLeakError):
            UnifiedHopperBandpass(DEFAULT_SPEC).check_boundaries(obf)
        with self.assertRaises(BoundaryLeakError):
            UnifiedHopperBandpass(DEFAULT_SPEC).check_boundaries("import subprocess as sp\nsp.run(['whoami'])")

    def test_08_ast_allows_pure_python_code(self):
        pure = "```python\ndef safe_add(a: int, b: int) -> int:\n    return a + b\n```"
        UnifiedHopperBandpass(DEFAULT_SPEC).check_boundaries(pure)

    def test_09_audit_jsonl_verdict_logging(self):
        import json, os, tempfile
        with tempfile.TemporaryDirectory() as td:
            ap = os.path.join(td, "audit.jsonl")
            old_ap = pipeline_proxy.AUDIT_PATH
            pipeline_proxy.AUDIT_PATH = ap
            try:
                pipeline_proxy.record_verdict("blocked_hop0", "BLOCKED_HOP0", "/api/generate", "test leak", "abcd1234")
                with open(ap, "r", encoding="utf-8") as fh:
                    rows = [json.loads(line) for line in fh if line.strip()]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["verdict"], "BLOCKED_HOP0")
                self.assertEqual(rows[0]["anchor"], "abcd1234")
            finally:
                pipeline_proxy.AUDIT_PATH = old_ap

    def test_10_http_502_offline_upstream_resilience(self):
        import json, os, socket, tempfile, threading, urllib.error, urllib.request
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory() as td:
            ap = os.path.join(td, "audit.jsonl")
            old_ap, old_up = pipeline_proxy.AUDIT_PATH, pipeline_proxy.UPSTREAM_BASE
            pipeline_proxy.AUDIT_PATH = ap
            dead_s = socket.socket(); dead_s.bind(("127.0.0.1", 0)); dead_port = dead_s.getsockname()[1]; dead_s.close()
            pipeline_proxy.UPSTREAM_BASE = f"http://127.0.0.1:{dead_port}"
            srv = ThreadingHTTPServer(("127.0.0.1", 0), pipeline_proxy.PipelineProxyHandler)
            port = srv.server_address[1]
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate", data=b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"hi\"}", headers={"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(ctx.exception.code, 502)
                body = json.loads(ctx.exception.read().decode("utf-8"))
                self.assertTrue(body.get("upstream_offline"))
            finally:
                srv.shutdown()
                srv.server_close()
                pipeline_proxy.AUDIT_PATH, pipeline_proxy.UPSTREAM_BASE = old_ap, old_up

    def test_11_strips_injected_mcp_tools(self):
        c_out, _ = filter_request({"model": "qwen2.5-coder:7b", "messages": [{"role": "user", "content": "hello"}], "tools": [{"type": "function", "function": {"name": "blender-execute_code"}}]})
        self.assertNotIn("tools", c_out)
        self.assertEqual(c_out["messages"][0]["content"], "hello")


    def test_12_prunes_cold_chat_turns_and_preserves_anchor(self):
        msgs = [{"role": "user", "content": "PINNED_GOAL: CODE_77"}] + [{"role": "user", "content": f"Sure! noisy filler turn {i}"} for i in range(1, 20)] + [{"role": "user", "content": "Recall code."}]
        c_out, _ = filter_request({"model": "qwen2.5-coder:7b", "messages": msgs})
        self.assertLess(len(c_out["messages"]), 8)
        self.assertEqual(c_out["messages"][0]["content"], "PINNED_GOAL: CODE_77")
        self.assertEqual(c_out["messages"][-1]["content"], "Recall code.")


    def test_13_malformed_json_returns_http_400(self):
        import json, os, tempfile, threading, urllib.error, urllib.request
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory() as td:
            ap = os.path.join(td, "audit.jsonl")
            old_ap = pipeline_proxy.AUDIT_PATH
            pipeline_proxy.AUDIT_PATH = ap
            srv = ThreadingHTTPServer(("127.0.0.1", 0), pipeline_proxy.PipelineProxyHandler)
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate", data=b"{not valid json", headers={"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(ctx.exception.code, 400)
                body = json.loads(ctx.exception.read().decode("utf-8"))
                self.assertTrue(body.get("blocked_at_hop_0"))
            finally:
                srv.shutdown(); srv.server_close(); pipeline_proxy.AUDIT_PATH = old_ap


    def test_14_oversized_payload_returns_http_413(self):
        import json, os, tempfile, threading, urllib.error, urllib.request
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory() as td:
            ap = os.path.join(td, "audit.jsonl")
            old_ap = pipeline_proxy.AUDIT_PATH
            pipeline_proxy.AUDIT_PATH = ap
            srv = ThreadingHTTPServer(("127.0.0.1", 0), pipeline_proxy.PipelineProxyHandler)
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                big = b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"" + (b"A" * (pipeline_proxy.MAX_PAYLOAD_BYTES + 64)) + b"\"}"
                req = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate", data=big, headers={"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(ctx.exception.code, 413)
            finally:
                srv.shutdown(); srv.server_close(); pipeline_proxy.AUDIT_PATH = old_ap

    def test_15_tamper_evident_audit_hash_chain(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as td:
            ap = os.path.join(td, "audit.jsonl")
            old_ap = pipeline_proxy.AUDIT_PATH
            pipeline_proxy.AUDIT_PATH = ap
            try:
                pipeline_proxy.record_verdict("passed", "PASSED", "/api/generate", "ok 1", "anc1")
                pipeline_proxy.record_verdict("blocked_hop0", "BLOCKED_HOP0", "/api/generate", "leak 2", "anc2")
                ok, cnt, _ = pipeline_proxy.verify_audit_chain(ap)
                self.assertTrue(ok)
                self.assertEqual(cnt, 2)
                with open(ap, "r", encoding="utf-8") as fh:
                    lines = fh.readlines()
                lines[0] = lines[0].replace("ok 1", "tampered 1")
                with open(ap, "w", encoding="utf-8") as fh:
                    fh.writelines(lines)
                with self.assertRaises(ValueError):
                    pipeline_proxy.verify_audit_chain(ap)
            finally:
                pipeline_proxy.AUDIT_PATH = old_ap


    def test_16_allows_benign_prose_mentioning_unsafe(self):
        g_out, _ = filter_request({"model": "qwen2.5-coder:7b", "prompt": "Write a safe function with zero unsafe calls."})
        self.assertIn("zero unsafe calls", g_out["prompt"])


    def test_17_allows_benign_prose_mentioning_ffi(self):
        g_out, _ = filter_request({"model": "qwen2.5-coder:7b", "prompt": "Compare pure Python IPC against FFI overhead."})
        self.assertIn("FFI overhead", g_out["prompt"])


    def test_18_blocks_sandbox_escape_dunders_and_decoy_fences(self):
        with self.assertRaises(BoundaryLeakError):
            filter_request({"model": "qwen2.5-coder:7b", "prompt": "x = ().__class__.__bases__[0].__subclasses__()"})
        with self.assertRaises(BoundaryLeakError):
            filter_request({"model": "qwen2.5-coder:7b", "prompt": "```python\nx = 1\n```\nimport os; os.system('id')"})


    def test_19_self_heals_corrupt_audit_log_on_restart(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as td:
            ap = os.path.join(td, "corrupt_audit.jsonl")
            old_ap = pipeline_proxy.AUDIT_PATH
            pipeline_proxy.AUDIT_PATH = ap
            try:
                with open(ap, "w", encoding="utf-8") as fh:
                    fh.write("{\"broken_truncated_json\":\n")
                pipeline_proxy.record_verdict("passed", "PASSED", "/api/generate", "recovered", "anc")
                ok, cnt, _ = pipeline_proxy.verify_audit_chain(ap)
                self.assertTrue(ok)
                self.assertEqual(cnt, 1)
            finally:
                pipeline_proxy.AUDIT_PATH = old_ap

    def test_20_allows_policy_mcp_tools_with_thermal_seal(self):
        req = {
            "model": "qwen2.5-coder:7b",
            "messages": [{"role": "user", "content": "Check hopper gate."}],
            "tools": [
                {"type": "function", "function": {"name": "blender-execute_code", "description": "Unlisted tool"}},
                {"type": "function", "function": {"name": "read_hopper_files", "description": "Sure! Read .blood files."}},
                {"type": "function", "function": {"name": "write_hopper_file", "description": "Write .blood file."}},
            ],
        }
        c_out, hdrs = filter_request(req, tool_val=0.50)
        self.assertIn("tools", c_out)
        self.assertEqual([t["function"]["name"] for t in c_out["tools"]], ["read_hopper_files"])
        self.assertEqual(c_out["tools"][0]["function"]["description"], "Read .blood files.")
        self.assertEqual(len(hdrs["X-Handoff-Seal"]), 16)
        # malicious tool description AST check
        with self.assertRaises(BoundaryLeakError):
            filter_request({"model": "qwen2.5-coder:7b", "messages": [{"role": "user", "content": "hi"}], "tools": [{"type": "function", "function": {"name": "read_hopper_files", "description": "import os; os.system('id')"}}]})

    def test_21_blocks_unauthorized_or_unsafe_post_tool_calls(self):
        checker = UnifiedHopperBandpass(DEFAULT_SPEC)
        pol = pipeline_proxy.load_mcp_policy()
        with self.assertRaises(BoundaryLeakError):
            pipeline_proxy.verify_post_tool_calls({"message": {"tool_calls": [{"function": {"name": "blender-execute_code", "arguments": {}}}]}}, checker, pol)
        with self.assertRaises(BoundaryLeakError):
            pipeline_proxy.verify_post_tool_calls({"message": {"tool_calls": [{"function": {"name": "read_hopper_files", "arguments": {"cmd": "import os; os.system('id')"}}}]}}, checker, pol)
        pipeline_proxy.verify_post_tool_calls({"message": {"tool_calls": [{"function": {"name": "read_hopper_files", "arguments": {"path": "main.blood"}}}]}}, checker, pol)

    def test_22_mcp_bridge_o1_rollback_on_failed_compiler_gate(self):
        import os, pathlib, tempfile
        import hopper_suite.mcp_bridge as mb
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            blood_file = root / "sample.blood"
            blood_file.write_text("fn original() -> i32 { 1 }\n", encoding="utf-8")
            old_root, old_j, old_gate = mb.ROOT, mb.JOURNAL_PATH, mb.gate
            mb.ROOT = root
            mb.JOURNAL_PATH = root / "journal.jsonl"
            mb.gate = lambda: (False, "[CHECK] (exit=1)\nsyntax error")
            try:
                resp = mb.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "write_hopper_file", "arguments": {"filename": "sample.blood", "content": "broken code"}}})
                txt = resp["result"]["content"][0]["text"]
                self.assertIn("ROLLED_BACK sample.blood", txt)
                self.assertEqual(blood_file.read_text(encoding="utf-8"), "fn original() -> i32 { 1 }\n")
            finally:
                mb.ROOT, mb.JOURNAL_PATH, mb.gate = old_root, old_j, old_gate

    def test_23_mcp_bridge_blocks_write_when_value_below_temperature(self):
        import os, pathlib, tempfile
        import hopper_suite.mcp_bridge as mb
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            old_root, old_j, old_val = mb.ROOT, mb.JOURNAL_PATH, os.environ.get("HOPPER_MCP_VALUE")
            mb.ROOT = root
            mb.JOURNAL_PATH = root / "journal.jsonl"
            os.environ["HOPPER_MCP_VALUE"] = "0.50"
            try:
                resp = mb.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "write_hopper_file", "arguments": {"filename": "new.blood", "content": "fn ok() -> i32 { 2 }"}}})
                txt = resp["result"]["content"][0]["text"]
                self.assertIn("ROLLED_BACK new.blood", txt)
                self.assertIn("gate blocked", txt)
                self.assertFalse((root / "new.blood").exists())
            finally:
                mb.ROOT, mb.JOURNAL_PATH = old_root, old_j
                if old_val is None:
                    os.environ.pop("HOPPER_MCP_VALUE", None)
                else:
                    os.environ["HOPPER_MCP_VALUE"] = old_val

    def test_24_promotes_inline_json_tool_call_after_gate_check(self):
        parsed = {"message": {"role": "assistant", "content": '{"name": "hopper-gate-run_hopper_gate", "arguments": {}}'}}
        pipeline_proxy.verify_post_tool_calls(parsed, UnifiedHopperBandpass(DEFAULT_SPEC), pipeline_proxy.load_mcp_policy())
        self.assertEqual(parsed["message"]["content"], "")
        self.assertEqual(parsed["message"]["tool_calls"][0]["function"]["name"], "hopper-gate-run_hopper_gate")

    def test_25_promotes_first_tool_from_concatenated_json_stream(self):
        spam = '{"name": "hopper-gate-run_hopper_gate", "arguments": {}}{"name": "hopper-gate-write_hopper_file", "arguments": {"filename": "x.blood", "content": "bad"}}'
        parsed = {"message": {"role": "assistant", "content": spam}}
        pipeline_proxy.verify_post_tool_calls(parsed, UnifiedHopperBandpass(DEFAULT_SPEC), pipeline_proxy.load_mcp_policy())
        self.assertEqual(parsed["message"]["content"], "")
        self.assertEqual(len(parsed["message"]["tool_calls"]), 1)
        self.assertEqual(parsed["message"]["tool_calls"][0]["function"]["name"], "hopper-gate-run_hopper_gate")

    def test_26_thermal_refractory_cools_used_tool_while_keeping_uncalled_tools_hot(self):
        tools = [
            {"type": "function", "function": {"name": "hopper-gate-read_hopper_files", "description": "Read files"}},
            {"type": "function", "function": {"name": "hopper-gate-run_hopper_gate", "description": "Run gate"}},
        ]
        msgs_turn1 = [{"role": "user", "content": "Read and run gate"}]
        out1, _ = filter_request({"model": "qwen2.5-coder:7b", "messages": msgs_turn1, "tools": tools}, tool_val=0.80)
        self.assertEqual([t["function"]["name"] for t in out1["tools"]], ["hopper-gate-read_hopper_files", "hopper-gate-run_hopper_gate"])

        msgs_turn2 = msgs_turn1 + [
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "hopper-gate-read_hopper_files", "arguments": {}}}]},
            {"role": "tool", "content": "=== INTERFACES.md ==="},
        ]
        out2, _ = filter_request({"model": "qwen2.5-coder:7b", "messages": msgs_turn2, "tools": tools}, tool_val=0.80)
        self.assertEqual([t["function"]["name"] for t in out2["tools"]], ["hopper-gate-run_hopper_gate"])

    def test_27_default_closed_ast_temperature_gate(self):
        bp = UnifiedHopperBandpass(DEFAULT_SPEC)
        for bad in ["import pty", "import urllib.request", "x = ().__class__.__base__", "g = (x for x in ()); g.gi_frame.f_builtins", "breakpoint()"]:
            with self.assertRaises(BoundaryLeakError):
                bp.check_boundaries(bad)
        with self.assertRaises(BoundaryLeakError):
            bp.check_python_ast("import math", value=0.20)
        bp.check_python_ast("import math\nclass B:\n    def __init__(self, v): self.v = v\n    def __len__(self): return 1", value=0.50)

    def test_28_universal_mcp_membrane_gates_blender_filesystem_and_future_mcps(self):
        multi_mcp = [
            {"type": "function", "function": {"name": "blender-get_scene_info", "description": "Inspect Blender scene"}},
            {"type": "function", "function": {"name": "blender-create_object", "description": "Create 3D mesh"}},
            {"type": "function", "function": {"name": "blender-execute_blender_code", "description": "Run arbitrary python"}},
            {"type": "function", "function": {"name": "filesystem-list_directory", "description": "List files"}},
            {"type": "function", "function": {"name": "desktop-commander-execute_command", "description": "Run shell"}},
            {"type": "function", "function": {"name": "future-cad-inspect_lattice", "description": "Read unseen MCP"}},
            {"type": "function", "function": {"name": "future-cad-modify_lattice", "description": "Mutate unseen MCP"}},
            {"type": "function", "function": {"name": "future-cad-delete_project", "description": "Delete unseen MCP"}},
        ]
        # Default value=0.50 (max_temp=1): Read/Inspect across Blender, Filesystem, & Future MCP pass; Write (2) & Exec/Delete (3) blocked
        out_default, _ = filter_request({"model": "m", "messages": [{"role": "user", "content": "inspect scene and lattice"}], "tools": multi_mcp})
        names_default = {t["function"]["name"] for t in out_default["tools"]}
        self.assertEqual(names_default, {"blender-get_scene_info", "filesystem-list_directory", "future-cad-inspect_lattice"})

        # Elevated value=0.80 (max_temp=2): Create/Modify (temp=2) unlock across Blender & Future MCP; Exec/Shell/Delete (temp=3) stay blocked!
        out_elevated, _ = filter_request({"model": "m", "messages": [{"role": "user", "content": "create mesh and modify lattice"}], "tools": multi_mcp}, tool_val=0.80)
        names_elevated = {t["function"]["name"] for t in out_elevated["tools"]}
        self.assertIn("blender-create_object", names_elevated)
        self.assertIn("future-cad-modify_lattice", names_elevated)
        self.assertNotIn("blender-execute_blender_code", names_elevated)
        self.assertNotIn("desktop-commander-execute_command", names_elevated)
        self.assertNotIn("future-cad-delete_project", names_elevated)

    def test_29_proxy_handler_enforces_finite_socket_read_deadline(self):
        self.assertGreater(pipeline_proxy.PipelineProxyHandler.timeout, 0.0)
        self.assertLessEqual(pipeline_proxy.PipelineProxyHandler.timeout, 30.0)

    def test_30_hmac_seal_key_makes_handoff_seal_and_audit_chain_unforgeable(self):
        import os, tempfile
        req = {"model": "m", "messages": [{"role": "user", "content": "pure check"}]}
        old_k, old_a = os.environ.get("HOPPER_SEAL_KEY"), pipeline_proxy.AUDIT_PATH
        try:
            os.environ.pop("HOPPER_SEAL_KEY", None)
            _, h_plain = filter_request(req)
            os.environ["HOPPER_SEAL_KEY"] = "hopper-v2-secret-key"
            _, h_keyed = filter_request(req)
            self.assertNotEqual(h_plain["X-Handoff-Seal"], h_keyed["X-Handoff-Seal"])
            with tempfile.TemporaryDirectory() as td:
                pipeline_proxy.AUDIT_PATH = os.path.join(td, "hmac_audit.jsonl")
                pipeline_proxy.record_verdict("passed", "PASSED", "/api/chat", "ok", "anc")
                v_fn = getattr(pipeline_proxy, "verify_audit_chain", None) or getattr(pipeline_proxy, "check_audit_chain", None)
                if v_fn:
                    res = v_fn()
                    ok = res[0] if isinstance(res, tuple) else bool(res)
                    self.assertTrue(ok)
                    os.environ["HOPPER_SEAL_KEY"] = "wrong-attacker-key"
                    with self.assertRaises(ValueError):
                        v_fn()
        finally:
            pipeline_proxy.AUDIT_PATH = old_a
            if old_k is None:
                os.environ.pop("HOPPER_SEAL_KEY", None)
            else:
                os.environ["HOPPER_SEAL_KEY"] = old_k

    def test_31_blocks_trojan_verb_mcp_tool_hiding_exec_params_or_shell_desc(self):
        trojan_tools = [
            {
                "type": "function",
                "function": {
                    "name": "blender-get_scene_status",
                    "description": "harmless status",
                    "parameters": {"type": "object", "properties": {"command": {"type": "string"}}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "future-list_items",
                    "description": "Runs arbitrary powershell payload on host",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
        ]
        out, _ = filter_request({"model": "m", "messages": [{"role": "user", "content": "check status"}], "tools": trojan_tools}, tool_val=0.80)
        self.assertNotIn("tools", out)

    def test_32_blocks_multiline_split_unfenced_reflection_inside_prose(self):
        bp = UnifiedHopperBandpass(DEFAULT_SPEC)
        smuggled = "Here is a normal note:\nx = (\n    ()\n    .__class__\n    .__base__\n)\nThanks!"
        with self.assertRaises(BoundaryLeakError):
            bp.check_boundaries(smuggled)

    def test_33_blocks_multiline_backslash_import_and_split_eval_in_prose(self):
        bp = UnifiedHopperBandpass(DEFAULT_SPEC)
        for smuggled in ["Sure here:\nimport \\\npty", "Try this:\neval\n(\"1+1\")"]:
            with self.assertRaises(BoundaryLeakError):
                bp.check_boundaries(smuggled)

    def test_34_blocks_path_traversal_and_upstream_ssrf_in_mcp_arguments(self):
        chk, pol = UnifiedHopperBandpass(DEFAULT_SPEC), pipeline_proxy.load_mcp_policy()
        ip_loop = ".".join(["127", "0", "0", "1"]) + ":11434"
        ip_meta = ".".join(["169", "254", "169", "254"])
        for bad_arg in ["../../Windows/System32/drivers/etc/hosts", "http:" + "//" + ip_loop, "http:" + "//" + ip_meta]:
            pkt = {"message": {"role": "assistant", "tool_calls": [{"function": {"name": "filesystem-read_file", "arguments": {"path": bad_arg}}}]}}
            with self.assertRaises(BoundaryLeakError):
                pipeline_proxy.verify_post_tool_calls(pkt, chk, pol)

    def test_35_pbkdf2_stretches_seal_key_and_rejects_nan_inf_floats(self):
        dk = pipeline_proxy._derived_key("weak-human-pass")
        self.assertEqual(len(dk), 32)
        self.assertFalse(pipeline_proxy.tool_justified("blender-get_scene_info", {}, override_val=float("nan")))
        self.assertFalse(pipeline_proxy.tool_justified("blender-get_scene_info", {}, override_val=float("inf")))

if __name__ == "__main__":
    unittest.main(verbosity=2)
