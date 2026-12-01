<!-- BEGIN_ANSIBLE_DOCS -->
# Ansible Role: suitenumerique.st.file_scanner
Version: 0.7.2
This role deploys the file-scanner antivirus service for La Suite Territoriale applications on a rootless podman base on Debian systems.

Tags: suiteterritoriale, system

## Requirements

| Platform | Versions |
| -------- | -------- |
| Debian | trixie |

## Role Arguments

### Entrypoint: main

Installs and configures the file-scanner service from La Suite Territoriale on Debian systems.

|Option|Description|Type|Required|Default|
|---|---|---|---|---|
| st_file_scanner_uid | UID of the `file-scanner` user, used for the podman role. | int | no | `1108` |
| st_file_scanner_gid | GID of the `file-scanner` group, used for the podman role. | int | no | `{{ st_file_scanner_uid }}` |
| st_file_scanner_registries | Optional private container registries to login the `file-scanner` user onto. | list of `dict` | no |  |
| st_file_scanner_enabled | Triggers the installation of the file-scanner application. | bool | no | `False` |
| st_file_scanner_image | Image repository for file-scanner (one image runs both the web API and the worker). | str | no | `ghcr.io/suitenumerique/file-scanner` |
| st_file_scanner_tag | Tag of the file-scanner docker image to deploy. | str | no | `0.6.0` |
| st_file_scanner_clamav_enabled | Deploys the clamav daemon and names it in the application's default scanners. Set it to `false` to scan with exav alone (`st_file_scanner_exav_enabled`): the clamav container, its env file and its `clamav_data` volume are then left out of the stack. At least one of the two engines must be enabled. | bool | no | `True` |
| st_file_scanner_clamav_image | Image repository for the bundled ClamAV daemon. | str | no | `docker.io/clamav/clamav` |
| st_file_scanner_clamav_tag | Tag of the ClamAV docker image to deploy. | str | no | `1.5.5` |
| st_file_scanner_dir | Remote path to the base directory for the file-scanner app. | str | no | `/opt/file-scanner/file-scanner` |
| st_file_scanner_port | The host published port for the file-scanner API (maps to the container's uvicorn port 8090). | str | no | `50800` |
| st_file_scanner_rollback_enabled | Whether or not to trigger the rollback tasks if the file-scanner deployment fails. | bool | no | `False` |
| st_file_scanner_compose_template | Local path to the custom template to use for file-scanner compose file. | str | no | `file_scanner/compose.yaml.j2` |
| st_file_scanner_env_template | Local path to the custom template to use for file-scanner env file. | str | no | `file_scanner/env.j2` |
| st_file_scanner_env | Content of the default env_template, not used if st_file_scanner_env_template is defined. Some keys are not yours to set here, because the compose template sets them and they take precedence. On the API and the worker: `DEFAULT_SCANNERS` comes from `st_file_scanner_default_scanners`, and `CLAMAV_HOSTS` / `EXAV_HOSTS` point at the engines the role deploys. On the worker only: `WORKER_PROCESSES` and `WORKER_THREADS` come from `st_file_scanner_worker_processes` / `st_file_scanner_worker_threads`, `WORKER_METRICS_PORT` from `st_file_scanner_worker_metrics_port`, `WORKER_SCAN_TIME_LIMIT` from `st_file_scanner_worker_scan_time_limit`, and `DOWNLOAD_DIR` points at a host directory under the application directory, since the API creates that path at import time and has no mount for it. `ADVISORY_SCANNERS` stays yours. | str | no |  |
| st_file_scanner_worker_processes | Number of dramatiq worker processes (``WORKER_PROCESSES``). Together with `st_file_scanner_worker_threads` it is the only cap on how many scans run at once, and therefore on the transient disk the stack needs: each in-flight job holds a full copy of the submitted file under the application directory's `downloads/` (up to `MAX_URL_SIZE`, 2 GiB) while every enabled malware engine spools at the same time: clamd up to `StreamMaxLength` (2200M) in its container's storage, exav up to `EXAV_MAX_TOTAL_SPILL_BYTES` (8G by default, per exav worker, for the stream and the archive members it extracts) under the application directory's `exav_spill/`. The default of 1 x 4 bounds the worst case of these worker jobs at about 16 GiB with clamav alone, 40 GiB with exav alone and 48 GiB with both, against 2 x 8 upstream; raise it once the host has the disk for it, or lower `EXAV_MAX_TOTAL_SPILL_BYTES` in `st_file_scanner_exav_env`. Synchronous `/scan` request bodies are outside this bound: the API writes each one to disk before any check, so enforce a body-size limit in front of it, on the load balancer or reverse proxy, that also covers chunked requests without `Content-Length` (see the role's Prerequisites in docs/08-file-scanner). Set in the compose `environment` of the worker, so it overrides a `WORKER_PROCESSES` line in `st_file_scanner_env`. | int | no | `1` |
| st_file_scanner_worker_threads | Threads per dramatiq worker process (``WORKER_THREADS``). See `st_file_scanner_worker_processes` for the disk budget the product of the two implies. | int | no | `4` |
| st_file_scanner_worker_metrics_port | The host published port of the worker metrics endpoint (container port 9191, `WORKER_METRICS_PORT`), for a scraper on the host such as Alloy. Use the form `ip:port` and keep the `127.0.0.1:` host part: the default binds to localhost only, and a bare port publishes the endpoint on every host interface. The worker serves there what the API `/metrics` cannot see: async scans, downloads, webhook deliveries and dramatiq message metrics, behind `PROMETHEUS_API_KEY` like the API endpoint: when the key is set, both require it as a bearer token, and when it is unset, both are open. An empty string disables the endpoint (`WORKER_METRICS_PORT=0`). Set in the compose `environment` of the worker, so it overrides a `WORKER_METRICS_PORT` line in `st_file_scanner_env`. Needs file-scanner 0.5.0 or later; an older image ignores it. | str | no | `127.0.0.1:50801` |
| st_file_scanner_worker_scan_time_limit | Wall-clock limit (s) on one async scan job (`WORKER_SCAN_TIME_LIMIT`): download, decryption and every engine together. Past it, the worker interrupts the job and the caller gets a `scan_time_limit` error, `transient` during the download and `file` once the file is downloaded, without a retry. The budgets must fit inside it: `DOWNLOAD_MAX_SECONDS` plus the slowest engine's socket timeout (`CLAMAV_TIMEOUT`, `EXAV_TIMEOUT`) at most this limit, and each engine's own scan limit (clamd's `MaxScanTime`, `EXAV_MAX_SCAN_SECS`) below its timeout, so that a long scan comes back partial. The defaults fit 600 s: 300 s of download, 300 s of socket timeout, 270 s of scan. The worker logs a warning at startup for each engine that does not fit. Set in the compose `environment` of the worker, so it overrides a `WORKER_SCAN_TIME_LIMIT` line in `st_file_scanner_env`. Needs file-scanner 0.6.0 or later: before it, the limit is dramatiq's fixed 600 s, and a job past it is retried twice and dropped with no verdict. | int | no | `600` |
| st_file_scanner_clamav_env_template | Local path to the custom template to use for the clamav env file. | str | no | `file_scanner/clamav_env.j2` |
| st_file_scanner_clamav_env | Content of the default clamav_env_template, not used if st_file_scanner_clamav_env_template is defined. The clamav image applies `CLAMD_CONF_<Option>=<value>` and `FRESHCLAM_CONF_<Option>=<value>` lines to clamd.conf / freshclam.conf at startup. **Empty means the built-in tuning the template falls back to** (it is not an empty env file): `StreamMaxLength`, `MaxFileSize` and `MaxScanSize` at 2200M, above the scanner's 2 GiB MAX_URL_SIZE — below StreamMaxLength a too-big file dies mid-INSTREAM, and below MaxFileSize/MaxScanSize it is skipped and reported CLEAN unscanned — plus `MaxScanTime=270000`, below the default `CLAMAV_TIMEOUT` of 300 s (see `st_file_scanner_worker_scan_time_limit`), and `AlertExceedsMax=yes`, without which clamd answers OK on a scan it could not finish. Setting this variable REPLACES all of it, so carry over what you still want. clamd spools each INSTREAM to its temporary directory, so the clamav container needs that much free disk per concurrent scan. Cap that with the worker's concurrency (`st_file_scanner_worker_processes` x `st_file_scanner_worker_threads`), which is what clamd is actually fed; `CLAMD_CONF_MaxThreads` is a ceiling on top and lowering it to the worker's concurrency leaves no thread for the `clamdscan --ping` healthcheck under load. | str | no |  |
| st_file_scanner_default_scanners | The application's `DEFAULT_SCANNERS`, a JSON map of each category to the engines composing it. **Empty means every enabled engine in the `malware` category**: `{"malware": ["clamav"]}`, `{"malware": ["exav"]}` or `{"malware": ["clamav", "exav"]}` depending on `st_file_scanner_clamav_enabled` / `st_file_scanner_exav_enabled`. Set it to deploy an engine without naming it yet, for instance exav under evaluation next to clamav (`{"malware": ["clamav"]}`): the application's `/check` fails while an engine it names does not answer. Only name engines the role deploys. Set in the compose `environment` of the API and the worker, so it overrides a `DEFAULT_SCANNERS` line in `st_file_scanner_env`. | str | no |  |
| st_file_scanner_exav_enabled | Deploys exav, a malware engine reading ClamAV's signature formats over the clamd protocol, either next to clamav or instead of it (`st_file_scanner_clamav_enabled: false`). Requires `st_file_scanner_exav_db_url`. The role points the application's `EXAV_HOSTS` at it and names it in the default scanners (see `st_file_scanner_default_scanners`). | bool | no | `False` |
| st_file_scanner_exav_image | Image repository for the exav daemon (distroless, runs as uid 65532, speaks the clamd protocol on 3310). | str | no | `ghcr.io/sylvinus/exav` |
| st_file_scanner_exav_tag | Tag of the exav docker image to deploy. | str | no | `0.0.3` |
| st_file_scanner_exav_db_url | URL of the prebuilt `.exavdb` that exav pulls, re-checks every `EXAV_UPDATE_INTERVAL_SECS` and hot-reloads when it changes. **Required when exav is enabled**: exav ships no signature database and has no updater of its own. Build the file with the same exav version as the daemon (`exav -d /var/lib/clamav --build-db exav.exavdb`; exav 0.0.3 reads format 5 only, so a database built by 0.0.2 must be rebuilt) and publish it over HTTPS with an `ETag` or `Last-Modified` header. Basic auth as `user:pass@` works over `https://` only. Set in the compose `environment` of exav, so it overrides an `EXAV_DB_URL` line in `st_file_scanner_exav_env`. | str | no |  |
| st_file_scanner_exav_workers | Number of exav worker processes (`EXAV_WORKERS`), each scanning one file at a time. Defaults to the application worker's concurrency (`st_file_scanner_worker_processes` x `st_file_scanner_worker_threads`), the most scans exav is ever fed at once, instead of exav's own default of one per CPU core. Each worker gets `(RAM x 2/3 - database) / workers` of memory, capped at 2 GiB (`EXAV_MAX_PROCESS_BYTES`): exav lowers the budget at startup when the host cannot back it, and logs that it did. Set in the compose `environment` of exav, so it overrides an `EXAV_WORKERS` line in `st_file_scanner_exav_env`. | int | no | `{{ st_file_scanner_worker_processes * st_file_scanner_worker_threads }}` |
| st_file_scanner_exav_env_template | Local path to the custom template to use for the exav env file. | str | no | `file_scanner/exav_env.j2` |
| st_file_scanner_exav_env | Content of the default exav_env_template. **Empty means the built-in defaults the template falls back to** (`EXAV_UPDATE_INTERVAL_SECS=300`, `EXAV_MAX_SPILL_BYTES=2200M`, `EXAV_MAX_SCAN_SECS=270`); setting it REPLACES them, so carry over what you still want. The spill limit sits above the application's MAX_URL_SIZE, like clamd's StreamMaxLength. The scan limit stays below the application's exav socket timeout, `EXAV_TIMEOUT` (`CLAMAV_TIMEOUT` when unset, 300 s by default), so a long scan comes back partial instead of timing out; to give scans more time, raise both together with `st_file_scanner_worker_scan_time_limit` (see there for the budget). Any `EXAV_*` option goes here, e.g. `EXAV_MAX_PROCESS_BYTES`. Five keys are not yours to set here, because the compose template sets them on exav and they take precedence: `EXAV_DB_URL` from `st_file_scanner_exav_db_url`, `EXAV_WORKERS` from `st_file_scanner_exav_workers`, `EXAV_SIG_DIR` on the `exav_data` volume, `EXAV_SPILL_DIR` on the application directory's `exav_spill/`, and `EXAV_LISTEN_HEALTH` on `clamd://127.0.0.1:3311`, which the image's `/exav --ping` probes so that busy scan workers do not make the container unhealthy. | str | no |  |
| st_file_scanner_timeout | Seconds the systemd unit waits for every container of the stack to report healthy. The first clamav start downloads the signature database; the first exav start downloads `st_file_scanner_exav_db_url`. | int | no | `300` |
| st_file_scanner_cadvisor_enabled | Triggers the installation of the cadvisor container, a Prometheus-compliant containers monitoring tool. | bool | no | `False` |
| st_file_scanner_cadvisor_image | Image repository for the cadvisor container. | str | no | `ghcr.io/google/cadvisor` |
| st_file_scanner_cadvisor_tag | Tag of the cadvisor docker image to deploy. | str | no | `v0.61.1` |
| st_file_scanner_cadvisor_port | The host published port of the cadvisor container. | str | no | `127.0.0.1:50899` |

## Dependencies

None.

## Example Playbook

```yaml
- hosts: all
  tasks:
    - name: Importing role: suitenumerique.st.file_scanner
      ansible.builtin.import_role:
        name: suitenumerique.st.file_scanner
      vars:
```

## License

MIT

## Author and Project Information

La Suite territoriale @ Agence Nationale de la Cohésion des Territoires

Issues: [tracker](https://github.com/suiteterritoriale/ansible/issues)
<!-- END_ANSIBLE_DOCS -->
