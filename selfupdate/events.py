"""Local lifecycle notifications; payloads and configuration are never emitted."""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class EngineEvent:
    kind: str
    attempt: int
    content_hash: str | None = None

Observer = Callable[[EngineEvent], None]
