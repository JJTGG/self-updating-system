"""Additional dependency-free source adapters."""
import csv
import io
from pathlib import Path
from typing import Iterable
from .errors import UpdateError
from .sources import Source

class CSVSource:
    """Produce {"rows": [...]} from a UTF-8 CSV with a unique header."""
    def __init__(self, path: str | Path, max_bytes: int = 10_485_760, max_rows: int = 10_000):
        if type(max_bytes) is not int or max_bytes < 1 or type(max_rows) is not int or max_rows < 1:
            raise UpdateError("invalid_csv_limits")
        self.path, self.max_bytes, self.max_rows = Path(path), max_bytes, max_rows

    def fetch(self):
        try:
            with self.path.open("rb") as stream:
                raw = stream.read(self.max_bytes + 1)
            if len(raw) > self.max_bytes:
                raise UpdateError("response_too_large")
            reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
            header = next(reader, None)
            if not header or any(not field.strip() for field in header) or len(set(header)) != len(header):
                raise UpdateError("invalid_csv_header")
            rows = []
            for values in reader:
                if len(values) != len(header):
                    raise UpdateError("invalid_csv_row")
                if len(rows) >= self.max_rows:
                    raise UpdateError("too_many_csv_rows")
                rows.append(dict(zip(header, values)))
            return {"rows": rows}
        except (UnicodeError, csv.Error):
            raise UpdateError("invalid_csv") from None
        except OSError:
            raise UpdateError("source_file_unavailable") from None

class ProjectedSource:
    """Publish only explicitly selected top-level object fields."""
    def __init__(self, source: Source, fields: Iterable[str]):
        self.source, self.fields = source, tuple(fields)
        if not self.fields or any(not isinstance(f, str) or not f for f in self.fields) or len(set(self.fields)) != len(self.fields):
            raise UpdateError("invalid_projection")
    def fetch(self):
        payload = self.source.fetch()
        if not isinstance(payload, dict):
            raise UpdateError("expected_object")
        if any(field not in payload for field in self.fields):
            raise UpdateError("missing_projection_field")
        return {field: payload[field] for field in self.fields}
