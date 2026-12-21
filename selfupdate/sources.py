"""Source adapters; custom implementations satisfy the Source protocol."""
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Protocol, Any
from urllib.parse import urlsplit
from .errors import UpdateError

class Source(Protocol):
    def fetch(self) -> Any: ...

def decode(raw: bytes, limit: int):
    if len(raw) > limit:
        raise UpdateError("response_too_large")
    try:
        return json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, RecursionError):
        raise UpdateError("invalid_json") from None

class FileSource:
    def __init__(self, path: str | Path, max_bytes: int = 10_485_760):
        self.path, self.limit = Path(path), max_bytes
    def fetch(self):
        try:
            with self.path.open("rb") as f:
                return decode(f.read(self.limit + 1), self.limit)
        except OSError:
            raise UpdateError("source_file_unavailable") from None

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class HTTPSource:
    """Operator-trusted HTTPS endpoints only; never accepts URLs from payloads."""
    def __init__(self, url: str, timeout: float = 15, max_bytes: int = 10_485_760):
        try:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
                raise ValueError()
        except ValueError:
            raise UpdateError("invalid_source_url") from None
        self.url, self.timeout, self.limit = url, timeout, max_bytes
        self.opener = urllib.request.build_opener(_NoRedirect())
    def fetch(self):
        try:
            request = urllib.request.Request(self.url, headers={"Accept": "application/json", "User-Agent": "selfupdate-engine/0.2"})
            with self.opener.open(request, timeout=self.timeout) as response:
                return decode(response.read(self.limit + 1), self.limit)
        except urllib.error.HTTPError as exc:
            raise UpdateError("source_http_" + str(exc.code), retryable=exc.code in (408, 429, 500, 502, 503, 504)) from None
        except (OSError, TimeoutError, ValueError):
            raise UpdateError("source_connection_error", retryable=True) from None
