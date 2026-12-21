# Extending the engine: storage, validation and events

The engine accepts any implementation of StateBackend.publish(content: bytes)
returning whether the canonical JSON changed. FileState remains the default for
the CLI and GitHub workflow. SQLiteState is an optional SDK backend using only
the Python standard library and a local SQLite database.

```python
from selfupdate import (
    Engine, FileSource, SQLiteState, object_fields, all_of, field, array_items,
)

validate = all_of(
    object_fields({"rows": "array"}),
    field("rows", array_items(object_fields({"name": "string"}), max_items=1000)),
)
state = SQLiteState("records.db", retention=20)
engine = Engine(FileSource("records.json"), validate, state,
                observer=lambda event: print(event.kind, event.attempt))
result = engine.run()
```

SQLite stores content-addressed snapshots and a current pointer in one
transaction. Retention is applied inside the same transaction; restoration
validates the hash and application schema before publication. latest_bytes()
returns the current canonical JSON bytes or None. Keep the database on trusted
local storage; this is not a distributed storage or cross-tenant solution.
Do not publish or commit a database containing confidential information.

Composable validators all_of, field and array_items allow nested rules without
a schema dependency. They raise sanitized UpdateError codes. They are not a
complete JSON Schema implementation.

Observers receive frozen EngineEvent objects: started, fetch_attempt, retry,
updated, unchanged or failed. Metadata contains the attempt number and, only
for successful outcomes, the content hash. No data or URL is attached.
Observers execute synchronously in-process, best-effort, and should return
quickly; exceptions from observers do not affect publication. No webhook
delivery, event queue, authentication, retry guarantee or network listener is
enabled automatically. Applications can use their own trusted event sink.
