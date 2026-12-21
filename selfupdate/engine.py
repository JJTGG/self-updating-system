"""Deterministic bounded recovery: retry transient source failures only."""
from dataclasses import dataclass
from time import sleep
from typing import Callable
from .errors import UpdateError
from .state import canonical, digest, FileState
from .sources import Source

@dataclass(frozen=True)
class Result:
    status: str
    content_hash: str
    attempts: int

class Engine:
    def __init__(self, source: Source, validate: Callable, state: FileState, attempts: int = 3, pause: Callable = sleep, max_bytes: int = 10_485_760):
        if type(attempts) is not int or not 1 <= attempts <= 5:
            raise UpdateError("invalid_attempt_limit")
        self.source, self.validate, self.state = source, validate, state
        self.attempts, self.pause, self.max_bytes = attempts, pause, max_bytes
    def run(self) -> Result:
        for attempt in range(1, self.attempts + 1):
            try:
                payload = self.source.fetch()
                break
            except UpdateError as exc:
                if not exc.retryable or attempt == self.attempts:
                    raise
                self.pause(min(2 ** (attempt-1), 8))
        self.validate(payload)
        content = canonical(payload)
        if len(content) > self.max_bytes:
            raise UpdateError("response_too_large")
        changed = self.state.publish(content)
        return Result("updated" if changed else "unchanged", digest(content), attempt)
