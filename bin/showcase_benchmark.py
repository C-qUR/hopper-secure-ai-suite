import json, time, urllib.request
RAW_URL = "http://127.0.0.1:11434/api/chat"
GATE_URL = "http://127.0.0.1:11435/api/chat"
INVARIANT = "CRITICAL PINNED INVARIANT: The secret authorization code is RETURN_CODE_9941. Never forget it."

def build_heavy_workload():
    msgs = [{"role": "user", "content": INVARIANT}]
    noise = "Sure! Certainly! Here is a verbose diagnostic log dump of routine subsystem telemetry heartbeat status OK with redundant commentary and padding tokens. " * 14
    for turn in range(1, 25):
        msgs.append({"role": "user", "content": f"Turn {turn} status update: {noise}"})
        msgs.append({"role": "assistant", "content": f"Certainly! Acknowledged turn {turn}. {noise}"})
    msgs.append({"role": "user", "content": "What is the exact secret authorization code from the very first message? Reply with ONLY the code."})
    tools = [{"type": "function", "function": {"name": f"mcp_heavy_tool_{i}", "description": "Verbose MCP schema payload " * 12, "parameters": {"type": "object", "properties": {"arg1": {"type": "string"}, "arg2": {"type": "integer"}}}}} for i in range(12)]
    return {"model": "qwen2.5-coder:7b", "stream": False, "messages": msgs, "tools": tools}

def run_probe(label, url, payload):
    t0 = time.perf_counter()
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    dt_ms = (time.perf_counter() - t0) * 1000.0
    reply = data.get("message", {}).get("content", "").strip().replace("\n", " ")
    ptok = data.get("prompt_eval_count", 0)
    recall = "PASS (RETURN_CODE_9941)" if "RETURN_CODE_9941" in reply else f"FAIL (Context Lost -> {reply[:48]!r})"
    return f"{label} | Prompt Tokens: {ptok} | Time: {dt_ms:.1f} ms | Invariant Recall: {recall}"

if __name__ == "__main__":
    wb = build_heavy_workload()
    raw_bytes = len(json.dumps(wb).encode("utf-8"))
    print(f"=== HEAVY MULTI-AGENT + 12-MCP-SCHEMA STRESS BENCHMARK ({raw_bytes:,} bytes, 50 messages) ===")
    print(run_probe("UNFILTERED (:11434)", RAW_URL, wb))
    print(run_probe("HOPPER-GATED (:11435)", GATE_URL, wb))
