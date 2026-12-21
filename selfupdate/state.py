"""Content-addressed snapshots with atomic latest publication."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from .errors import UpdateError

def canonical(payload) -> bytes:
    try:
        return (json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()
    except (TypeError, ValueError, UnicodeError, RecursionError):
        raise UpdateError("invalid_serializable_payload") from None

def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()

def atomic_write(path: Path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".update-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)

class FileState:
    """Single writer per state directory. Orchestrators must serialize runs."""
    def __init__(self, root: str | Path, retention: int = 20):
        if type(retention) is not int or not 2 <= retention <= 1000:
            raise UpdateError("invalid_retention")
        self.root = Path(root)
        self.latest = self.root / "latest.json"
        self.snapshots = self.root / "snapshots"
        self.retention = retention
    def publish(self, content: bytes) -> bool:
        try:
            if self.latest.exists():
                try:
                    previous = canonical(json.loads(self.latest.read_bytes()))
                except (ValueError, UnicodeError):
                    raise UpdateError("state_corrupt") from None
                if previous == content:
                    return False
            snap = self.snapshots / (digest(content) + ".json")
            atomic_write(snap, content)
            atomic_write(self.latest, content)
            # Publication is complete; retention is best-effort, never misreport it.
            try:
                files = sorted(self.snapshots.glob("*.json"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
                keep = {snap, *[p for p in files if p != snap][:self.retention-1]}
                for path in files:
                    if path not in keep:
                        path.unlink()
            except OSError:
                pass
            return True
        except OSError:
            raise UpdateError("state_write_failed") from None
    def restore(self, snapshot_hash: str, validate) -> bool:
        if len(snapshot_hash) != 64 or any(c not in "0123456789abcdef" for c in snapshot_hash):
            raise UpdateError("invalid_snapshot")
        try:
            content = (self.snapshots / (snapshot_hash + ".json")).read_bytes()
            if digest(content) != snapshot_hash:
                raise UpdateError("snapshot_corrupt")
            validate(json.loads(content))
        except (OSError, ValueError, UnicodeError):
            raise UpdateError("snapshot_unavailable") from None
        return self.publish(content)
