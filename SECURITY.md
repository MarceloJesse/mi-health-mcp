# Security boundaries

This is an unofficial Xiaomi client. Its cloud credential (`passToken`) is an
account credential, not a narrowly scoped, read-only health API token. Treat it
as a password. The application's read-only interface does not reduce the
underlying account credential's privileges.

## Outbound traffic

`mi_health/security.py` owns an exact HTTPS hostname allowlist. The Xiaomi
HTTP clients validate every outgoing request, including URLs returned by login
and QR responses. HTTP, unexpected ports, credentials in URLs, fragments,
lookalike hosts and unsupported region names are rejected. Redirect following
is disabled. Proxy settings from the environment are not used. TLS certificate
verification remains enabled.

Changing the allowlist requires reviewing a source-code change. Do not add
wildcards to work around a login error. This is an application-level boundary,
not an operating-system firewall: a compromised dependency or later code using
a different networking library is outside that boundary.

There is no telemetry/exporter initialization in the reviewed application code.
Package installation and vulnerability checks access package/advisory services;
these are separate from the application's Xiaomi runtime traffic. MCP clients
can send query results to their model provider, and user-configured report
uploads can send health data to a storage provider. Those exports are outside
this repository's Xiaomi HTTP client.

## Local deployment

- Bind to loopback by default. Do not expose the API directly to the Internet.
- REST and MCP require API keys. Each MCP read tool checks the `read` scope;
  synchronization requires `sync`. Keep keys narrowly scoped and revoke unused keys.
- Host validation also covers REST/admin routes. Admin state-changing operations
  require a CSRF token, including QR polling and logout.
- Credentials are encrypted in SQLite with Fernet. Protect the master key
  separately: anyone who can read both the database and key can decrypt it.
- SQLite files are created with owner-only permissions on POSIX. Protect the
  whole data directory and exported reports, including WAL/SHM files and backups.
- The CLI suppresses HTTP client INFO logs because login URLs contain tickets.
  Error diagnostics omit upstream URLs and bodies. Old logs from earlier versions
  may still contain sensitive authentication URLs. Review retention locally;
  do not upload logs without redaction. Embedding applications must configure
  their own HTTP logging appropriately.

## Reproducible setup and publication

Use `uv sync --locked --extra dev` with the checked-in `uv.lock` for a pinned
dependency resolution. A lockfile is not a guarantee that dependencies are safe;
repeat vulnerability and source checks when updating it. Container image tags
and external CI actions also require separate supply-chain review.

Never commit credentials, environment files, personal configuration, databases,
CSV exports, logs or real health samples. `.gitignore` reduces accidental additions
but does not protect already tracked files or Git history. Review `git diff` and
the staged file list before publishing. Tests must use synthetic data only.
Preserve the upstream MIT license and attribution when publishing a derivative.

Security regression tests cover outbound URL/region restrictions, login-returned
URLs, authorization scopes, Host validation, credential representations and local
database permissions. No test suite establishes absence of all security defects.
