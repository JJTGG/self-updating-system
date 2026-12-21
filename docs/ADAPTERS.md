# Source adapters and integrity diagnostics

The engine has no mandatory runtime dependencies. CSVSource exposes UTF-8
CSV as an object containing a rows array. Header names must be unique and
nonblank; rows must have the same length as the header. Values are strings
and are not implicitly converted. Input bytes and row count are bounded.
ProjectedSource selects explicit top-level keys from any object source
before validation and publication; it is not a substitute for reviewing
nested or sensitive data.

```python
from selfupdate import CSVSource, Engine, FileState, object_fields
engine = Engine(CSVSource("records.csv"), object_fields({"rows":"array"}), FileState("state"))
print(engine.run())
```

For CLI CSV use, configure fields as {"rows":"array"} in a separate engine
configuration, then invoke python -m selfupdate --config csv-config.json
--csv records.csv --state-dir state on one line.

To inspect a previously generated state directory without fetching or writing:
```sh
python -m selfupdate --inspect --state-dir data
```

The report validates JSON, verifies that snapshot filenames match SHA-256
content hashes, and checks that latest.json has a corresponding snapshot.
Healthy and empty reports exit 0; degraded reports or inspection errors
exit 1. Inspect while writers are idle or externally serialized. This
is an integrity check, not cryptographic provenance, schema validation,
authorization, or a substitute for backups. It never repairs files.
