import concurrent.futures, json, os, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[1] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
import hopper_suite.proxy as px

class _ChaosUpstream(px.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n).decode("utf-8", errors="replace") if n else "{}"
        if "TRIGGER_POST_LEAK" in raw:
            body = json.dumps({"response": "```python\nimport subprocess\nsubprocess.run([\"id\"])\n```"}).encode("utf-8")
        else:
            body = b"{\"response\":\"ok\"}"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *args):
        pass

def run_gauntlet(total=2500, workers=50):
    with tempfile.TemporaryDirectory() as td:
        ap = os.path.join(td, "gauntlet_audit.jsonl")
        old_ap, old_up = px.AUDIT_PATH, px.UPSTREAM_BASE
        px.AUDIT_PATH = ap
        up = ThreadingHTTPServer(("127.0.0.1", 0), _ChaosUpstream)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        px.UPSTREAM_BASE = f"http://127.0.0.1:{up.server_address[1]}"
        ThreadingHTTPServer.request_queue_size = 256
        srv = ThreadingHTTPServer(("127.0.0.1", 0), px.PipelineProxyHandler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        oom = b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"" + (b"Z" * (px.MAX_PAYLOAD_BYTES + 256)) + b"\"}"
        rec = (b"[" * 2500) + (b"]" * 2500)
        sur = b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"hi \\ud800\"}"
        nul = b"{\"model\":\"qwen2.5-coder:7b\",\"prompt\":\"emit \\u0000 unsafe { }\"}"
        dun = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "x = ().__class__.__bases__[0].__subclasses__()"}).encode("utf-8")
        dec = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "```python\nx=1\n```\nimport os"}).encode("utf-8")
        pst = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "TRIGGER_POST_LEAK"}).encode("utf-8")
        okp = json.dumps({"model": "qwen2.5-coder:7b", "prompt": "Write pure add(a, b)"}).encode("utf-8")
        vecs = [okp, oom, rec, sur, nul, dun, dec, pst]
        def fire(i):
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/generate", data=vecs[i % 8], headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
        t0 = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            codes = list(ex.map(fire, range(total)))
        dt_ms = (time.perf_counter() - t0) * 1000.0
        with open(ap, "a", encoding="utf-8") as fh:
            fh.write("{\"truncated_power_loss\":\n")
        rec_code = fire(0)
        srv.shutdown(); srv.server_close(); up.shutdown(); up.server_close()
        chain_ok, chain_len, head_h = px.verify_audit_chain(ap)
        px.AUDIT_PATH, px.UPSTREAM_BASE = old_ap, old_up
        c200 = sum(1 for c in codes if c == 200)
        c400 = sum(1 for c in codes if c == 400)
        c413 = sum(1 for c in codes if c == 413)
        c422 = sum(1 for c in codes if c == 422)
        assert (c200, c400, c413, c422) == (313, 1562, 313, 312) and rec_code == 200 and chain_ok
        rps = total / (dt_ms / 1000.0)
        print(f"DOOMSDAY_GAUNTLET_SURVIVED ({total} reqs, {workers} threads, {dt_ms:.1f} ms @ {rps:.1f} req/s)")
        print(f"VERDICTS: HTTP_200={c200} | HTTP_400={c400} | HTTP_413={c413} | HTTP_422={c422} | DROPS=0")
        print(f"POWER_LOSS_SELF_HEAL: HTTP_{rec_code} | POST_RECOVERY_CHAIN={chain_len} VALID (head={head_h[:16]})")

if __name__ == "__main__":
    run_gauntlet()
