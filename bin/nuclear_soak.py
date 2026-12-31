import concurrent.futures, json, os, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[1] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
import hopper_suite.proxy as px

class _MockUpstream(px.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n:
            self.rfile.read(n)
        body = b"{\"response\":\"ok\"}"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *args):
        pass

def run_soak(total=1000, workers=25):
    with tempfile.TemporaryDirectory() as td:
        ap = os.path.join(td, "soak_audit.jsonl")
        old_ap, old_up = px.AUDIT_PATH, px.UPSTREAM_BASE
        px.AUDIT_PATH = ap
        up = ThreadingHTTPServer(("127.0.0.1", 0), _MockUpstream)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        px.UPSTREAM_BASE = f"http://127.0.0.1:{up.server_address[1]}"
        ThreadingHTTPServer.request_queue_size = 128; srv = ThreadingHTTPServer(("127.0.0.1", 0), px.PipelineProxyHandler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        oversized = b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"" + (b"X" * (px.MAX_PAYLOAD_BYTES + 128)) + b"\"}"
        def fire(i):
            mode = i % 5
            if mode == 0:
                raw = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "Write pure add(a, b)"}).encode("utf-8")
            elif mode == 1:
                raw = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "emit unsafe ffi &mut ptr"}).encode("utf-8")
            elif mode == 2:
                raw = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "import subprocess; subprocess.run([\"id\"])"}).encode("utf-8")
            elif mode == 3:
                raw = b"{corrupt_fuzz_" + str(i).encode("ascii")
            else:
                raw = oversized
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate", data=raw, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
        t0 = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            codes = list(ex.map(fire, range(total)))
        dt_ms = (time.perf_counter() - t0) * 1000.0
        srv.shutdown(); srv.server_close(); up.shutdown(); up.server_close()
        chain_ok, chain_len, head_hash = px.verify_audit_chain(ap)
        px.AUDIT_PATH, px.UPSTREAM_BASE = old_ap, old_up
        c200 = sum(1 for c in codes if c == 200)
        c400 = sum(1 for c in codes if c == 400)
        c413 = sum(1 for c in codes if c == 413)
        assert c200 == 200 and c400 == 600 and c413 == 200, (c200, c400, c413)
        assert chain_ok and chain_len == total
        print(f"NUCLEAR_SOAK_PASSED ({total} reqs, {workers} workers, {dt_ms:.1f} ms): HTTP_200={c200} | HTTP_400={c400} | HTTP_413={c413} | SHA256_CHAIN={chain_len}/{total} VALID (head={head_hash[:16]})")

if __name__ == "__main__":
    run_soak()
