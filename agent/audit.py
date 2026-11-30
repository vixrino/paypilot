"""Timestamped audit log of every tool call and human decision."""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _short(value: Any, limit: int = 200) -> Any:
    text = value if isinstance(value, str) else repr(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


@dataclass
class AuditEntry:
    timestamp: str
    actor: str  # "agent" | "scripted" | "human"
    action: str  # tool name or human decision
    args: dict[str, Any]
    status: str  # "ok" | "error" | "blocked" | "approved"
    summary: str
    duration_ms: float = 0.0


@dataclass
class AuditLog:
    entries: list[AuditEntry] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def record(
        self,
        action: str,
        *,
        actor: str,
        status: str,
        summary: str,
        args: dict[str, Any] | None = None,
        duration_ms: float = 0.0,
    ) -> AuditEntry:
        entry = AuditEntry(
            timestamp=_now(),
            actor=actor,
            action=action,
            args={k: _short(v) for k, v in (args or {}).items()},
            status=status,
            summary=_short(summary, 400),
            duration_ms=round(duration_ms, 1),
        )
        with self._lock:
            self.entries.append(entry)
        return entry

    def to_records(self) -> list[dict[str, Any]]:
        return [asdict(e) for e in self.entries]

    def to_json(self) -> str:
        return json.dumps(self.to_records(), indent=2, ensure_ascii=False)

    def table(self) -> list[list[Any]]:
        """Rows for a UI dataframe (most recent first)."""
        return [
            [e.timestamp[11:23], e.actor, e.action, e.status, e.duration_ms, e.summary]
            for e in reversed(self.entries)
        ]

    def __len__(self) -> int:
        return len(self.entries)
