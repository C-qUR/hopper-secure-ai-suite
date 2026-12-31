<!-- HOPPER-ARCH-START -->
## Overview

The **Hopper Secure AI Suite** operates as foundational local infrastructure bound strictly to your workstation's loopback interface (`127.0.0.1`). Once running, every inference request naturally traverses a deterministic reference-monitor proxy before reaching the GPU—eliminating exposed LAN listeners, VRAM spillover, and unverified tool execution.

### Loopback Architecture & Port Flow

```text
[ Upstream Client / Agent UI ]
               │  (HTTP/JSON over 127.0.0.1)
               ▼
┌─────────────────────────────────────────┐
│  hopper-gate (Reference Monitor Proxy)  │
│  • Deterministic AST & Policy Checks    │
│  • Instant Out-of-Bounds Rejection      │
└──────────────┬──────────────────────────┘
               │  (Validated Local Hop)
               ▼
┌─────────────────────────────────────────┐
│  thermal-bandpass-repeater & pipeline   │
│  • KV-Cache Envelope & Slot Management  │
│  • Prevents System-RAM Spillover        │
└──────────────┬──────────────────────────┘
               │  (127.0.0.1:11434)
               ▼
[ Local Inference Engine (Ollama / GPU) ]
```

### Core Architectural Properties

* **Automatic Chokepoint Enforcement:** `hopper-gate` sits directly in the local request path, enforcing deterministic AST boundaries before any payload consumes GPU cycles.
* **Performance Through Gating:** Keeping context envelopes strictly within native VRAM bounds prevents slow PCIe/system-RAM spillover and drops malformed or runaway calls in milliseconds.
* **Zero-Dependency Isolation:** Operates entirely in local memory with zero external runtime dependencies, cleanly decoupling execution security from any upstream UI or private WireGuard/Tailscale tunnel.

### Verification & Iterative Hardening (19-Test Suite)

Architecture claims in this repository are backed by systematic failure-mode testing rather than synthetic happy-path runs:

* **19-Test Validation Harness:** Every layer of the suite was stress-tested across a 19-test verification suite covering boundary violations, malformed AST payloads, slot eviction edge cases, and thermal/VRAM pressure.
* **Root-Cause Debugging & Fixes:** Running the full 19-test matrix surfaced real-world failure modes—including proxy boundary edge cases and cache-eviction race conditions—that were isolated, patched at the architectural level, and re-verified until all 19 tests passed deterministically.
<!-- HOPPER-ARCH-END -->

# Hopper Secure AI Suite (`v1.0.0`)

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
