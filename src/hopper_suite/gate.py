---"""
Blood core -------- the phase-gated multi-engine cell (foundation scaffold).

Reconstructed strictly from the architecture paragraph in this repo's README.md:

    "Work flows through a multi-engine cell: every phase has a warmer/colder
     temperature (value vs. risk), a journal snapshot before execution,
     O(1) rollback on failure, and a boundary-verified handoff. No phase runs
     hotter than its value justifies. The whole system is scripted, not
     agent-looped."

Pure software: no hardware, driver, firmware, network, or LLM surface.

STATUS -------- SCAFFOLD, NOT RECOVERED CODE. The original Blood framework source is
not on this machine (SESSION-AUDIT.md section 6). This module is the software
foundation the real blood code will be mounted onto, so value-gate testing
(roadmap step 5) can begin safely today.
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

MAX_TEMPERATURE = 3          # coldest = 0 ... hottest = 3
JOURNAL_VERSION = 1


class GateError(RuntimeError):
    """A phase was blocked because its temperature exceeds its value."""


class HandoffError(RuntimeError):
    """A handoff failed boundary verification (checksum mismatch)."""


@dataclass(frozen=True)
class Phase:
    """One scripted phase of a cell run."""
    name: str
    value: float          # 0.0 .. 1.0 -------- what this phase is worth
    temperature: int      # 0 .. MAX_TEMPERATURE -------- how hot/risky it runs
    run: Callable[[], Any]

    def max_allowed_temperature(self) -> int:
        # Strict (floor): a phase never gets credit it hasn't earned.
        return int(self.value * MAX_TEMPERATURE)

    def justified(self) -> bool:
        """No phase runs hotter than its value justifies."""
        return 0 <= self.temperature <= self.max_allowed_temperature()


@dataclass
class Journal:
    """
    Append-only journal with snapshot-before-execution.

    Rollback is O(1): every entry carries the id of the state snapshot that
    was live before it ran; rolling back re-points to that snapshot instead
    of copying or replaying state. Snapshots are deep-copied at write time so
    in-place mutation by a failing phase cannot corrupt the rollback target.
    """
    path: Path
    _states: dict[str, Any] = field(default_factory=dict)
    _entries: list[dict] = field(default_factory=list)

    def snapshot(self, label: str, state: Any) -> str:
        snap_id = f"{len(self._entries)}:{label}:{time.time_ns()}"
        self._states[snap_id] = copy.deepcopy(state)
        return snap_id

    def record(self, phase: str, snapshot_id: str, result: Any, ok: bool) -> None:
        entry = {
            "v": JOURNAL_VERSION,
            "t": time.time(),
            "phase": phase,
            "pre_snapshot": snapshot_id,
            "ok": ok,
            "result": repr(result)[:200],
        }
        self._entries.append(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def rollback_target(self) -> str | None:
        """The snapshot to return to after a failure: the last recorded pre-state."""
        for entry in reversed(self._entries):
            return entry["pre_snapshot"]
        return None

    def state_of(self, snap_id: str) -> Any:
        return self._states.get(snap_id)

    @property
    def entries(self) -> list[dict]:
        return list(self._entries)


def seal_handoff(state: Any) -> dict:
    """Boundary-verified handoff: serialize + checksum."""
    payload = json.dumps(state, sort_keys=True, default=repr).encode("utf-8")
    return {"payload": payload.decode("utf-8"), "sha256": hashlib.sha256(payload).hexdigest()}


def verify_handoff(sealed: dict) -> Any:
    payload = sealed["payload"].encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    if digest != sealed["sha256"]:
        raise HandoffError(f"handoff checksum mismatch: {digest} != {sealed['sha256']}")
    return json.loads(sealed["payload"])


@dataclass
class CellResult:
    ok: bool
    completed: list[str]
    rolled_back_to: str | None
    error: str | None


class Cell:
    """
    Scripted runner for one multi-engine cell.

    For each phase, in order:
      1. gate    -------- block if temperature exceeds what value justifies
      2. journal -------- snapshot live state BEFORE execution (deep copy)
      3. execute -------- run the phase callable
      4. handoff -------- seal + verify state at the boundary before the next phase

    On any failure: roll back to the pre-phase snapshot (O(1) re-point) and
    stop. After a failure the journal is the authority on state -------- callers
    should re-read cell.state rather than trusting their original reference.
    """

    def __init__(self, journal: Journal, state: Any):
        self.journal = journal
        self.state = state

    def run(self, phases: list[Phase]) -> CellResult:
        completed: list[str] = []
        pre_cell = self.journal.snapshot("pre-cell", self.state)
        for phase in phases:
            if not phase.justified():
                self.journal.record(phase.name, pre_cell, None, ok=False)
                return CellResult(
                    False, completed, pre_cell,
                    f"gate blocked '{phase.name}': temp {phase.temperature} > "
                    f"max {phase.max_allowed_temperature()} for value {phase.value}",
                )
            snap = self.journal.snapshot(phase.name, self.state)
            try:
                result = phase.run()
            except Exception as exc:
                self.journal.record(phase.name, snap, exc, ok=False)
                self.state = self.journal.state_of(snap)  # O(1) rollback
                return CellResult(False, completed, snap, f"phase '{phase.name}' failed: {exc!r}")
            self.journal.record(phase.name, snap, result, ok=True)
            completed.append(phase.name)
            # boundary-verified handoff into the next phase
            sealed = seal_handoff(self.state)
            self.state = verify_handoff(sealed)
        return CellResult(True, completed, None, None)
