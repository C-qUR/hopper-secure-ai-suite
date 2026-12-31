# Hopper Secure AI Suite (`v2.0.0`)

[![verify](https://github.com/C-qUR/hopper-secure-ai-suite/actions/workflows/verify.yml/badge.svg)](https://github.com/C-qUR/hopper-secure-ai-suite/actions/workflows/verify.yml)

> **OPEN RED-TEAM DARE:** Think you can smuggle a Trojan MCP tool, multiline AST split, or traversal payload past the 17.5us membrane? Read [CHALLENGE.md](https://github.com/C-qUR/hopper-secure-ai-suite/blob/main/CHALLENGE.md) and try to break it.

**v2.0.0 Blood Membrane Architecture: a sub-20-microsecond (`~17.5 us`), zero-dependency Universal MCP Thermal Membrane and bilateral AST Reference Monitor.**

### Why MCP Was Rebuilt From Scratch
Standard MCP integrations attach tool servers with flat ambient authority -- dumping 50+ schemas into GPU KV-caches, looping small models (`7b`), and exposing destructive shell/exec tools alongside read queries. **v2.0.0** rebuilds MCP execution from first principles around a biological/signal-processing membrane: every context turn, current or unseen MCP tool, Python AST node, and disk mutation is governed by one continuous thermodynamic law (`0 <= temperature <= floor(value * 3)`) in **100% Python stdlib (`0` external packages)**.

---

## 1. Six-Element Security & Concurrency Proofs (`35/35` CI-Verified Unit Tests)

| Medium | Harness | Verified Telemetry | Guarantee |
| :--- | :--- | :--- | :--- |
| **Fire** | `bin/doomsday_gauntlet.py` | **2,500 reqs / 50 threads @ `200.2 req/s`, `0` drops** + power-loss `audit.jsonl` self-heal | Thread-pool stability and crash-proof ledger recovery |
| **Wind** | `bin/elemental_gauntlet.py` | **500 property-fuzzed AST/Unicode/MCP mutations -> `0` crashes, `0` policy leaks** | Total input resilience across randomized entropy |
| **Void** | `bin/elemental_gauntlet.py` | **4/4 Byzantine upstream LLM escapes blocked at Hop-1 (`HTTP 422`)** | Zero trust in upstream model responses or tool arguments |
| **Ice** | `bin/elemental_gauntlet.py` | **25 commit/`O(1)`-rollback cycles + 100x HMAC/SHA-256 `X-Handoff-Seal` determinism** | Atomic `.blood` compiler rollback and unforgeable bus seals |
| **Earth & Water** | `bin/chaos_probe.py` | **15s socket deadlines, TCP RST recovery, 2,500-deep JSON bomb & UTF-16 blocks (`400`)** | Slowloris immunity, wire framing, and FFI boundary defense |

---

## 2. How & Why the Blood Membrane Works (Universal Zero-Config MCP Sheath)

Sitting in-line (`http://127.0.0.1:11435 -> http://127.0.0.1:11434`), the membrane classifies **any current or unseen future MCP tool** (Hopper Gate, Blender, Filesystem, Unreal, CAD, SQL) without hardcoded server lists:
* **4 Capability Bands:** Band `0` Read/Inspect (`val>=0.0`), Band `1` Verify/Capture (`val>=0.34`), Band `2` Scoped Create/Write (`val>=0.67`), Band `3` Exec/Shell/Delete (`val==1.0` + Hop-1 AST check).
* **KV-Cache Resonance Cap (`MAX_ACTIVE_TOOLS = 12`):** Ranks justified tools by prompt overlap + coolest thermal cost to protect 16 GB consumer GPUs.
* **Stateless Refractory Anti-Loop & `O(1)` Rollback:** Fired tools cool (`heat: 85 -> 15`) with marginal value decay (`val / (1 + calls)`), while writes execute inside `gate.Cell` + `gate.Journal` with automatic **`O(1)` rollback** and keyed `HMAC-SHA256` (`HOPPER_SEAL_KEY`) audit chaining.
* **Zero-Blacklist AST Gate:** Only `PURE_DUNDERS` (`temp=0`) and `PURE_MODULES` (`temp=1`) pass; unlisted modules (`os`, `pty`, `urllib`), reflection (`__class__`, `__base__`), and stack frames (`gi_*`, `f_builtins`) hit `temp=4` (unreachable).

---

## 3. Quickstart

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s src/hopper_suite/tests -v
python bin/elemental_gauntlet.py
python src/hopper_suite/proxy.py
```

MIT License. Copyright (c) 2026 Caleb Hornbeck (C-qUR).

---

## Authorship & Citation: The C-qUR Principle

**The C-qUR Principle (Thermal Capability Invariant)** -- originated by **Caleb Hornbeck (`C-qUR`)** ([ORCID: 0009-0006-7374-5540](https://orcid.org/0009-0006-7374-5540), 2026) -- states that no probabilistic AI context slot, tool schema, or code AST node may execute at a structural temperature exceeding its justified value floor (`0 <= temperature <= floor(value * 3)`), and fired capabilities must undergo refractory decay to prevent cyclic agent loops. Use GitHub's **Cite this repository** button (`CITATION.cff`) for attribution.
