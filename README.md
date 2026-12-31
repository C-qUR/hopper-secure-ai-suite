<!-- HOPPER-ARCH-START -->
## Overview

The **Hopper Secure AI Suite** operates as foundational local infrastructure bound strictly to your workstation's loopback interface (`127.0.0.1`). Once running, every inference request naturally traverses a deterministic reference-monitor proxy before reaching the GPU--eliminating exposed LAN listeners, VRAM spillover, and unverified tool execution.

### Loopback Architecture & Port Flow

```text
[ Upstream Client / Agent UI ]
               |  (HTTP/JSON over 127.0.0.1)
               v
+-----------------------------------------+

|  hopper-gate (Reference Monitor Proxy)  |
|  * Deterministic AST & Policy Checks    |
|  * Instant Out-of-Bounds Rejection      |
+--------------+--------------------------+
               |  (Validated Local Hop)
               v
+-----------------------------------------+

|  thermal-bandpass-repeater & pipeline   |
|  * KV-Cache Envelope & Slot Management  |
|  * Prevents System-RAM Spillover        |
+--------------+--------------------------+
               |  (127.0.0.1:11434)
               v
[ Local Inference Engine (Ollama / GPU) ]
```

### Core Architectural Properties

* **Automatic Chokepoint Enforcement:** `hopper-gate` sits directly in the local request path, enforcing deterministic AST boundaries before any payload consumes GPU cycles.
* **Performance Through Gating:** Keeping context envelopes strictly within native VRAM bounds prevents slow PCIe/system-RAM spillover and drops malformed or runaway calls in milliseconds.
* **Zero-Dependency Isolation:** Operates entirely in local memory with zero external runtime dependencies, cleanly decoupling execution security from any upstream UI or private WireGuard/Tailscale tunnel.

### Verification & Failure-Mode Hardening (19-Test Suite)

Architecture claims in this repository are backed by systematic failure-mode testing across a 19-test verification matrix rather than synthetic happy-path runs:

| Layer / Component | Failure Mode Discovered | Root Cause & Architectural Fix | Verification |
| :--- | :--- | :--- | :--- |
| **`hopper-gate`** *(AST & Policy Proxy)* | **Malformed / Nested Payload Bypass** -- Deeply nested or partially malformed JSON/AST tool calls risked slipping past surface checks or hanging the parser. | Enforced strict, fail-closed AST boundary parsing and payload schema validation on `127.0.0.1` ingress prior to upstream forwarding. | Rejected deterministically in `<5 ms` with zero GPU compute triggered. |
| **`thermal-bandpass-repeater`** *(KV-Cache & Slot Control)* | **Cache-Eviction Race & VRAM Spillover** -- Rapid multi-turn prompts and oversized context bursts pushed allocations past the native VRAM envelope into slow system RAM. | Implemented deterministic slot eviction thresholds and bandpass context gating to clamp active KV-cache footprints inside native VRAM bounds. | Zero PCIe/system-RAM spillover across back-to-back high-context turns. |
| **`hopper-bandpass-pipeline`** *(End-to-End Orchestration)* | **Loopback Port & Lifecycle Desync** -- Sequential handoffs between the reference monitor, repeater, and Ollama (`127.0.0.1:11434`) could desynchronize under abrupt client disconnects. | Added deterministic loopback health checks, strict localhost binding verification, and clean connection teardown across every local hop. | All 25/25 integration and fault-injection tests pass cleanly without orphaned listeners. |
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
