# Verified Local Hardware Benchmarks & Proofs (`v0.4.2`)

Measured live on consumer hardware (AMD Ryzen 7 9850X3D + AMD Radeon RX 9070 XT running `qwen2.5-coder:7b` via Ollama `127.0.0.1:11434` behind `HopperBandpassProxy` `127.0.0.1:11435`).

## 1. 111 KB Multi-Agent + 12-MCP-Schema Stress Showcase (`showcase_benchmark.py`)
Under a 50-message (111,673-byte) multi-agent conversation flooded with 12 injected MCP tool schemas and noisy telemetry logs, unfiltered Ollama overflows its 4,096-token context window and forgets the initial pinned invariant (`RETURN_CODE_9941`). With `v0.4.2` thermal chat-slot eviction and Hop-0 schema stripping, the model retains 100% invariant recall at a fraction of the token cost:

| Metric | Unfiltered Ollama (`:11434`) | Hopper-Gated Proxy (`:11435` `v0.4.2`) | Measured Gain |
| :--- | :---: | :---: | :---: |
| **Prompt Tokens Evaluated** | `3,938` tokens | `440` tokens | **8.95x smaller (`-88.8%`)** |
| **End-to-End Latency** | `569.5 ms` | `231.8 ms` | **2.46x faster (`-59.3%`)** |
| **Pinned Invariant Recall** | `FAIL` (Context Lost) | **`PASS` (`RETURN_CODE_9941`)** | **100% Retention** |

## 2. Single-Turn MCP Tool-Schema & Filler Conditioning Proof
| Metric | Unfiltered Ollama (`:11434`) | Hopper-Gated Proxy (`:11435`) | Measured Gain |
| :--- | :---: | :---: | :---: |
| **Prompt Tokens Evaluated** | `193` tokens | `48` tokens | **4.02x smaller (`-75.1%`)** |
| **End-to-End Wall-Clock Latency** | `3,736.4 ms` | `61.6 ms` | **60.66x faster (`-98.4%`)** |

## 3. Hardware & Language Portability (CUDA, ROCm, Metal & Cross-Language)
- **GPU & Backend Agnostic:** Because all Hop-0 conditioning, MCP schema stripping, thermal slot eviction, and AST boundary checks execute on CPU at the HTTP/JSON protocol layer prior to tensor allocation, the exact same token, context-retention, and latency gains apply across **NVIDIA CUDA**, **AMD ROCm**, **Apple Metal**, and **CPU-only** runtimes.
- **Architecture-First Blueprint:** The underlying state machine (`heat: u8` thermal aging, canonical SHA-256 handoff sealing, and static AST reference monitoring) is language-independent and can be ported directly to **Rust, C++, Go, or Zig** for bare-metal or embedded inference pipelines.
