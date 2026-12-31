# Hopper Secure AI Suite (`v1.1.0`)

[![verify](https://github.com/C-qUR/hopper-secure-ai-suite/actions/workflows/verify.yml/badge.svg)](https://github.com/C-qUR/hopper-secure-ai-suite/actions/workflows/verify.yml)

**Sub-20-microsecond (`~17.5 us`), zero-dependency Universal MCP Thermal Membrane and bilateral AST Reference Monitor.**

Unifies **context window conditioning, unseen MCP tool capability gating, and Python/FFI boundary enforcement** under one deterministic law (`0 <= temperature <= floor(value * 3)`) using **100% Python stdlib (`0` third-party packages)**.

---

## 1. Six-Element Adversarial & Concurrency Scorecard (`28/28` CI-Verified Unit Tests)

| Medium | Harness | Verified Result | Failure Class Eliminated |
| :--- | :--- | :--- | :--- |
| **Fire** | `bin/doomsday_gauntlet.py` | **2,500 reqs / 50 threads @ `200.2 req/s`, `0` drops** + `audit.jsonl` self-heal | Thread-pool starvation, race conditions, corrupt-log crash loops |
| **Wind** | `bin/elemental_gauntlet.py` | **500 property-fuzzed AST/Unicode/MCP mutations -> `0` crashes, `0` leaks** | Unhandled `HTTP 500` errors and over-temperature tool bleed-through |
| **Void** | `bin/elemental_gauntlet.py` | **4/4 Byzantine upstream LLM escapes blocked at Hop-1 (`HTTP 422`)** | Rogue model responses smuggling `urllib`, `__class__.__base__`, `gi_frame`, or unlisted MCP tools |
| **Ice** | `bin/elemental_gauntlet.py` | **25 commit/`O(1)`-rollback fault cycles + 100x identical `X-Handoff-Seal`** | Dirty working trees on failed compiler checks and bus state drift |
| **Earth & Water** | `bin/chaos_probe.py` | **Mid-body TCP hangup recovery + 2,500-deep JSON bomb & UTF-16 surrogate blocks (`400`)** | Socket exhaustion, parser recursion bombs, and FFI boundary escapes |

---

## 2. Universal MCP Thermal Membrane (Zero Hardcoded Server Allowlists)

In-line wire sheath (`http://127.0.0.1:11435 -> http://127.0.0.1:11434`) that classifies **any current or unseen future MCP tool** (Hopper Gate, Blender, Filesystem, Unreal, CAD, SQL) into 4 capability bands (`0` Read -> `1` Verify -> `2` Mutate -> `3` Exec/Delete) and caps active schemas via prompt-resonance ranking (`MAX_ACTIVE_TOOLS = 12`) to protect 16 GB consumer GPU KV-caches.

---

## 3. Zero-Blacklist Default-Closed AST Passband & Refractory Anti-Loop

* **Default-Closed AST Temperature Gate:** Only `PURE_DUNDERS` (`temp=0`) and `PURE_MODULES` (`temp=1`) pass; unlisted modules (`os`, `pty`, `urllib`), reflection dunders (`__class__`, `__base__`), stack frames (`gi_*`, `f_builtins`), and `eval`/`exec` hit `temp=4` (unreachable).
* **Stateless Refractory Cooling & `O(1)` Rollback:** Fired tool slots cool (`heat: 85 -> 15`) with marginal value decay (`val / (1 + calls)`), while file writes execute inside `gate.Cell` + `gate.Journal` with automatic **`O(1)` rollback** and SHA-256 `audit.jsonl` hash chaining.

---

## 4. Quickstart

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s src/hopper_suite/tests -v
python bin/elemental_gauntlet.py
python src/hopper_suite/proxy.py
```

MIT License. Copyright (c) C-qUR.
