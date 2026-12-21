# Architecture and operations

## Boundaries

The SDK accepts a source adapter, validator and filesystem state backend.
The CLI is an orchestration adapter; GitHub Actions is one integration, not
a core dependency. An application may implement its own source using fetch()
and its own validation function. FileState is deliberately single-writer;
GitHub workflow concurrency serializes scheduled updates. For independent
processes, implement external locking or separate state directories. Do not
share a state directory across uncoordinated writers.

Source errors expose stable codes rather than raw exception messages or URLs.
Retries (1–5 attempts, default 3) occur only for explicitly classified
transient errors. No retry occurs for data-validation errors. Socket timeouts
are not a global HTTP wall-clock deadline; GitHub jobs also have time limits.
HTTP reads are bounded; canonical output is bounded for custom adapters too.

Snapshots are content-addressed and written before atomic replacement of
latest.json. A crash between those two writes can leave an unused snapshot but
does not expose a partially written latest file. Retention is best-effort after
publication. Restoration verifies the snapshot digest and schema. This does
not guarantee durability across machine or storage failure; back up state
externally if needed.

## Recovery runbook

1. Check the scheduled run's sanitized error code and Actions step status.
2. For configuration errors, verify repository variable or secret scope,
   endpoint authorization and schema. Do not print secret values.
3. For transient failures, allow the bounded retry policy to run. After exhaustion,
   inspect provider status or limits.
4. For validation failures, inspect a redacted sample locally and update
   the schema only with maintainer review.
5. To restore, choose a known snapshot SHA-256 and run the CLI restore command
   while scheduled writers are stopped or externally coordinated.
6. To verify engine changes, run unittest plus the two fixture executions.
   Open a reviewed PR for code changes; no automation modifies source code.

## Release gates

Local tests and CI must pass; verify a real operator-selected source manually,
then observe successful scheduled runs. Verify Pages separately only when
enabled. Historical duplicate issues should be reviewed and closed separately
rather than silently bulk-modified.

## Limitations

No distributed state backend, external webhooks, JSON Schema implementation,
authenticated HTTP source adapter, autonomous repair PR generator, or guaranteed
schedule SLA. Legacy app modules are retained for existing imports; the new
app.run_once entry point uses the new CLI, not the legacy configuration.
