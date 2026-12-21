"""Compatibility entry point. New consumers should invoke python -m selfupdate."""
from selfupdate.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
