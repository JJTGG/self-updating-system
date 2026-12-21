# Self-Updating System

A reusable, deterministic JSON update and recovery engine. It runs locally or in
automation without requiring an AI provider, a paid API, or any third-party
runtime dependency. This is a development release (0.2.0), not a production SLA.

## Start here

Python 3.10+:

```sh
python -m unittest discover -s tests -v
python -m selfupdate --file examples/repository.json --state-dir .demo
python -m selfupdate --file examples/repository.json --state-dir .demo
```

The first command validates the engine; the two updates report `updated` and
`unchanged`. Local source data is a fixture, never a fallback for a failed live
source. Optionally install the SDK with `pip install .`.

## Configure a live JSON source

Edit `config/engine.json` for field types, timeout, response-byte cap, retry
budget, retention and output location. The default schema expects GitHub-style
repository metadata. The old `config/system.json` is retained as historical
configuration and is not read by the new engine.

```sh
export DATA_SOURCE_URL=https://api.github.com/repos/github/docs
python -m selfupdate
```

The repository scheduler defaults explicitly to this public demo endpoint.
Set repository variable `DATA_SOURCE_MODE=disabled` to pause fetching, or
`DATA_SOURCE_MODE=custom-public` to opt into a different public source via
repository variable `DATA_SOURCE_URL` (or a secret of the same name for URL
confidentiality). A secret overrides a variable only in custom-public mode.
**Only configure data authorized for public publication**: the workflow commits the
validated payload to this public repository. Never embed a credential in
payloads, URLs or examples; this release does not implement credential-bearing
HTTP source adapters. Source URLs are trusted operator configuration, not
user-submitted input; HTTPS only, no redirects. A hosted multi-tenant deployment
needs network-level egress allowlisting and tenant isolation.

In disabled mode or custom-public mode with no source configured, the scheduler
reports that fetching is inactive. The standalone CLI requires an explicit source
and returns a sanitized configuration failure without one. No fabricated data is
written and no incident is opened merely because a source is absent.
Schedules can be changed only in `.github/workflows/update.yml`.

## SDK

```python
from selfupdate import Engine, FileSource, FileState, object_fields

engine = Engine(
    FileSource("examples/repository.json"),
    object_fields({"full_name": "string", "html_url": "string"}),
    FileState(".demo", retention=20),
)
print(engine.run())
```

Implement `Source.fetch()` for a custom adapter and a validator callable that
raises `UpdateError`. See [architecture and operations](docs/ENGINE.md).

## Recovery and integrations

- Transient source errors are retried within a fixed attempt budget.
- Invalid payloads and exhausted retries preserve the last known good data.
- Canonical hashes identify changes; identical data causes no write or commit.
- Atomic latest publication and immutable content-addressed snapshots permit
  operator-triggered restoration:
  `python -m selfupdate --restore SHA256`.
- Scheduled workflow maintains one active bot incident and resolves it following
  a successful configured run.
- The recovery diagnostics workflow is manually triggered, read-only, and
  never creates code commits or repair PRs. AI-assisted patch generation is
  deliberately deferred.
- Optional Pages publication: configure GitHub Pages to use Actions and set
  repository variable `ENABLE_PAGES=true`. Only latest validated JSON is deployed.

The scheduler is best-effort; uptime, external HTTP behavior, and GitHub
configuration are outside the engine's control.
