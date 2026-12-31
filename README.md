# Hopper Secure AI Suite (`v0.4.1`)

Self-contained, zero-dependency distribution uniting all three deterministic AI layers and MCP bridge into a single shippable package.

## Package Layout
- `src/hopper_suite/proxy.py` -- Layer 3 Capstone: Bidirectional reverse-monitor proxy (`127.0.0.1:11435` -> `127.0.0.1:11434`), Python AST gate, HTTP `502` circuit breaker, and `audit.jsonl` ledger.
- `src/hopper_suite/bandpass.py` -- Layer 2: Thermal bandpass slot conditioner and canonical SHA-256 handoff seal.
- `src/hopper_suite/gate.py` -- Layer 1: Static boundary invariants and deterministic verification core.
- `src/hopper_suite/mcp_bridge.py` -- AnythingLLM MCP server bridge (`hopper-gate`).
- `bin/start_suite.ps1` -- One-click 5-step local AI launcher & loopback security verifier.
- `bin/verify_suite.ps1` -- Offline compile, 7-bit ASCII hygiene, and unit test runner.

## Quickstart
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\verify_suite.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\start_suite.ps1
```

## Copyright & License
Copyright (c) 2026 C-qUR. All Rights Reserved.
