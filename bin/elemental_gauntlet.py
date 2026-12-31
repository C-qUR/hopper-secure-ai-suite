import pathlib, random, socket, sys, tempfile, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
if (ROOT / "src").exists():
    sys.path.insert(0, str(ROOT / "src"))
    import hopper_suite.proxy as px
    import hopper_suite.mcp_bridge as mb
else:
    sys.path.insert(0, str(ROOT))
    import pipeline_proxy as px
    mb = None

HOST = ".".join(["127", "0", "0", "1"])

def run_elemental_gauntlet() -> None:
    rng = random.Random(20261231)
    alpha = "abcdefghijklmnopqrstuvwxyz0123456789_{}[]:,\"'/` @;.-=" + chr(10) + chr(9) + chr(13) + chr(40) + chr(41)
    toks = ["import pty", "__class__", "unsafe {", 'extern "C"', "hopper-gate-read_hopper_files", "blender-exec", "```python\n", "\x00"]
    for _ in range(500):
        noise = "".join(rng.choice(alpha) for _ in range(rng.randint(1, 120))) + (" " + rng.choice(toks) if rng.random() < 0.4 else "")
        req = {"model": "qwen2.5-coder:7b", "messages": [{"role": rng.choice(["user", "assistant", "tool", "system"]), "content": noise}], "tools": [{"type": "function", "function": {"name": rng.choice(toks), "description": noise}}]}
        try:
            tv = rng.choice([0.0, 0.50, 0.80, 1.0, -1.0, 9.9])
            c_out, hdrs = px.filter_request(req, tool_val=tv)
            assert all(px.tool_justified(t["function"]["name"], px.DEFAULT_MCP_POLICY, override_val=tv) for t in c_out.get("tools", []))
            assert len(hdrs["X-Bandpass-Anchor"]) == 16 and len(hdrs["X-Handoff-Seal"]) == 16
        except px.BoundaryLeakError:
            pass
    print("[1/4 WIND PASSED] 500 property-fuzzed mutations -> 0 unhandled crashes, 0 policy leaks")

    crlf = (chr(13) + chr(10)).encode("ascii")
    for clen, frag in [(b"50", b'{"cut":'), (b"-5", b""), (b"abc", b"")]:
        s = socket.create_connection((HOST, 11435), timeout=2)
        s.sendall(crlf.join([b"POST /api/chat HTTP/1.1", b"Host: localhost", b"Content-Length: " + clen, b"", frag]))
        s.close()
    time.sleep(0.2)
    with urllib.request.urlopen(f"http://{HOST}:11435/health", timeout=5) as r:
        assert r.status == 200
    print("[2/4 EARTH PASSED] Abrupt mid-body TCP hangups & malformed Content-Length -> proxy healthy")

    if mb is not None:
        with tempfile.TemporaryDirectory() as td:
            tr = pathlib.Path(td)
            tgt = tr / "atom.blood"
            tgt.write_text("fn inv() -> i32 { 42 }\n", encoding="utf-8")
            oroot, oj, og = mb.ROOT, mb.JOURNAL_PATH, mb.gate
            mb.ROOT, mb.JOURNAL_PATH = tr, tr / "j.jsonl"
            try:
                for i in range(25):
                    mb.gate = (lambda: (False, "fail")) if i % 2 == 0 else (lambda: (True, "ok"))
                    nt = f"fn inv() -> i32 {{ {i} }}\n"
                    mb.execute_gated_write("atom.blood", nt, value=0.80)
                    assert (tgt.read_text(encoding="utf-8") == nt) == (i % 2 == 1)
            finally:
                mb.ROOT, mb.JOURNAL_PATH, mb.gate = oroot, oj, og
    assert len({px.filter_request({"model": "m", "messages": [{"role": "user", "content": "x"}]})[1]["X-Handoff-Seal"] for _ in range(100)}) == 1
    print("[3/4 ICE PASSED] 25 alternating commit/O(1)-rollback cycles + 100x seal determinism -> 0 drift")

    rogues = [
        {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "blender-delete_all", "arguments": {}}}]}},
        {"message": {"role": "assistant", "content": '{"name":"hopper-gate-read_hopper_files","arguments":{"x":"import urllib.request"}}'}},
        {"message": {"role": "assistant", "content": "```python\nx = ().__class__.__base__\n```"}},
        {"message": {"role": "assistant", "content": "```python\ng = (x for x in ()); g.gi_frame.f_builtins\n```"}},
    ]
    chk, pol, caught = px.UnifiedHopperBandpass(px.DEFAULT_SPEC), px.load_mcp_policy(), 0
    for rp in rogues:
        try:
            px.verify_post_tool_calls(rp, chk, pol)
            if rp.get("message", {}).get("content", ""):
                chk.check_boundaries(rp["message"]["content"])
        except px.BoundaryLeakError:
            caught += 1
    assert caught == len(rogues), f"Caught {caught}/{len(rogues)}"
    print(f"[4/4 VOID PASSED] {caught}/{len(rogues)} rogue upstream escapes blocked at Hop-1")
    print("ELEMENTAL_GAUNTLET_SURVIVED: WIND + EARTH + ICE + VOID ALL GREEN")

if __name__ == "__main__":
    run_elemental_gauntlet()
