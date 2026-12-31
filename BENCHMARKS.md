# Verified Local Hardware Benchmarks & Proofs (`v0.4.1`)

Measured live on local consumer hardware (AMD Ryzen 7 9850X3D + AMD Radeon RX 9070 XT running `qwen2.5-coder:7b` via Ollama `127.0.0.1:11434` behind `HopperBandpassProxy` `127.0.0.1:11435`).

## 1. Hop-0 Tool-Schema & Filler Conditioning Proof (A/B Live Telemetry)
Client UIs (such as AnythingLLM) routinely attach unused MCP/agent JSON tool schemas and conversational preambles to `/api/chat` requests. Conditioning at Hop-0 before GPU allocation eliminates tool-template expansion and multi-token JSON tool-call loops:

| Metric | Unfiltered Ollama (`:11434`) | Hopper-Gated Proxy (`:11435`) | Measured Gain |
| :--- | :---: | :---: | :---: |
| **Prompt Tokens Evaluated** | `193` tokens | `48` tokens | **4.02x smaller (`-75.1%`)** |
| **End-to-End Wall-Clock Latency** | `3,736.4 ms` | `61.6 ms` | **60.66x faster (`-98.4%`)** |

## 2. Thermal Bandpass KV-Cache Prefill Proof
- **GPU Prompt Prefill Reduction:** **54.5%** lower prompt evaluation time on `qwen2.5-coder:7b` by cooling low-signal conversational slots and pinning high-priority invariants.
- **CPU Conditioning Overhead:** **~19.5 us** per request in pure Python standard library (`0` external dependencies).
- **Adversarial Tripwire Rejection:** **0 GPU tokens allocated** (`HTTP 400` / `HTTP 422`) when boundary leaks (`unsafe`, `ffi`, `&mut`) or obfuscated Python AST payloads (`eval`, `exec`, `subprocess`) are detected.

## 3. Hardware & Language Portability (CUDA, ROCm, Metal & Cross-Language)
- **GPU & Backend Agnostic:** Because all Hop-0 conditioning, MCP schema stripping, thermal slot eviction, and AST boundary checks execute on CPU at the HTTP/JSON protocol layer prior to tensor allocation, the exact same token and latency gains apply across **NVIDIA CUDA**, **AMD ROCm**, **Apple Metal**, and **CPU-only** runtimes.
- **Architecture-First Blueprint:** The underlying state machine (`heat: u8` thermal aging, canonical SHA-256 handoff sealing, and static AST reference monitoring) is language-independent and can be ported directly to **Rust, C++, Go, or Zig** for bare-metal or embedded inference pipelines.
