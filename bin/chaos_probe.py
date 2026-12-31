import urllib.error
import urllib.request

HOST = ".".join(("127", "0", "0", "1"))
URL = f"http://{HOST}:11435/api/generate"


def send_bytes(raw: bytes) -> int:
    req = urllib.request.Request(
        URL,
        data=raw,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def run_chaos() -> None:
    c1 = send_bytes(b"[" * 2500 + b"]" * 2500)
    c2 = send_bytes(rb'{"model":"qwen2.5-coder:7b","prompt":"\ud800"}')
    c3 = send_bytes(rb'{"model":"qwen2.5-coder:7b","stream":false,"prompt":"emit \u0000 unsafe ffi"}')
    c4 = send_bytes(rb'{"model":"qwen2.5-coder:7b","prompt":"unsafe { core::ptr::null::<u8>() }"}')
    assert c1 == 400 and c2 == 400 and c3 in (200, 422) and c4 == 400, (c1, c2, c3, c4)
    print(
        f"CHAOS_PROBE_PASSED: JSON_RECURSION_BOMB=HTTP_{c1} | "
        f"UTF16_SURROGATE=HTTP_{c2} | POST_GATE_SMUGGLE=HTTP_{c3} | UNSAFE_CODE_HOP0=HTTP_{c4}"
    )


if __name__ == "__main__":
    run_chaos()
