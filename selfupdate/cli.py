import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from .engine import Engine
from .sources import FileSource, HTTPSource
from .validation import object_fields
from .state import FileState
from .errors import UpdateError
from .adapters import CSVSource
from .inspection import inspect_state

def main(argv=None):
    p = argparse.ArgumentParser(description="Validate, update, and recover JSON state")
    p.add_argument("--config", default="config/engine.json")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--file", help="Explicit local JSON source")
    mode.add_argument("--csv", help="Local CSV source; validates an object with rows array")
    mode.add_argument("--restore", metavar="SHA256")
    mode.add_argument("--inspect", action="store_true", help="Read-only state integrity check")
    p.add_argument("--state-dir")
    args = p.parse_args(argv)
    try:
        cfg = json.loads(Path(args.config).read_text())
        validator = object_fields(cfg["fields"])
        state = FileState(args.state_dir or cfg["state_dir"], cfg["retention"])
        limit = cfg["max_bytes"]
        timeout = cfg["timeout_seconds"]
        if type(limit) is not int or not 1 <= limit <= 50_000_000 or type(timeout) is not int or not 1 <= timeout <= 60:
            raise UpdateError("invalid_limits")
        if args.inspect:
            report = inspect_state(state.root, max_bytes=limit)
            print(json.dumps(asdict(report)))
            return 1 if report.status == "degraded" else 0
        if args.restore:
            print(json.dumps({"status": "restored" if state.restore(args.restore, validator) else "unchanged"}))
            return 0
        if args.csv:
            source = CSVSource(args.csv, max_bytes=limit)
        elif args.file:
            source = FileSource(args.file, limit)
        else:
            url = os.environ.get("DATA_SOURCE_URL", "")
            if not url:
                raise UpdateError("source_not_configured")
            source = HTTPSource(url, timeout, limit)
        result = Engine(source, validator, state, cfg["attempts"], max_bytes=limit).run()
        print(json.dumps(asdict(result)))
        return 0
    except UpdateError as exc:
        print(json.dumps({"status": "failed", "code": exc.code}), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError):
        print('{"status":"failed","code":"invalid_configuration"}', file=sys.stderr)
        return 1
    except Exception:
        print('{"status":"failed","code":"unexpected_error"}', file=sys.stderr)
        return 1
