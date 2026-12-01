# File Scanner

The `file_scanner` role deploys a
[file-scanner](https://github.com/suitenumerique/file-scanner) instance for La Suite
Territoriale. file-scanner is a REST antivirus service: callers submit a file (or a URL
to download it from) and get back a per-category verdict (`malware` via ClamAV, exav,
or both). Today its only consumer in the suite is
[Transfers](../07-transfers/01-transfers.md), which uses it to scan completed uploads
before allowing downloads.

## Container Stack

```text
file-scanner-app    (ghcr.io/suitenumerique/file-scanner)
  └── uvicorn on port 8090 (published on the host as st_file_scanner_port)
      serves the REST API: /api/v1.0/scan, /api/v1.0/scan-async, /check, /metrics
file-scanner-worker (ghcr.io/suitenumerique/file-scanner)
  └── python -m worker — dramatiq worker running async scans + webhook delivery
      metrics on port 9191 (published on the host as st_file_scanner_worker_metrics_port)
file-scanner-clamav (docker.io/clamav/clamav)   — on by default
  └── clamd on port 3310 (compose-internal only) + freshclam signature updater
file-scanner-exav   (ghcr.io/sylvinus/exav)     — off by default
  └── exav on port 3310 (compose-internal only), prebuilt database pulled over HTTPS
```

The API, the worker and the enabled engines run in a single compose unit
(`/opt/file-scanner/file-scanner`); see
[Malware engines](#malware-engines-clamav-exav-or-both) to run clamav, exav, or both.
Scans stream to the engines over the network (INSTREAM), so no scanned file travels
through a shared filesystem, and no volume is shared between containers. The dramatiq broker the API and the worker talk through
is an **external Redis** (`WORKER_BROKER_URL`), like every other Redis in this
collection — the upstream `docker-compose.yml` bundles one, this role does not.

> [!NOTE]
> Redis aside, file-scanner needs no external service: no PostgreSQL, no S3, no IdP,
> and its malware engines are bundled in the stack. The service retains no result by
> default: a verdict goes to the caller's signed webhook, and the poll store that
> would keep it stays disabled unless `WORKER_RESULT_TTL` is set. The **broker** is
> another matter — a queued job's message carries everything the scan needs,
> including the presigned source URL and, for a client-encrypted file, the AES-256
> key that decrypts it. Those messages sit in **your** Redis, whose durability
> (AOF, snapshots, replicas) is configured on that instance, not in this stack.

> [!NOTE]
> The worker is **not optional**: without it, `scan-async` requests are accepted
> (`202`) but jobs sit in the queue forever and no webhook is ever delivered. That is
> why it rides the same compose unit instead of being a separate, optionally-enabled
> component.

## Authentication

Scan requests carry a short-lived EdDSA (Ed25519) Bearer JWT, verified against the
caller's **public** key looked up by the token's `iss` claim:

- `JWT_ISSUER_KEYS` (prompted at bootstrap) lists the accepted callers as
  comma-separated `iss:base64url-pubkey` pairs, e.g.
  `transfers:<transfers-pubkey>`. Onboard a caller with
  `st-cli generate-keypairs file-scanner <env>`: it asks an issuer name per
  keypair and prints the private key to hand to that caller (shown once, never
  stored) plus the ready-to-paste `JWT_ISSUER_KEYS` value — merged with the
  unit's existing keys when it is already bootstrapped. (The upstream
  [`deploy/scripts/new-issuer.py`](https://github.com/suitenumerique/file-scanner/blob/main/deploy/scripts/new-issuer.py)
  does the same, one keypair at a time.) With no issuer keys configured, every
  request is rejected.
- `JWT_SIGNING_KEY` signs the outgoing webhooks; `st-cli bootstrap` **generates** it
  (32 random bytes, base64url — a valid Ed25519 seed) and stores it in the vault.
  Receivers verify webhooks against `/.well-known/jwks.json`, where the key is
  advertised under the `JWT_SIGNING_KID` label (default `v1`; change it when rotating
  the key). To mint one yourself — rotating the key, or running the
  [hashi_vault backend](../../cli/README.md#secret-backends), which generates nothing
  and expects the secret to pre-exist in OpenBao — use
  `st-cli generate-keypairs file-scanner <env> --signing-key`: it prints the seed and
  the public half it will advertise, and (like the caller keypairs) writes nothing
  anywhere.

## Wiring with Transfers

The `st-cli bootstrap transfers` questionnaire's optional file-scanner integration
maps onto this service as follows:

| Transfers side | file-scanner side |
|----------------|-------------------|
| `SCAN_SERVICE_URL` = `http://<file-scanner-host>:50800` | the published API port (`st_file_scanner_port`) |
| `SCAN_JWT_PRIVATE_KEY` (private half, in the transfers vault) | public half registered in `JWT_ISSUER_KEYS` |
| `SCAN_JWT_ISSUER` (default `transfers`) | the `iss` prefix of that `JWT_ISSUER_KEYS` entry |
| `SCAN_JWT_AUDIENCE` (default `file-scanner`) | `JWT_AUDIENCE` (upstream default `file-scanner`) |
| `SCAN_API_VERSION` (default `v2.0`) | the API path the submissions use — the scanner must serve that version **before** transfers is upgraded |
| `SCAN_SCANNERS` (optional) | engine names, checked against the scanner's `DEFAULT_SCANNERS` / `EXAV_HOSTS` |
| `SCAN_WEBHOOK_BASE_URL` | must be a **DNS hostname** (an IP literal is refused) reachable **from the scanner host** (webhook callback), and named in `SSRF_ALLOWED_HOSTS` when it resolves to a private address |

uvicorn serves the API over **plain HTTP** — there is no TLS in this stack, and the
`http://` above is not an oversight. Each submission carries a Bearer JWT and a
presigned S3 URL, so keep the published port on a private network. Where that network
is not trusted, terminate TLS in front of the scanner and point `SCAN_SERVICE_URL` at
the `https://` endpoint (bootstrap warns when the URL is not `https://`); the caller
validates the certificate.

Transfers submits a presigned S3 URL for the scanner to download, so the scanner host
needs outbound access to your S3 endpoint — setting `ALLOWED_URL_HOSTS` to that S3
host (asked optionally at bootstrap) restricts scan submissions to it; left blank,
any host may be submitted.

`SSRF_ALLOWED_HOSTS`, asked next, answers a different question: which hosts may
resolve to a **private** address at all. One SSRF-guarded HTTP client serves **both
legs** of an async job — the download and the webhook callback — so this list is not a
copy of the one above:

- an S3 endpoint reached over an internal network or a VPC gateway belongs here, or the
  download is refused;
- **so does the transfers host the webhook goes back to**, whenever
  `SCAN_WEBHOOK_BASE_URL` resolves to a private address. A rejected webhook host is
  permanent, not retriable: the result is dropped, and transfers waits out its
  `SCAN_WAIT_*` budget for a callback that will never come.

Both legs need a **DNS hostname**, and the allowlist cannot buy you out of that: an IP
literal is refused before the list is even consulted (`IP addresses are not allowed
(domain name required)`), because the guard rejects the literal first and only then
skips the address-range checks for an allowlisted name. So neither a
`SCAN_WEBHOOK_BASE_URL` nor an S3 endpoint written as `http://10.0.0.5:8000` can be
rescued by naming it here — give that address a name that resolves to it, internal DNS
or a hosts entry, and allowlist the name.

Bootstrap asks for this list on its own and never pre-fills it from the one above: an
SSRF bypass is typed, not accepted by pressing Enter. A replay keeps what is committed.

## Prerequisites

| Requirement | Value |
|-------------|-------|
| Platform | Debian Trixie |
| RAM | clamav: 3 GB minimum (clamd loads the full signature DB in memory, ~1.5 GB with the OS). exav: its database (~1.1 GiB of address space, ~800 MB resident) plus up to 2 GiB per worker, and an undersized host does not fail, it silently scans less. 8 GiB for exav alone at the default 4 workers, more with clamav next to it: read [Sizing](#sizing-read-the-startup-log) before enabling it |
| Disk | 2 GB for the images + the signature volumes, **plus transient scan scratch, bounded by the worker's concurrency**: the role runs 1 x 4 jobs at once (`st_file_scanner_worker_processes` / `st_file_scanner_worker_threads`, against 2 x 8 upstream). Each job holds the downloaded file (up to 2 GiB) under `/opt/file-scanner/file-scanner/downloads`, and every enabled engine spools at the same time: clamd up to `StreamMaxLength` (2200M) in its container's storage, exav up to `EXAV_MAX_TOTAL_SPILL_BYTES` (8G by default, per exav worker, for the stream and the archive members it extracts) under `/opt/file-scanner/file-scanner/exav_spill`. With four jobs in flight, the worst case is about 16 GiB with clamav alone, 40 GiB with exav alone and 48 GiB with both; ordinary traffic needs a few hundred MB. Lowering `EXAV_MAX_TOTAL_SPILL_BYTES` in `st_file_scanner_exav_env` shrinks exav's share, but an archive whose extracted members no longer fit then comes back partial. Size each location on its own: `downloads/` and `exav_spill/` are plain host directories under the application directory, so a filesystem mounted at `/opt/file-scanner/file-scanner` (or at each of them) takes both off the system disk, whereas clamd spools in the rootless podman storage of the `file-scanner` user (`~/.local/share/containers`), which neither mount covers. **That bound covers async scans only.** A synchronous `/scan` is an upload, and the API writes the whole body to a temporary file in the app container's storage before it checks anything, the caller's JWT included: `MAX_UPLOAD_SIZE` (100 MiB) rejects a bigger file only once it is written, and caps nothing during the upload. Enforce a body-size limit in front of the API, on the load balancer or reverse proxy, and make it cover chunked requests without `Content-Length` too. Within that limit, the body spools again in each engine and the API reads it whole into RAM, with no concurrency cap on the role's side |
| Network | Outbound HTTPS (signature updates + fetching the URLs to scan) |
| Redis | External Redis 7+, the dramatiq broker (`WORKER_BROKER_URL`) |
| Database / S3 / IdP | **None** |

## Variable Reference

See [roles/file_scanner/REFERENCE.md](../../roles/file_scanner/REFERENCE.md) for the
complete variable reference.

## Key Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `st_file_scanner_enabled` | Enable file-scanner (API + worker + engines) | `false` |
| `st_file_scanner_clamav_enabled` | Deploy clamav and scan with it | `true` |
| `st_file_scanner_exav_enabled` | Deploy exav and scan with it | `false` |
| `st_file_scanner_exav_db_url` | Prebuilt `.exavdb` exav pulls (required with exav) | _(empty)_ |
| `st_file_scanner_exav_workers` | exav worker count (`EXAV_WORKERS`) | worker processes x threads |
| `st_file_scanner_tag` | file-scanner docker image tag | see REFERENCE.md |
| `st_file_scanner_port` | Host port (maps to the API's uvicorn 8090) | `50800` |
| `st_file_scanner_uid` | Unix UID for the file-scanner user | `1108` |
| `st_file_scanner_env` | Environment content (API + worker) | _(empty)_ |
| `st_file_scanner_clamav_tag` | ClamAV image tag | see REFERENCE.md |
| `st_file_scanner_worker_metrics_port` | Host port of the worker metrics endpoint (empty disables it) | `127.0.0.1:50801` |
| `st_file_scanner_worker_scan_time_limit` | Wall-clock limit on one async scan job (`WORKER_SCAN_TIME_LIMIT`) | `600` |
| `st_file_scanner_rollback_enabled` | Rollback on failure | `false` |

## Network & Ports

| Variable | Default | Container port |
|----------|---------|---------------|
| `st_file_scanner_port` | `50800` | 8090 (API) |
| `st_file_scanner_worker_metrics_port` | `127.0.0.1:50801` | 9191 (worker metrics) |
| `st_file_scanner_cadvisor_port` | `127.0.0.1:50899` | 8080 (cadvisor) |

The file-scanner unit publishes the API port and the worker metrics port, the latter
bound to loopback by default: keep the `127.0.0.1:` host part when you change
`st_file_scanner_worker_metrics_port`, since a bare port publishes it on every host
interface. clamd (3310) and exav stay on the compose network. cAdvisor is a
separate unit, off by default, and its port is bound to loopback too. The broker is reached outbound, on whatever
`WORKER_BROKER_URL` points at.

## Monitoring

file-scanner exposes Prometheus metrics on two endpoints, one per process, each
scraped as its own target:

| Endpoint | Process | Covers |
|----------|---------|--------|
| `http://<host>:50800/metrics` (`st_file_scanner_port`) | API | HTTP traffic, sync scans, the ClamAV signature database clamd has loaded, queue state |
| `http://127.0.0.1:50801/metrics` (`st_file_scanner_worker_metrics_port`) | worker | async scans, downloads, webhook deliveries, dramatiq message metrics |

The full catalogue, dashboard and alert queries are in the upstream
[metrics notes](https://github.com/suitenumerique/file-scanner/blob/main/docs/metrics.md).
The worker endpoint needs file-scanner 0.5.0 or later; an older image ignores
`WORKER_METRICS_PORT`, and the async counters are then absent from every scrape.

### Upgrading from file-scanner 0.4

File-scanner 0.5.0 changes some metrics, so update the dashboards and alerts that use
them:

| 0.4 | 0.5.0 |
|-----|-------|
| `filescanner_signature_version{scanner}` | `filescanner_clamav_db_version{daemon}` |
| `filescanner_signature_outdated{scanner}` | no direct replacement: alert on the age of `filescanner_clamav_db_timestamp_seconds{daemon}`, and on `filescanner_clamav_up{daemon} == 0` |
| `filescanner_scan_duration_seconds{scanner, api_client}` | `filescanner_scan_duration_seconds{scanner, verdict, mode}`: group by caller with `filescanner_scans_total`, which keeps `api_client` |

`filescanner_scans_total` keeps its name and gains a `mode` label (`sync` or `async`).
The upstream metrics notes give the replacement alert queries.

Both endpoints require `PROMETHEUS_API_KEY` as a bearer token when it is set. Because
the API endpoint rides the published API port and the `api_client` label names the
calling services, the bootstrap questionnaire **generates a `PROMETHEUS_API_KEY` by
default** (kept in the vault — read it with `st-cli secrets` and set it as the bearer
token of both scrape jobs). Decline the confirm only when the ports are isolated at
the network layer.

Both endpoints are plain HTTP, so the bearer token travels in clear text. The API
endpoint rides `st_file_scanner_port`, which callers reach too: keep that port on a
private network, and scrape it from another host only through an encrypted path
(WireGuard, SSH tunnel) or a TLS-terminating proxy, never across an untrusted network.
The worker endpoint is published on loopback for a scraper on the host.
A remote scraper must reach it through an encrypted path (WireGuard, SSH tunnel), not
by publishing it on a public interface. Set `st_file_scanner_worker_metrics_port` to
an empty string to turn it off: the role then sets `WORKER_METRICS_PORT=0`, which
also stops the extra process that serves it.

Run [Alloy](../monitoring.md#grafana-alloy) on every file-scanner host and scrape both
endpoints there, never through the load balancer: a scrape through it reaches a
different host each time. The example
[file-scanner.config.alloy.j2](../99-examples/monitoring/file-scanner.config.alloy.j2)
scrapes the API and the worker on the host, with `vault_prometheus_api_key` (the
secret `st-cli bootstrap` gives to `PROMETHEUS_API_KEY`) as the bearer token when it is
defined, and ships the `file-scanner` user's journal to Loki. Pass it to the alloy role
as `st_alloy_config_template`, with `st_file_scanner_monitoring_prometheus_url` and
`st_file_scanner_monitoring_loki_url` set.

The worker forks `st_file_scanner_worker_processes` processes and aggregates their
samples itself (prometheus multiprocess mode, in a directory it wipes at start), so
one scrape covers them all. It exports no `process_*` / `python_*` metrics: take host
metrics from cAdvisor or a node exporter.

The worker is probed with upstream's
[`python -m health`](https://github.com/suitenumerique/file-scanner/blob/main/src/health.py),
which sends a dramatiq ping on a queue only that container consumes and waits for the
answer — the broker, the consumer, a worker thread and the result backend in one probe.
It needs podman-compose 1.5.0 or later (the podman role installs 1.6.0).

The ping is itself a task, so it reports unhealthy when every worker thread is busy on long
scans. That costs nothing at runtime, where health drives nothing, but it can hold up the
start of the unit while a backlog drains.

The upstream queue dashboard is **disabled by default** (no
`WORKER_DASHBOARD_PASSWORD` set — the route is not even mounted). It exposes
destructive queue operations and scan-job arguments; read the upstream
[dashboard warnings](https://github.com/suitenumerique/file-scanner/blob/main/docs/deployment.md#queue-dashboard)
before enabling it via the env blob.

## First deploy

On its first start the clamav container downloads the full signature database
(~300 MB) before reporting healthy, and the API/worker wait for it — allow several
minutes before the stack settles. exav downloads `st_file_scanner_exav_db_url` the same
way. The signatures persist in the `clamav_data` and `exav_data` volumes, so restarts
and redeploys are fast.

## Malware engines: clamav, exav, or both

Two engines speak the clamd protocol on 3310 inside the compose unit, and each has
its own toggle:

| Variable | Default | Deploys |
|----------|---------|---------|
| `st_file_scanner_clamav_enabled` | `true` | `file-scanner-clamav`: clamd + freshclam, which keeps its signatures fresh itself |
| `st_file_scanner_exav_enabled` | `false` | `file-scanner-exav`: [exav](https://exav.org), which reads ClamAV's signature formats with its own engine. It scans archives and files past clamd's 2 GiB ceiling, and costs less memory per database |

At least one must be enabled. The role wires the application to what it deploys, in
the compose `environment` of the API and the worker, which overrides `./env`:
`CLAMAV_HOSTS=clamav:3310` and `EXAV_HOSTS=exav:3310` for the enabled engines, and
`DEFAULT_SCANNERS` naming all of them in the `malware` category. So the three setups
are just toggles:

```yaml
# clamav only (the default)
st_file_scanner_clamav_enabled: true

# exav only: no clamav container, no clamav_data volume
st_file_scanner_clamav_enabled: false
st_file_scanner_exav_enabled: true
st_file_scanner_exav_db_url: https://static.example.org/exav.exavdb

# both on every scan
st_file_scanner_exav_enabled: true
st_file_scanner_exav_db_url: https://static.example.org/exav.exavdb
```

The API and the worker wait for every enabled engine to report healthy: the
application's `/check` answers 200 only when every engine of its default set pings
back, so a stack with an unanswering engine would not be ready anyway.

`st_file_scanner_default_scanners` overrides the derived map, for an engine deployed
but not named yet, for instance exav under evaluation next to clamav:

```yaml
st_file_scanner_exav_enabled: true
st_file_scanner_exav_db_url: https://static.example.org/exav.exavdb
st_file_scanner_default_scanners: '{"malware": ["clamav"]}'
```

`ADVISORY_SCANNERS` stays in `st_file_scanner_env`. It names engines whose detections
count but whose incomplete scans do not stop a category from being clean, for clamav
next to exav past clamav's 2 GiB ceiling.

> [!NOTE]
> Turning clamav off on a running host leaves its `clamav_data` volume behind. Once
> the redeploy has succeeded, remove it as the `file-scanner` user:
> `podman volume rm file-scanner_clamav_data`.

### exav signatures

exav ships no database and has **no updater of its own**, ClamAV's CDN only serves
`freshclam`/`cvdupdate`. The role therefore requires `st_file_scanner_exav_db_url`: the
URL of a prebuilt `.exavdb` that the daemon downloads at start, re-checks every
`EXAV_UPDATE_INTERVAL_SECS` (300 s) and swaps in live when it changes. It loads in
seconds, costing about the size of the file.

Build the file wherever your updater runs, **with the same exav version as the
daemon**. exav 0.0.3 reads database format 5 only, so a database built by 0.0.2 must be
rebuilt before the upgrade:

```bash
exav -d /var/lib/clamav --build-db exav.exavdb
```

Publish it over HTTPS behind a stable URL that answers `HEAD` with an `ETag` or
`Last-Modified` header. Basic auth as `user:pass@` works over `https://` only. See the
upstream
[Running exav](https://github.com/suitenumerique/file-scanner/blob/main/docs/deployment.md#running-exav)
guide and the exav [prebuilt database guide](https://exav.org/scanner/guides/prebuilt-database/).

The image declares its own HEALTHCHECK (`/exav --ping`), which passes only once the
database is loaded. A slow or failed download therefore shows as `unhealthy` in
`podman ps`, and as a unit that never reaches ready: the first download has to fit in
`st_file_scanner_timeout`.

> [!NOTE]
> Earlier releases could also compile clamav's signatures inside exav
> (`EXAV_SIG_DIR=/var/lib/clamav`). That path is gone: it spiked ~3.6 GB of RAM on
> every start and tied exav to a running clamav. exav no longer mounts `clamav_data`.

### exav settings

The role sets five keys in the compose `environment` of exav, which override
`st_file_scanner_exav_env`:

| Key | Value |
|-----|-------|
| `EXAV_DB_URL` | `st_file_scanner_exav_db_url` |
| `EXAV_WORKERS` | `st_file_scanner_exav_workers`: the application worker's concurrency (`st_file_scanner_worker_processes` x `st_file_scanner_worker_threads`, 4 by default) |
| `EXAV_SIG_DIR` | `/var/lib/exav`, on the `exav_data` volume |
| `EXAV_SPILL_DIR` | `/spill`, the host directory `/opt/file-scanner/file-scanner/exav_spill` |
| `EXAV_LISTEN_HEALTH` | `clamd://127.0.0.1:3311`, a listener that answers `PING` without waiting for a scan worker. The image's `/exav --ping` probes it, so a daemon whose workers are all busy on long scans is not reported unhealthy. It opens only once the database is loaded |

exav defaults to one worker per CPU core. The role matches the application worker
instead: exav is never fed more scans at once, and each worker it does not need only
divides the memory left for the others.

`st_file_scanner_exav_env` holds the rest. Empty, the template emits:

```text
EXAV_UPDATE_INTERVAL_SECS=300
EXAV_MAX_SPILL_BYTES=2200M
EXAV_MAX_SCAN_SECS=270
```

Setting it replaces those three lines, so carry them over. Any other `EXAV_*` option
goes there too, see the exav
[configuration reference](https://exav.org/scanner/reference/configuration/).

### Scan time: the job limit

The worker runs each async scan as one job, download included, within
`WORKER_SCAN_TIME_LIMIT`, which the role sets from
`st_file_scanner_worker_scan_time_limit` (600 s by default). Past it, the job is
interrupted and the caller gets a `scan_time_limit` error, without a retry:

- **during the download**, `error_kind: transient`: a slow source may be faster on
  a later submission;
- **once the file is downloaded**, `error_kind: file`: the engines take that long on
  this file, so a new submission would hit the same limit.

A job interrupted while its result was being delivered is delivered again, so a
caller can receive the same webhook twice: deduplicate on `job_id`.

The interruption cannot cut a blocking socket read short, so the budgets have to
fit inside the limit, and each engine's own scan limit has to end the scan before
its socket timeout, which turns a long scan into a `partial` verdict:

```text
DOWNLOAD_MAX_SECONDS + engine socket timeout + overhead  ≤  WORKER_SCAN_TIME_LIMIT
engine scan limit                                       <  engine socket timeout
```

The overhead is the rest of the job: decryption of a client-encrypted file, the
stream to the engines and the delivery of the result. The worker's startup warning
leaves it out, so keep a margin of your own. The defaults below leave none on the
socket timeout: 300 + 300 s fill the 600 s limit. In practice the engines' 270 s scan
limit ends a slow scan 30 s earlier, which is the margin a normal job gets; only an
engine that stops answering altogether uses the whole socket timeout, and its job
then ends as a `scan_time_limit` error instead of a `partial` verdict.

| Setting | Where | Default |
|---------|-------|---------|
| `WORKER_SCAN_TIME_LIMIT` | `st_file_scanner_worker_scan_time_limit` | 600 s |
| `DOWNLOAD_MAX_SECONDS` | `st_file_scanner_env` | 300 s |
| `CLAMAV_TIMEOUT` (clamav socket) | `st_file_scanner_env` | 300 s |
| `EXAV_TIMEOUT` (exav socket) | `st_file_scanner_env` | `CLAMAV_TIMEOUT` when unset |
| clamd `MaxScanTime` | `st_file_scanner_clamav_env` | 270 s (`270000`) |
| `EXAV_MAX_SCAN_SECS` | `st_file_scanner_exav_env` | 270 s |

The worker logs a warning at startup for each engine of the default scanners whose
budget does not fit. To give slow downloads and scans more time, raise them
together, for instance for exav alone (files past 2 GiB also need `MAX_URL_SIZE` and
exav's size limits raised, see [Sizing](#sizing-read-the-startup-log) and the disk row
of [Prerequisites](#prerequisites)):

```yaml
st_file_scanner_worker_scan_time_limit: 3600
st_file_scanner_env: |
  ...
  DOWNLOAD_MAX_SECONDS=1500
  EXAV_TIMEOUT=2000
st_file_scanner_exav_env: |
  EXAV_UPDATE_INTERVAL_SECS=300
  EXAV_MAX_SPILL_BYTES=2200M
  EXAV_MAX_SCAN_SECS=1900
```

> [!NOTE]
> These settings need file-scanner 0.6.0 or later. With 0.5.0, the limit is
> dramatiq's fixed 600 s, `EXAV_TIMEOUT` does not exist (`CLAMAV_TIMEOUT` is the exav
> socket timeout), and a job past the limit is retried twice, then dropped with no
> verdict.

### Sizing: read the startup log

exav reads the host's RAM once at startup and splits it. It keeps a third for the
system, then gives each worker an equal share of the rest, minus the database:

```text
per-worker memory = (RAM x 2/3 - database) / EXAV_WORKERS, capped at 2 GiB (EXAV_MAX_PROCESS_BYTES)
```

Workers share the database copy-on-write. With exav 0.0.3, the full ClamAV set takes
about 1.1 GiB of address space, ~800 MB resident. exav derives its in-scan limits
from that budget (largest object held whole, extraction total, block cache).

It does not fail when the host cannot back the 2 GiB default. It **silently lowers the
budget** and says so once, at startup:

```text
exav: per-job memory 2048 MiB x 4 workers exceeds what this host can back;
      using 1092 MiB per job (RAM minus the 1094 MiB shared database)
```

A lowered budget is not a crash, it is a smaller scan: a file whose extraction
exceeds it comes back with a limit reported, `partial` here and "not scanned" in
Transfers, instead of being examined.

With exav alone and 4 workers, the defaults:

| Host RAM | Per-worker budget | |
|----------|-------------------|---|
| 4 GiB | ~400 MiB | too small for large archives: lower `st_file_scanner_exav_workers` to 2 (~818 MiB each, the upstream 4 GiB example) |
| 8 GiB | ~1.1 GiB | fine for ordinary traffic |
| 16 GiB | 2 GiB (the cap) | full budget |

**With clamav on the same host, exav cannot see clamd's ~1.5 GB**: it reads the
machine's RAM, not what is free. Take that off the host RAM in the table above, or
turn clamav off. Check `podman logs file-scanner-exav` after the first start, and if
the budget is lower than you need:

- **give the VM more RAM**, the honest fix for scanning large files;
- **lower `st_file_scanner_exav_workers`** so each remaining worker gets a real budget,
  at the cost of concurrency. Scans are queued asynchronously, so this is often the
  right trade;
- **set `EXAV_MAX_PROCESS_BYTES`** in `st_file_scanner_exav_env` to what the host can
  back, which silences the warning without changing what actually happens.

A reload of a changed database holds two copies until in-flight scans finish, so keep
the database size in hand beyond the budget above.

## clamd size limits

clamd enforces its own size caps, independent of the scanner's `MAX_URL_SIZE`
(2 GiB by default), and its stock defaults are far below it (`StreamMaxLength`
100M, `MaxFileSize` 100M, `MaxScanSize` 400M). Left alone, a file above
`StreamMaxLength` dies mid-INSTREAM on every retry, and a file above
`MaxFileSize`/`MaxScanSize` is **skipped and reported clean without being
scanned**. The role therefore ships `st_file_scanner_clamav_env` with all three
raised to `2200M` (matching upstream's compose); the clamav image applies each
`CLAMD_CONF_<Option>=<value>` line to `clamd.conf` at startup (same for
`FRESHCLAM_CONF_<Option>`), so any clamd/freshclam option can be tuned through
this blob in `vars.yml`:

```yaml
st_file_scanner_clamav_env: |
  CLAMD_CONF_StreamMaxLength=2200M
  CLAMD_CONF_MaxFileSize=2200M
  CLAMD_CONF_MaxScanSize=2200M
  CLAMD_CONF_MaxScanTime=270000
  CLAMD_CONF_AlertExceedsMax=yes
  FRESHCLAM_CONF_Checks=24
```

`st_file_scanner_clamav_env` is empty by default, and the template then emits exactly
the five lines above — so an empty value means "the built-in tuning", not "an empty env
file". Setting the variable **replaces** all of it, so carry over what you still want:
`AlertExceedsMax` especially, without which clamd answers OK on a scan it could not
finish and the file is reported clean without having been examined.

Note: clamd spools each INSTREAM to its temporary directory before scanning, so
the clamav container needs free disk to match the limit. If you lower the
scanner's `MAX_URL_SIZE`, the clamd caps only need to clear that value.

## Upgrades & rollback

There is no database and no migration step: upgrading is bumping
`st_file_scanner_tag` and redeploying. `st_file_scanner_rollback_enabled` (default
`false`) restores the previous compose/env directory and restarts the unit on a
failed deploy.

## Troubleshooting

```bash
ssh <host>
sudo -iu file-scanner

# Service lifecycle
systemctl --user status file-scanner.service
systemctl --user restart file-scanner.service

# Logs
journalctl --user -u file-scanner.service -f

# Containers (clamav takes a while to turn healthy on first start)
podman-compose -f /opt/file-scanner/file-scanner/compose.yaml ps

# exav's memory budget, as it computed it at startup
podman logs file-scanner-exav 2>&1 | grep -E 'per-job|budget'

# Liveness (no auth required)
curl http://localhost:50800/check

# Scan scratch — empty at rest; a killed worker can leave a partial download
ls -l /opt/file-scanner/file-scanner/downloads /opt/file-scanner/file-scanner/exav_spill
rm -f /opt/file-scanner/file-scanner/downloads/*   # with the unit stopped
```
