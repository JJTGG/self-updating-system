"""Reusable JSON update engine. No third-party runtime dependencies."""
from .engine import Engine, Result
from .sources import HTTPSource, FileSource, Source
from .validation import object_fields, all_of, field, array_items
from .state import FileState
from .errors import UpdateError

from .adapters import CSVSource, ProjectedSource
from .inspection import IntegrityReport, inspect_state

from .storage import StateBackend, SQLiteState
from .events import EngineEvent, Observer

__all__ = ["Engine", "Result", "HTTPSource", "FileSource", "Source", "object_fields", "FileState", "UpdateError", "CSVSource", "ProjectedSource", "IntegrityReport", "inspect_state", "StateBackend", "SQLiteState", "EngineEvent", "Observer", "all_of", "field", "array_items"]
