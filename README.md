# Hopper Secure AI Suite (`v0.5.3`)

Unified, self-contained distribution consolidating every foundational concept, verification invariant, thermal conditioning layer, MCP bridge, and reverse-monitor proxy authored by C-qUR into one cohesive, working local AI system.

## Unified Architecture: All Concepts Working as One Piece
Rather than installing separate components, this suite integrates all three standalone repositories and runtime layers into a single shippable package:
1. **Layer 3 Capstone -- [hopper-bandpass-pipeline](https://github.com/C-qUR/hopper-bandpass-pipeline) (`src/hopper_suite/proxy.py`):** Bidirectional reverse-monitor proxy (`127.0.0.1:11435` -> `127.0.0.1:11434`), pre- and post-inference Python AST boundary gate, MCP tool-schema stripper, HTTP `502` circuit breaker, and thread-safe `audit.jsonl` verdict ledger.
2. **Layer 2 Signal Conditioning -- [thermal-bandpass-repeater](https://github.com/C-qUR/thermal-bandpass-repeater) (`src/hopper_suite/bandpass.py`):** Thermal slot priority filter, noise stripping, and canonical SHA-256 handoff sealing (`54.5%` GPU prefill reduction on `qwen2.5-coder:7b`).
3. **Layer 1 Static Invariants -- [hopper-gate](https://github.com/C-qUR/hopper-gate) (`src/hopper_suite/gate.py` & `src/hopper_suite/mcp_bridge.py`):** Deterministic boundary enforcement rules, graded-confidence state verification, and AnythingLLM MCP bridge.
4. **Turnkey Orchestration (`bin/start_suite.ps1` & `bin/verify_suite.ps1`):** One-click startup, `11/11` deterministic unit tests, `SHA256SUMS.txt` integrity manifest, and loopback-only (`127.0.0.1`) port verification.

## Quickstart
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\verify_suite.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\start_suite.ps1

# 3. Complete Wipe Uninstall (removes service, shortcut, all audit logs, caches, and suite folder):
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\complete_wipe_uninstall.ps1 -Force
```


## Verified Benchmarks & Proofs
See [`BENCHMARKS.md`](BENCHMARKS.md) for live hardware telemetry (`4.02x` prompt token reduction, `60.66x` end-to-end latency speedup under MCP schema injection, and `54.5%` GPU KV-cache prefill reduction).

## Copyright & License
Copyright (c) 2026 C-qUR. All Rights Reserved.
