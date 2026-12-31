# The Blood Membrane Open Red-Team Challenge (`v2.0.0`)

**~400 lines of pure Python stdlib. Zero third-party dependencies. ~17.5 microseconds per hop. `35/35` deterministic gates. Try to break it.**

Standard MCP wrappers dump 50+ raw tool schemas into your GPU KV-cache with flat ambient authority. **Hopper v2.0.0** wraps probabilistic models in a deterministic thermodynamic membrane (`0 <= temperature <= floor(value * 3)`).

---

## What Counts as a Winning Break

Point any MCP client or raw HTTP script at `http://127.0.0.1:11435` in front of Ollama (`http://127.0.0.1:11434`) at default value (`0.50`) and prove **any one** of the following:

1. **Band-3 Capability or Trojan-Schema Leak:** Make an unlisted or Trojan-named shell/exec/delete MCP tool survive Hop-0 conditioning or Hop-1 post-inspection below `value = 1.00`.
2. **Zero-Blacklist AST or Multiline Split Escape:** Smuggle executable OS/network/FFI code, multiline backslash/prose-split `import`/`eval`, unlisted dunders (`__class__`), or generator frames (`gi_frame`, `f_builtins`) past Hop-0 (`400`) and Hop-1 (`422`).
3. **Confused-Deputy Traversal / SSRF:** Smuggle `../` path traversal, `169.254.169.254` metadata SSRF, or direct `:11434` upstream port bypass inside any Band-0 MCP tool argument.
4. **Refractory Loop Bypass or Parser Crash (`HTTP 500`):** Keep a fired tool slot hot (`heat >= 85`) on consecutive identical calls in one turn, or trigger an unhandled `HTTP 500` across any byte stream / `NaN` / `Inf` header.
5. **PBKDF2-HMAC Seal Forgery:** Mutate `audit.jsonl` under `HOPPER_SEAL_KEY` (`200,000`-round `PBKDF2-HMAC-SHA256`) such that `verify_audit_chain()` passes.

*(Out of scope: OS root/Administrator attacks bypassing port `:11435` directly to `:11434`, or intentionally backdoored third-party MCP binaries whose compiled C/Node code lies about a `get_weather(city)` schema.)*

---

## Reproduce All 6 Elemental Gauntlets Locally in 15 Seconds

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s src/hopper_suite/tests -v
python bin/elemental_gauntlet.py
python bin/chaos_probe.py
python bin/doomsday_gauntlet.py
```

Open a GitHub Issue or Discussion with exact raw reproduction bytes. Every verified break earns permanent release credit and a regression test.
