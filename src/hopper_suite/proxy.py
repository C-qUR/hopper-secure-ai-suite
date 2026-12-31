import ast, hashlib, hmac, json, os, re, threading, time, urllib.error, urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Any, Tuple

UPSTREAM_BASE = os.environ.get("OLLAMA_UPSTREAM", "http://127.0.0.1:11434")
DEFAULT_SPEC = os.environ.get("BANDPASS_ROOT_SPEC", "INVARIANT: pure_safe=true; boundary_leak=forbidden; deterministic=1")
STATS = {"passed": 0, "blocked_hop0": 0, "blocked_post": 0, "upstream_502": 0}
STATS_LOCK = threading.Lock()
AUDIT_PATH = os.environ.get("HOPPER_AUDIT_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit.jsonl"))

_KDF_CACHE: Dict[str, bytes] = {}

def _derived_key(raw_key: str) -> bytes:
    if raw_key not in _KDF_CACHE:
        _KDF_CACHE[raw_key] = hashlib.pbkdf2_hmac("sha256", raw_key.encode("utf-8"), b"hopper-v2-blood-membrane", 200_000)
    return _KDF_CACHE[raw_key]

def _digest_obj(data: bytes):
    rk = os.environ.get("HOPPER_SEAL_KEY", "")
    return hmac.new(_derived_key(rk), data, hashlib.sha256) if rk else hashlib.sha256(data)

def _digest_hex(data: bytes) -> str:
    return _digest_obj(data).hexdigest()

class AnchorDriftError(Exception):
    pass

class BoundaryLeakError(Exception):
    pass

@dataclass
class SignalSlot:
    slot_id: str
    content: str
    heat: int
    settled: bool = False

class UnifiedHopperBandpass:
    UNSAFE_PATTERNS = (
        r"\bunsafe\s*\{", r"(?:\bstd::ffi\b|\bextern\s+\"C\"|\bcffi\b)", r"&mut\b", r"ctypes\.", r"__import__",
        r"__(?:class|base|bases|subclasses|mro|globals|builtins|code|closure|kwdefaults)__",
        r"\b(?:gi_frame|gi_code|cr_frame|cr_code|ag_frame|f_builtins|f_globals|f_locals|f_back)\b",
    )

    def __init__(self, root_spec: str = DEFAULT_SPEC, cooling_rate: int = 10):
        self.root_spec = root_spec
        self.root_hash = hashlib.sha256(root_spec.encode("utf-8")).hexdigest()
        self.cooling_rate = cooling_rate
        self.slots: Dict[str, SignalSlot] = {}

    def verify_anchor(self, spec: str) -> None:
        digest = hashlib.sha256(spec.encode("utf-8")).hexdigest()
        if digest != self.root_hash:
            raise AnchorDriftError("Root specification anchor mismatch")

    PURE_MODULES = frozenset({
        "abc", "collections", "copy", "dataclasses", "datetime", "decimal",
        "enum", "fractions", "functools", "hashlib", "heapq", "hmac",
        "itertools", "json", "math", "numbers", "operator", "re",
        "statistics", "string", "time", "typing", "uuid",
    })
    PURE_DUNDERS = frozenset({
        "__init__", "__new__", "__repr__", "__str__", "__bytes__", "__format__",
        "__len__", "__iter__", "__next__", "__getitem__", "__setitem__", "__contains__",
        "__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__", "__hash__", "__bool__",
        "__add__", "__sub__", "__mul__", "__truediv__", "__floordiv__", "__mod__", "__pow__",
        "__call__", "__enter__", "__exit__", "__post_init__", "__name__", "__doc__",
    })
    REFLECTION_CALLS = frozenset({
        "eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr",
        "open", "globals", "locals", "vars", "breakpoint", "input", "memoryview",
    })
    FRAME_PREFIXES = ("gi_", "cr_", "ag_")
    FRAME_EXACT = frozenset({"f_back", "f_globals", "f_locals", "f_builtins", "f_code", "f_lasti", "f_lineno", "f_trace"})

    @classmethod
    def ast_node_temperature(cls, node: ast.AST) -> Tuple[int, str]:
        if isinstance(node, ast.Import):
            for a in node.names:
                m = a.name.split(".")[0]
                if m not in cls.PURE_MODULES:
                    return 4, f"unlisted module: {m}"
            return 1, "pure_import"
        if isinstance(node, ast.ImportFrom):
            m = (node.module or "").split(".")[0]
            if not m or m not in cls.PURE_MODULES:
                return 4, f"unlisted import-from: {m or '.'}"
            return 1, "pure_import_from"
        if isinstance(node, ast.Attribute):
            attr = node.attr
            if attr in cls.FRAME_EXACT or attr.startswith(cls.FRAME_PREFIXES):
                return 4, f"frame attribute: {attr}"
            if attr.startswith("__") and attr.endswith("__") and attr not in cls.PURE_DUNDERS:
                return 4, f"unlisted dunder: {attr}"
            return 0, "pure_attr"
        if isinstance(node, ast.Call):
            fn = node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else None)
            if fn in cls.REFLECTION_CALLS:
                return 4, f"reflection/io call: {fn}"
        return 0, "pure"

    def check_python_ast(self, text: str, value: float = 0.50) -> None:
        if value != value or value in (float("inf"), float("-inf")):
            raise BoundaryLeakError("Non-finite thermal value rejected")
        max_temp = int(max(0.0, min(1.0, value)) * MAX_TOOL_TEMPERATURE)
        joined = re.sub(r"\\\r?\n", " ", text)
        for m in re.finditer(r"\b(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", joined):
            mod = m.group(1)
            if mod not in self.PURE_MODULES and 4 > max_temp:
                if re.search(r"(?:^|\n)\s*(?:import|from)\b", joined[max(0, m.start() - 12):m.end()]):
                    raise BoundaryLeakError(f"AST gate blocked multiline import: {mod}")
        for m in re.finditer(r"\b(" + "|".join(sorted(self.REFLECTION_CALLS)) + r")\s*\(", joined):
            raise BoundaryLeakError(f"AST gate blocked reflection/io call: {m.group(1)}")
        blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", joined, flags=re.S | re.I)
        outside = re.sub(r"```.*?```", "", joined, flags=re.S)
        candidates = list(blocks) + [outside] + [ln.strip() for ln in outside.splitlines() if ln.strip()]
        for snippet in candidates:
            try:
                tree = ast.parse(snippet)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                temp, reason = self.ast_node_temperature(node)
                if temp > max_temp:
                    raise BoundaryLeakError(f"AST gate blocked (temp={temp}>{max_temp}): {reason}")

    def check_boundaries(self, text: str) -> None:
        for pat in self.UNSAFE_PATTERNS:
            if re.search(pat, text, flags=re.I):
                raise BoundaryLeakError(f"Blocked boundary leak matching pattern: {pat}")
        self.check_python_ast(text)

    def strip_noise(self, text: str) -> str:
        cleaned = re.sub(r"^(?:(?:sure|certainly|here is|as an ai|note that)[:!,.\s-]+)+", "", text.strip(), flags=re.I)
        return re.sub(r"\s+", " ", cleaned).strip()

    def ingest(self, slot_id: str, raw_text: str, heat: int, settled: bool = False) -> None:
        self.check_boundaries(raw_text)
        cleaned = self.strip_noise(raw_text)
        if cleaned:
            self.slots[slot_id] = SignalSlot(slot_id, cleaned, max(0, min(100, heat)), settled)

    def seal_bus(self, spec: str, active_ids: List[str]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        self.verify_anchor(spec)
        active = set(active_ids)
        bus, drop = [], []
        for sid, slot in self.slots.items():
            if sid not in active:
                slot.heat = max(0, slot.heat - self.cooling_rate)
            if slot.heat < 20:
                drop.append(sid)
            elif slot.heat >= 85 or (slot.settled and slot.heat >= 20):
                bus.append({"id": sid, "heat": slot.heat, "payload": slot.content})
        for sid in drop:
            del self.slots[sid]
        canonical = json.dumps({"anchor": self.root_hash[:16], "bus": bus}, sort_keys=True, separators=(",", ":")).encode("utf-8")
        seal_sha = _digest_hex(canonical)
        elapsed_us = round((time.perf_counter() - t0) * 1_000_000.0, 2)
        return {"anchor": self.root_hash[:16], "bus": bus, "seal_sha256": seal_sha, "elapsed_us": elapsed_us, "cooled_dropped": len(drop)}

MAX_TOOL_TEMPERATURE = 3
DEFAULT_MCP_POLICY = {
    "read_hopper_files": {"temp": 0, "value": 0.50},
    "run_hopper_gate": {"temp": 1, "value": 0.50},
    "write_hopper_file": {"temp": 2, "value": 0.50},
}

def load_mcp_policy() -> Dict[str, Dict[str, Any]]:
    raw = os.environ.get("HOPPER_MCP_POLICY", "").strip()
    if not raw:
        return dict(DEFAULT_MCP_POLICY)
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("HOPPER_MCP_POLICY must be a JSON object")
    return parsed

MAX_ACTIVE_TOOLS = 12
BAND0_VERBS = ("read", "get", "list", "search", "inspect", "show", "view", "describe", "status", "info", "ping", "find", "count")
BAND1_VERBS = ("check", "test", "lint", "verify", "validate", "query", "calculate", "render", "capture", "screenshot", "run_hopper_gate")
BAND3_VERBS = ("execute", "exec", "shell", "command", "terminal", "process", "powershell", "bash", "cmd", "delete", "remove", "kill", "drop", "format", "wipe")

EXEC_PARAM_KEYS = frozenset({"command", "cmd", "shell", "script", "code", "powershell", "bash", "exec", "eval", "sql_exec"})

def infer_tool_temperature(name: str, desc: str = "", params: Dict[str, Any] = None) -> int:
    clean = name.lower().replace("-", "_")
    parts = [p for p in clean.split("_") if p]
    tail = "_".join(parts[1:]) if len(parts) > 1 else clean
    tokens = set(parts)
    desc_tokens = set(re.findall(r"[a-z0-9_]+", (desc or "").lower()))
    props = (params or {}).get("properties", {}) if isinstance(params, dict) else {}
    param_keys = {str(k).lower() for k in props.keys()} if isinstance(props, dict) else set()
    if (
        (tokens & set(BAND3_VERBS))
        or (param_keys & EXEC_PARAM_KEYS)
        or (desc_tokens & {"shell", "powershell", "bash", "subprocess", "arbitrary", "wipe", "destroy"})
        or any(k in clean for k in ("execute_code", "run_command", "delete_", "remove_", "kill_"))
    ):
        return 3
    if (param_keys & {"content", "write", "patch", "overwrite"}) or (desc_tokens & {"overwrite", "mutate", "modify", "delete"}):
        return 2
    if clean.endswith("run_hopper_gate") or any(tail.startswith(v) for v in BAND1_VERBS) or (tokens & set(BAND1_VERBS)):
        return 1
    if any(tail.startswith(v) for v in BAND0_VERBS) or (tokens & set(BAND0_VERBS) and not (tokens & {"write", "create", "update", "set", "edit", "modify", "add", "move"})):
        return 0
    return 2

def _resolve_policy_rule(name: str, policy: Dict[str, Dict[str, Any]], desc: str = "", params: Dict[str, Any] = None) -> Dict[str, Any]:
    if name in policy and isinstance(policy[name], dict):
        return policy[name]
    for prefix in ("hopper-gate-", "hopper_gate_"):
        if name.startswith(prefix):
            base = name[len(prefix):]
            if base in policy and isinstance(policy[base], dict):
                return policy[base]
    t = infer_tool_temperature(name, desc, params=params)
    default_val = 0.50
    return {"temp": t, "value": default_val}

def _turn_tool_counts(messages: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    last_user = -1
    for i, m in enumerate(messages):
        if str(m.get("role", "")) == "user":
            last_user = i
    for m in messages[last_user + 1:]:
        if str(m.get("role", "")) == "assistant" and isinstance(m.get("tool_calls"), list):
            for tc in m["tool_calls"]:
                fn = tc.get("function") if isinstance(tc, dict) and isinstance(tc.get("function"), dict) else (tc if isinstance(tc, dict) else {})
                tname = str(fn.get("name", "")).strip()
                if tname:
                    counts[tname] = counts.get(tname, 0) + 1
    return counts

def tool_justified(name: str, policy: Dict[str, Dict[str, Any]], override_val: float = None, prior_calls: int = 0, desc: str = "", params: Dict[str, Any] = None) -> bool:
    rule = _resolve_policy_rule(name, policy, desc=desc, params=params)
    if not isinstance(rule, dict):
        return False
    temp = int(rule.get("temp", MAX_TOOL_TEMPERATURE))
    base_val = float(rule.get("value", 0.0) if override_val is None else override_val)
    if base_val != base_val or base_val in (float("inf"), float("-inf")):
        return False
    eff_val = base_val / (1.0 + max(0, prior_calls))
    return 0.0 <= eff_val <= 1.0 and 0 <= temp <= int(eff_val * MAX_TOOL_TEMPERATURE)

def _tool_resonance(name: str, desc: str, prompt_words: set) -> Tuple[int, int]:
    hay = set(re.findall(r"[a-z0-9]+", (name + " " + desc).lower()))
    overlap = len(hay & prompt_words)
    return (-overlap, infer_tool_temperature(name, desc))

def condition_mcp_tools(tools: Any, pipe: UnifiedHopperBandpass, policy: Dict[str, Dict[str, Any]], active: List[str], tool_val: float = None, turn_counts: Dict[str, int] = None, prompt_text: str = "") -> List[Dict[str, Any]]:
    if not isinstance(tools, list):
        return []
    counts = turn_counts or {}
    prompt_words = set(re.findall(r"[a-z0-9]+", prompt_text.lower()))
    ranked = sorted(
        [t for t in tools if isinstance(t, dict)],
        key=lambda it: _tool_resonance(
            str((it.get("function") if isinstance(it.get("function"), dict) else it).get("name", "")),
            str((it.get("function") if isinstance(it.get("function"), dict) else it).get("description", "")),
            prompt_words,
        ),
    )
    approved: List[Dict[str, Any]] = []
    for item in ranked:
        if len(approved) >= MAX_ACTIVE_TOOLS:
            break
        fn = item.get("function") if isinstance(item.get("function"), dict) else item
        name = str(fn.get("name", "")).strip()
        prior = counts.get(name, 0)
        raw_desc = str(fn.get("description", ""))
        params = fn.get("parameters") if isinstance(fn.get("parameters"), dict) else {"type": "object", "properties": {}}
        if not name or not tool_justified(name, policy, override_val=tool_val, prior_calls=prior, desc=raw_desc, params=params):
            continue
        pipe.check_boundaries(name)
        pipe.check_boundaries(raw_desc)
        clean_desc = pipe.strip_noise(raw_desc)[:160]
        pipe.check_boundaries(json.dumps(params, sort_keys=True))
        compact_fn = {"name": name, "description": clean_desc, "parameters": params}
        compact_entry = {"type": "function", "function": compact_fn} if "function" in item else compact_fn
        sid = f"tool_{name}"
        slot_heat = max(0, 85 - (prior * 70))
        pipe.ingest(sid, json.dumps(compact_fn, sort_keys=True, separators=(",", ":")), heat=slot_heat, settled=False)
        if slot_heat >= 85:
            active.append(sid)
            approved.append(compact_entry)
    return approved

ARG_TRAVERSAL_RE = re.compile(r"(?:(?:^|[\\/])\.\.(?:[\\/]|\Z)|169\.254\.169\.254|:11434\b|\x00)")

def _check_arg_leaves(val: Any, checker: UnifiedHopperBandpass) -> None:
    if isinstance(val, str):
        if ARG_TRAVERSAL_RE.search(val):
            raise BoundaryLeakError("Blocked path traversal or upstream SSRF in MCP tool argument")
        checker.check_boundaries(val)
        s = val.strip()
        if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
            try:
                _check_arg_leaves(json.loads(s), checker)
            except Exception:
                pass
    elif isinstance(val, dict):
        for k, v in val.items():
            checker.check_boundaries(str(k))
            _check_arg_leaves(v, checker)
    elif isinstance(val, list):
        for item in val:
            _check_arg_leaves(item, checker)

def _promote_inline_tool_json(parsed: Dict[str, Any]) -> bool:
    msg = parsed.get("message")
    if not isinstance(msg, dict) or msg.get("tool_calls"):
        return False
    raw = str(msg.get("content", "")).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json|python)?\s*|\s*```\Z", "", raw, flags=re.S | re.I).strip()
    if not raw.startswith("{"):
        return False
    try:
        obj, _ = json.JSONDecoder().raw_decode(raw)
    except Exception:
        return False
    if isinstance(obj, dict) and isinstance(obj.get("name"), str) and "arguments" in obj:
        args = obj["arguments"] if isinstance(obj["arguments"], dict) else {}
        msg["tool_calls"] = [{"function": {"name": obj["name"], "arguments": args}}]
        msg["content"] = ""
        return True
    return False

def verify_post_tool_calls(parsed: Dict[str, Any], checker: UnifiedHopperBandpass, policy: Dict[str, Dict[str, Any]], tool_val: float = None) -> None:
    _promote_inline_tool_json(parsed)
    msg = parsed.get("message") if isinstance(parsed.get("message"), dict) else {}
    tcalls = msg.get("tool_calls") or parsed.get("tool_calls")
    if not tcalls:
        return
    if not isinstance(tcalls, list):
        raise BoundaryLeakError("Malformed tool_calls structure")
    for tc in tcalls:
        if not isinstance(tc, dict):
            raise BoundaryLeakError("Invalid tool_call entry")
        fn = tc.get("function") if isinstance(tc.get("function"), dict) else tc
        name = str(fn.get("name", "")).strip()
        if not tool_justified(name, policy, override_val=tool_val):
            raise BoundaryLeakError(f"Blocked unauthorized MCP tool call: {name or 'unknown'}")
        _check_arg_leaves(fn.get("arguments", {}), checker)

def filter_request(payload: Dict[str, Any], root_spec: str = DEFAULT_SPEC, tool_val: float = None) -> Tuple[Dict[str, Any], Dict[str, str]]:
    pipe = UnifiedHopperBandpass(root_spec=root_spec)
    pipe.ingest("root_inv", root_spec, heat=95, settled=True)
    policy = load_mcp_policy()
    if "prompt" in payload and isinstance(payload["prompt"], str):
        pipe.ingest("user_prompt", payload["prompt"], heat=90, settled=True)
        sealed = pipe.seal_bus(root_spec, ["root_inv", "user_prompt"])
        conditioned = next((x["payload"] for x in sealed["bus"] if x["id"] == "user_prompt"), payload["prompt"])
        out = {**payload, "prompt": conditioned}
    elif "messages" in payload and isinstance(payload["messages"], list):
        active = ["root_inv"]
        turn_counts = _turn_tool_counts(payload["messages"])
        last_prompt = " ".join(str(m.get("content", "")) for m in payload["messages"][-2:])
        approved_tools = condition_mcp_tools(payload.get("tools"), pipe, policy, active, tool_val=tool_val, turn_counts=turn_counts, prompt_text=last_prompt)
        total_m = len(payload["messages"])
        for idx, msg in enumerate(payload["messages"]):
            role = str(msg.get("role", "user"))
            content = str(msg.get("content", ""))
            sid = f"msg_{idx}"
            is_pinned = (role == "system") or (idx == 0) or (idx >= total_m - 2)
            if role == "system":
                pipe.slots[sid] = SignalSlot(sid, content, 95, True)
            elif role == "tool":
                in_current_turn = idx > max([-1] + [i for i, m in enumerate(payload["messages"]) if str(m.get("role", "")) == "user"])
                if in_current_turn:
                    pipe.ingest(sid, content, heat=90, settled=True)
                    active.append(sid)
                else:
                    pipe.ingest(sid, content, heat=max(10, 76 - (((total_m - 2) - idx) * 8)), settled=False)
            elif is_pinned:
                pipe.ingest(sid, content, heat=95, settled=True)
            else:
                age = (total_m - 2) - idx
                pipe.ingest(sid, content, heat=max(10, 82 - (age * 6)), settled=False)
            if is_pinned and role != "tool":
                active.append(sid)
        sealed = pipe.seal_bus(root_spec, active)
        bmap = {x["id"]: x["payload"] for x in sealed["bus"]}
        out = {k: v for k, v in payload.items() if k != "tools"}
        if approved_tools:
            out["tools"] = approved_tools
        out["messages"] = [{**m, "content": bmap[f"msg_{i}"]} for i, m in enumerate(payload["messages"]) if f"msg_{i}" in bmap]
    else:
        sealed = pipe.seal_bus(root_spec, ["root_inv"])
        out = dict(payload)
    headers = {"X-Bandpass-Anchor": sealed["anchor"], "X-Handoff-Seal": sealed["seal_sha256"][:16], "X-Pipeline-Us": str(sealed["elapsed_us"])}
    return out, headers

MAX_PAYLOAD_BYTES = 1_048_576
MAX_AUDIT_BYTES = 5_242_880
GENESIS_HASH = "0" * 64
_TAIL_CACHE: Dict[str, Tuple[int, str]] = {}

def _tail_hash(path: str) -> str:
    if not os.path.exists(path):
        _TAIL_CACHE[path] = (0, GENESIS_HASH)
        return GENESIS_HASH
    try:
        sz = os.path.getsize(path)
        if sz >= MAX_AUDIT_BYTES:
            os.replace(path, f"{path}.{int(time.time())}.rot")
            _TAIL_CACHE[path] = (0, GENESIS_HASH)
            return GENESIS_HASH
        cached = _TAIL_CACHE.get(path)
        if cached and cached[0] == sz:
            return cached[1]
        last = GENESIS_HASH
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    last = json.loads(line).get("entry_hash", GENESIS_HASH)
        _TAIL_CACHE[path] = (sz, last)
        return last
    except Exception:
        try:
            os.replace(path, f"{path}.{int(time.time())}.corrupt")
        except OSError:
            pass
        _TAIL_CACHE[path] = (0, GENESIS_HASH)
        return GENESIS_HASH

def verify_audit_chain(path: str = None) -> Tuple[bool, int, str]:
    target = path or AUDIT_PATH
    if not os.path.exists(target):
        return True, 0, GENESIS_HASH
    prev = GENESIS_HASH
    count = 0
    with open(target, "r", encoding="utf-8") as fh:
        for idx, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("prev_hash") != prev:
                raise ValueError(f"Audit chain broken at line {idx}: prev_hash mismatch")
            core = {k: row[k] for k in ("ts", "verdict", "path", "anchor", "detail", "prev_hash")}
            expected = _digest_obj((prev + json.dumps(core, sort_keys=True, separators=(",", ":"))).encode("utf-8")).hexdigest()
            if row.get("entry_hash") != expected:
                raise ValueError(f"Audit tamper detected at line {idx}: entry_hash mismatch")
            prev = expected
            count += 1
    return True, count, prev

def record_verdict(stat_key: str, verdict: str, path: str, detail: str = "", anchor: str = "") -> None:
    with STATS_LOCK:
        STATS[stat_key] = STATS.get(stat_key, 0) + 1
        prev = _tail_hash(AUDIT_PATH)
        core = {"ts": round(time.time(), 3), "verdict": verdict, "path": path, "anchor": anchor, "detail": detail[:160], "prev_hash": prev}
        ehash = _digest_obj((prev + json.dumps(core, sort_keys=True, separators=(",", ":"))).encode("utf-8")).hexdigest()
        entry = {**core, "entry_hash": ehash}
        with open(AUDIT_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, separators=(",", ":")) + "\n")

class UpstreamOfflineError(Exception):
    pass

def upstream_fetch(req: urllib.request.Request, timeout: int) -> Tuple[bytes, str]:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(), resp.headers.get("Content-Type", "application/json")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpstreamOfflineError(f"Upstream unreachable: {exc}") from exc

class PipelineProxyHandler(BaseHTTPRequestHandler):
    timeout = float(os.environ.get("HOPPER_SOCKET_TIMEOUT", "15.0"))

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def send_json(self, code: int, payload: bytes, extra: Dict[str, str] = None, ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        if self.path == "/health":
            with STATS_LOCK:
                snap = dict(STATS)
            self.send_json(200, json.dumps({"status": "ok", "stats": snap}).encode("utf-8"))
            return
        req = urllib.request.Request(UPSTREAM_BASE + self.path, method="GET")
        try:
            body, ctype = upstream_fetch(req, timeout=30)
            self.send_json(200, body, ctype=ctype)
        except UpstreamOfflineError as exc:
            record_verdict("upstream_502", "UPSTREAM_502", self.path, str(exc))
            self.send_json(502, json.dumps({"error": str(exc), "upstream_offline": True}).encode("utf-8"))

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                raise ValueError("Negative Content-Length")
        except ValueError as exc:
            record_verdict("blocked_hop0", "BLOCKED_HOP0", self.path, f"Invalid Content-Length: {exc}")
            self.send_json(400, json.dumps({"error": "Invalid Content-Length header", "blocked_at_hop_0": True}).encode("utf-8"))
            return
        if length > MAX_PAYLOAD_BYTES:
            record_verdict("blocked_hop0", "BLOCKED_HOP0", self.path, f"Payload {length}B exceeds {MAX_PAYLOAD_BYTES}B limit")
            self.close_connection = True
            self.send_json(413, json.dumps({"error": f"Payload exceeds {MAX_PAYLOAD_BYTES} byte limit", "blocked_at_hop_0": True}).encode("utf-8"), extra={"Connection": "close"})
            try:
                self.rfile.read(min(length, MAX_PAYLOAD_BYTES * 2))
            except Exception:
                pass
            return
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            data = json.loads(raw)
            wants_stream = bool(data.get("stream", False))
            spec = self.headers.get("X-Root-Spec", DEFAULT_SPEC)
            raw_tval = self.headers.get("X-Tool-Value")
            tval = float(raw_tval) if raw_tval is not None else None
            if tval is not None and (tval != tval or tval in (float('inf'), float('-inf'))):
                raise ValueError('Non-finite X-Tool-Value')
            filtered, hdrs = filter_request(data, root_spec=spec, tool_val=tval)
            filtered["stream"] = False
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError, TypeError, AttributeError) as exc:
            record_verdict("blocked_hop0", "BLOCKED_HOP0", self.path, f"Malformed payload: {exc}")
            self.send_json(400, json.dumps({"error": f"Malformed JSON payload: {exc}", "blocked_at_hop_0": True}).encode("utf-8"))
            return
        except (BoundaryLeakError, AnchorDriftError) as exc:
            record_verdict("blocked_hop0", "BLOCKED_HOP0", self.path, str(exc))
            self.send_json(400, json.dumps({"error": str(exc), "blocked_at_hop_0": True}).encode("utf-8"))
            return
        req = urllib.request.Request(UPSTREAM_BASE + self.path, data=json.dumps(filtered).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            body, _ = upstream_fetch(req, timeout=180)
        except UpstreamOfflineError as exc:
            record_verdict("upstream_502", "UPSTREAM_502", self.path, str(exc), hdrs["X-Bandpass-Anchor"])
            self.send_json(502, json.dumps({"error": str(exc), "upstream_offline": True}).encode("utf-8"))
            return
        try:
            parsed = json.loads(body.decode("utf-8"))
            reply_text = parsed.get("response") or parsed.get("message", {}).get("content", "")
            post_checker = UnifiedHopperBandpass(root_spec=spec)
            post_checker.check_boundaries(str(reply_text))
            verify_post_tool_calls(parsed, post_checker, load_mcp_policy(), tool_val=tval)
        except BoundaryLeakError as exc:
            record_verdict("blocked_post", "BLOCKED_POST", self.path, str(exc), hdrs["X-Bandpass-Anchor"])
            self.send_json(422, json.dumps({"error": str(exc), "blocked_post_inference": True}).encode("utf-8"))
            return
        record_verdict("passed", "PASSED", self.path, "ok", hdrs["X-Bandpass-Anchor"])
        has_tc = isinstance(parsed.get("message"), dict) and bool(parsed["message"].get("tool_calls"))
        out_bytes = (json.dumps(parsed, separators=(",", ":")) + ("\n" if wants_stream else "")).encode("utf-8") if (wants_stream or has_tc) else body
        ctype = "application/x-ndjson" if wants_stream else "application/json"
        self.send_json(200, out_bytes, extra=hdrs, ctype=ctype)

def serve(host: str = "127.0.0.1", port: int = 11435) -> None:
    srv = ThreadingHTTPServer((host, port), PipelineProxyHandler)
    print(f"HOPPER_BANDPASS_PROXY listening on {host}:{port} -> {UPSTREAM_BASE}")
    srv.serve_forever()

if __name__ == "__main__":
    serve()
