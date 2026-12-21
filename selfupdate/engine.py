"""Deterministic bounded recovery: retry transient source failures only."""
from dataclasses import dataclass
from time import sleep
from typing import Callable
from .errors import UpdateError
from .state import canonical, digest
from .storage import StateBackend
from .events import EngineEvent, Observer
from .sources import Source

@dataclass(frozen=True)
class Result:
    status: str
    content_hash: str
    attempts: int

class Engine:
    def __init__(self, source: Source, validate: Callable, state: StateBackend, attempts: int = 3, pause: Callable = sleep, max_bytes: int = 10_485_760, observer: Observer | None = None):
        if type(attempts) is not int or not 1 <= attempts <= 5:
            raise UpdateError("invalid_attempt_limit")
        if type(max_bytes) is not int or max_bytes < 1:
            raise UpdateError("invalid_payload_limit")
        self.observer = observer
        self.source, self.validate, self.state = source, validate, state
        self.attempts, self.pause, self.max_bytes = attempts, pause, max_bytes
    def _emit(self, kind: str, attempt: int, content_hash: str | None = None):
        if self.observer is not None:
            try:
                self.observer(EngineEvent(kind, attempt, content_hash))
            except Exception:
                # Observers are best-effort, not part of the publication transaction.
                pass

    def run(self) -> Result:
        attempt = 0
        self._emit("started", attempt)
        try:
            for attempt in range(1, self.attempts + 1):
                self._emit("fetch_attempt", attempt)
                try:
                    payload = self.source.fetch()
                    break
                except UpdateError as exc:
                    if not exc.retryable or attempt == self.attempts:
                        raise
                    self._emit("retry", attempt)
                    self.pause(min(2 ** (attempt-1), 8))
            self.validate(payload)
            content = canonical(payload)
            if len(content) > self.max_bytes:
                raise UpdateError("response_too_large")
            changed = self.state.publish(content)
            result = Result("updated" if changed else "unchanged", digest(content), attempt)
        except Exception:
            self._emit("failed", attempt)
            raise
        self._emit(result.status, attempt, result.content_hash)
        return result
