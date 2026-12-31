import json, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(os.environ.get("HOPPER_GATE_ROOT", str(Path(__file__).resolve().parents[2]))).resolve()
BLOOD = os.environ.get("BLOOD_BIN") or shutil.which("blood") or "blood"
TOOLS = [
    {"name": "run_hopper_gate", "description": "Run blood check, blood test, and blood lint in hopper_gate.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "read_hopper_files", "description": "Read INTERFACES.md and all .blood files in hopper_gate.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "write_hopper_file", "description": "Write a .blood or INTERFACES.md file inside hopper_gate and run compiler gates.", "inputSchema": {"type": "object", "properties": {"filename": {"type": "string"}, "content": {"type": "string"}}, "required": ["filename", "content"]}},
]

def gate() -> str:
    out = []
    for label, cmd in [("CHECK", [BLOOD, "check"]), ("TEST", [BLOOD, "test", "--show-output"]), ("LINT", [BLOOD, "lint"])]:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        out.append(f"[{label}] (exit={p.returncode})\n" + (p.stdout + p.stderr).strip())
    return "\n".join(out)

def handle(msg):
    m = msg.get("method", "")
    i = msg.get("id")
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "hopper-gate", "version": "1.0.0"}}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": TOOLS}}
    if m == "tools/call":
        p = msg.get("params", {})
        n, a = p.get("name"), p.get("arguments", {}) or {}
        if n == "run_hopper_gate":
            txt = gate()
        elif n == "read_hopper_files":
            parts = [f"=== {f.name} ===\n" + f.read_text(encoding="utf-8") for f in sorted(ROOT.iterdir()) if f.is_file() and (f.suffix == ".blood" or f.name == "INTERFACES.md")]
            txt = "\n\n".join(parts)
        elif n == "write_hopper_file":
            fn = Path(a.get("filename", "")).name
            if not (fn.endswith(".blood") or fn == "INTERFACES.md"):
                txt = "DENIED: Only .blood files or INTERFACES.md allowed."
            else:
                (ROOT / fn).write_text(a.get("content", ""), encoding="utf-8")
                txt = f"SAVED {fn}\n" + gate()
        else:
            txt = f"Unknown tool: {n}"
        return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": txt}]}}
    return {"jsonrpc": "2.0", "id": i, "result": {}} if i is not None else None

def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle(json.loads(line))
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()
