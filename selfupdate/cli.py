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

def main(argv=None):
    p = argparse.ArgumentParser(description="Validate, update, and recover JSON state")
    p.add_argument("--config", default="config/engine.json")
    p.add_argument("--file", help="Explicit local source; suitable for fixtures")
    p.add_argument("--state-dir")
    p.add_argument("--restore", metavar="SHA256")
    args = p.parse_args(argv)
    try:
        cfg = json.loads(Path(args.config).read_text())
        validator = object_fields(cfg["fields"])
        state = FileState(args.state_dir or cfg["state_dir"], cfg["retention"])
        limit = cfg["max_bytes"]
        timeout = cfg["timeout_seconds"]
        if type(limit) is not int or not 1 <= limit <= 50_000_000 or type(timeout) is not int or not 1 <= timeout <= 60:
            raise UpdateError("invalid_limits")
        if args.restore:
            print(json.dumps({"status": "restored" if state.restore(args.restore, validator) else "unchanged"}))
            return 0
        if args.file:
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
