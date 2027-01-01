import json, os, shutil, subprocess, sys
from pathlib import Path
from typing import Any, Dict, Tuple

try:
    from hopper_suite.gate import Cell, Journal, Phase
except ImportError:
    from gate import Cell, Journal, Phase

ROOT = Path(os.environ.get("HOPPER_GATE_ROOT", str(Path(__file__).resolve().parents[2]))).resolve()
BLOOD = os.environ.get("BLOOD_BIN") or shutil.which("blood") or "blood"
JOURNAL_PATH = Path(os.environ.get("HOPPER_MCP_JOURNAL", str(ROOT / ".hopper_mcp_journal.jsonl")))

TOOLS = [
    {"name": "run_hopper_gate", "description": "Run blood check, blood test, and blood lint in hopper_gate.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "read_hopper_files", "description": "Read a specific .blood/.md/.cff file in hopper_gate or all .blood and INTERFACES.md files when omitted.", "inputSchema": {"type": "object", "properties": {"filename": {"type": "string"}}}},
    {"name": "write_hopper_file", "description": "Write a .blood or INTERFACES.md file inside hopper_gate and run compiler gates.", "inputSchema": {"type": "object", "properties": {"filename": {"type": "string"}, "content": {"type": "string"}}, "required": ["filename", "content"]}},
]

def gate() -> Tuple[bool, str]:
    out = []
    all_ok = True
    for label, cmd in [("CHECK", [BLOOD, "check"]), ("TEST", [BLOOD, "test", "--show-output"]), ("LINT", [BLOOD, "lint"])]:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        if p.returncode != 0:
            all_ok = False
        out.append(f"[{label}] (exit={p.returncode})\n" + (p.stdout + p.stderr).strip())
    return all_ok, "\n".join(out)

def _restore_file_state(target: Path, prior_text: Any) -> None:
    if prior_text is None:
        if target.exists():
            target.unlink()
    else:
        target.write_text(prior_text, encoding="utf-8", newline="\n")

def execute_gated_write(fn: str, content: str, value: float = 0.80) -> str:
    target = (ROOT / fn).resolve()
    if target.parent != ROOT or not (fn.endswith(".blood") or fn == "INTERFACES.md"):
        return "DENIED: Only .blood files or INTERFACES.md inside ROOT allowed."
    prior_text = target.read_text(encoding="utf-8") if target.exists() else None
    state: Dict[str, Any] = {"filename": fn, "content": prior_text}
    journal = Journal(path=JOURNAL_PATH)
    gate_report = ""

    def _write_and_verify() -> str:
        nonlocal gate_report
        state["content"] = content
        target.write_text(content, encoding="utf-8", newline="\n")
        ok, gate_report = gate()
        if not ok:
            raise RuntimeError("Compiler gate failed")
        return gate_report

    cell = Cell(journal=journal, state=state)
    res = cell.run([Phase(name=f"write:{fn}", value=value, temperature=2, run=_write_and_verify)])
    if not res.ok:
        _restore_file_state(target, cell.state.get("content"))
        return f"ROLLED_BACK {fn}: {res.error}\n{gate_report}".strip()
    return f"SAVED {fn}\n{gate_report}".strip()

def handle(msg: Dict[str, Any]) -> Any:
    m = msg.get("method", "")
    i = msg.get("id")
    val = float(os.environ.get("HOPPER_MCP_VALUE", "0.80"))
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "hopper-gate", "version": "1.1.0"}}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": TOOLS}}
    if m == "tools/call":
        p = msg.get("params", {})
        n, a = p.get("name"), p.get("arguments", {}) or {}
        if n == "run_hopper_gate":
            _, txt = gate()
        elif n == "read_hopper_files":
            raw_fn = str(a.get("filename") or "").strip()
            if raw_fn:
                target = (ROOT / raw_fn).resolve()
                if target.parent != ROOT or target.suffix not in {".blood", ".md", ".cff"}:
                    txt = "DENIED: Only .blood, .md, or .cff files directly inside ROOT allowed."
                elif not target.is_file():
                    txt = f"NOT_FOUND: {target.name} does not exist in ROOT."
                else:
                    txt = f"=== {target.name} ===\n" + target.read_text(encoding="utf-8")
            else:
                parts = [f"=== {f.name} ===\n" + f.read_text(encoding="utf-8") for f in sorted(ROOT.iterdir()) if f.is_file() and (f.suffix == ".blood" or f.name == "INTERFACES.md")]
                txt = "\n\n".join(parts) if parts else "NO_FILES: No .blood or INTERFACES.md files in ROOT."
        elif n == "write_hopper_file":
            fn = Path(a.get("filename", "")).name
            txt = execute_gated_write(fn, str(a.get("content", "")), value=val)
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