"""Read-only filesystem snapshot integrity diagnostics."""
from dataclasses import dataclass
from pathlib import Path
from .errors import UpdateError
from .state import digest
from .sources import decode

@dataclass(frozen=True)
class IntegrityReport:
    status: str
    latest_hash: str | None
    snapshots: int
    invalid_snapshots: int
    latest_snapshot_present: bool

def inspect_state(root: str | Path, max_bytes: int = 10_485_760, max_snapshots: int = 1000) -> IntegrityReport:
    if type(max_bytes) is not int or max_bytes < 1 or type(max_snapshots) is not int or max_snapshots < 1:
        raise UpdateError("invalid_inspection_limits")
    root = Path(root)
    latest = root / "latest.json"
    snapshots = root / "snapshots"
    def read(path):
        if path.is_symlink() or not path.is_file():
            raise UpdateError("invalid_state_file")
        with path.open("rb") as stream:
            content = stream.read(max_bytes + 1)
        decode(content, max_bytes)
        return digest(content)
    try:
        latest_hash = read(latest) if latest.exists() or latest.is_symlink() else None
        count = invalid = 0
        matched = False
        if snapshots.is_symlink():
            raise UpdateError("invalid_state_directory")
        for path in snapshots.glob("*.json"):
            count += 1
            if count > max_snapshots:
                raise UpdateError("too_many_snapshots")
            try:
                actual = read(path)
                if path.stem != actual:
                    invalid += 1
                elif actual == latest_hash:
                    matched = True
            except (UpdateError, OSError):
                invalid += 1
        status = "empty" if latest_hash is None and not count else "healthy" if matched and not invalid else "degraded"
        return IntegrityReport(status, latest_hash, count, invalid, matched)
    except OSError:
        raise UpdateError("state_inspection_failed") from None
