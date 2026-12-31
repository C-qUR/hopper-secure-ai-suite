import os, sys, tempfile, threading, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[1] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
import hopper_suite.proxy as px

def run_chaos():
    with tempfile.TemporaryDirectory() as td:
        ap = os.path.join(td, "chaos.jsonl")
        old_ap = px.AUDIT_PATH
        px.AUDIT_PATH = ap
        srv = ThreadingHTTPServer(("127.0.0.1", 0), px.PipelineProxyHandler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        def send_bytes(raw):
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate", data=raw, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
        c1 = send_bytes((b"[" * 2500) + (b"]" * 2500))
        c2 = send_bytes(b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"hi \\ud800 there\"}")
        c3 = send_bytes(b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"emit \\u0000 unsafe ffi\"}")
        srv.shutdown(); srv.server_close(); px.AUDIT_PATH = old_ap
        assert (c1, c2, c3) == (400, 400, 400), (c1, c2, c3)
        print(f"CHAOS_PROBE_PASSED: JSON_RECURSION_BOMB=HTTP_{c1} | UTF16_SURROGATE=HTTP_{c2} | NULL_BYTE_SMUGGLE=HTTP_{c3}")

if __name__ == "__main__":
    run_chaos()
