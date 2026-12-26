# PostgreSQL Backups

The `postgresql` role can install [pgbackrest](https://pgbackrest.org). It enables WAL archiving, creates the stanza,
and starts the backup timers. This page describes the backups. See [01-postgresql.md](01-postgresql.md) for the role.

> [!NOTE]
> pgbackrest is off by default (`st_postgresql_pgbackrest_enabled: false`). The repmgr mode requires it.
> See [03-replication.md](03-replication.md).

## How It Works

When you enable pgbackrest, the role does these actions:

1. It installs the `pgbackrest` package.
2. It writes `/etc/pgbackrest/pgbackrest.conf` (owner `postgres`, mode `0640`).
3. It adds `archive_mode = on` and an `archive_command` to `conf.d/st.conf`. The command is
   `pgbackrest --stanza=<stanza> archive-push %p`.
4. It creates the systemd units `pgbackrest-backup@.service`, `pgbackrest-full.timer`, and `pgbackrest-diff.timer`.
5. It enables and starts the two timers.
6. In standalone mode, it creates the stanza and runs `pgbackrest check`.

The role creates the directories `/etc/pgbackrest` and `/var/lib/postgresql/pgbackrest`. The second one holds the
pgbackrest lock files.

The generated configuration sets these global options: `start-fast=y`, `delta=y`, `log-level-console=info`, and
`log-level-file=info`. It also sets `process-max`, `repo1-retention-full`, and the repository options.

## Prerequisites

| Requirement | Value |
|-------------|-------|
| Repository | An S3-compatible bucket, or a directory (`posix`) |
| Network | Access from the host to the S3 endpoint |
| Alerts (optional) | A Mattermost incoming webhook, and `curl` on the host. The role does not install `curl`. |

## Key Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `st_postgresql_pgbackrest_enabled` | Install and configure pgbackrest | `false` |
| `st_postgresql_pgbackrest_stanza` | Stanza name | **(required when enabled)** |
| `st_postgresql_pgbackrest_repo_type` | `s3` or `posix` | `"s3"` |
| `st_postgresql_pgbackrest_repo_path` | Path in the bucket (`s3`) or on the host (`posix`) | `"/pgbackrest"` |
| `st_postgresql_pgbackrest_s3_endpoint` | S3 endpoint | **(required for `s3`)** |
| `st_postgresql_pgbackrest_s3_region` | S3 region | **(required for `s3`)** |
| `st_postgresql_pgbackrest_s3_bucket` | S3 bucket | **(required for `s3`)** |
| `st_postgresql_pgbackrest_s3_accesskey` | S3 access key | **(required for `s3`)** |
| `st_postgresql_pgbackrest_s3_secretkey` | S3 secret key | **(required for `s3`)** |
| `st_postgresql_pgbackrest_s3_uri_style` | `host` or `path` | `"path"` |
| `st_postgresql_pgbackrest_s3_verify_tls` | Verify the TLS certificate of the endpoint | `true` |
| `st_postgresql_pgbackrest_retention_full` | Number of full backups to keep | `4` |
| `st_postgresql_pgbackrest_process_max` | Maximum number of processes for compression and transfer | `2` |
| `st_postgresql_pgbackrest_options` | Extra options of the `global` section, as a dict | `{}` |
| `st_postgresql_pgbackrest_full_timer` | `OnCalendar` value of the full backup timer | `"Sun 6:00:00"` |
| `st_postgresql_pgbackrest_diff_timer` | `OnCalendar` value of the differential backup timer | `"Mon..Sat 6:00:00"` |
| `st_postgresql_pgbackrest_alert_enabled` | Send an alert when a backup unit fails | `false` |
| `st_postgresql_pgbackrest_alert_mattermost_webhook` | Mattermost webhook URL | **(required for alerts)** |
| `st_postgresql_pgbackrest_config_template` | Local path of the pgbackrest configuration template | `pgbackrest.conf.j2` |

See [roles/postgresql/REFERENCE.md](../../roles/postgresql/REFERENCE.md) for the complete variable reference.

## S3 Repository

```yaml
st_postgresql_pgbackrest_enabled: true
st_postgresql_pgbackrest_stanza: "db01"
st_postgresql_pgbackrest_repo_type: "s3"
st_postgresql_pgbackrest_repo_path: "/pgbackrest"
st_postgresql_pgbackrest_s3_endpoint: "s3.example.com"
st_postgresql_pgbackrest_s3_region: "eu-west-1"
st_postgresql_pgbackrest_s3_bucket: "backups"
st_postgresql_pgbackrest_s3_accesskey: "{{ vault_s3_accesskey }}"
st_postgresql_pgbackrest_s3_secretkey: "{{ vault_s3_secretkey }}"
st_postgresql_pgbackrest_retention_full: 4
```

Most S3-compatible providers other than AWS need the URI style `path`. This is the default.
Set `st_postgresql_pgbackrest_s3_uri_style: "host"` for AWS.
Set `st_postgresql_pgbackrest_s3_verify_tls: false` only for a test endpoint with a self-signed certificate.

The role hides the output of the tasks that write the configuration, because the file holds the S3 keys.

## Posix Repository

Set `st_postgresql_pgbackrest_repo_type: "posix"` to store the backups in a directory on the host.
The role creates the directory `st_postgresql_pgbackrest_repo_path` (owner `postgres`, mode `0750`).

```yaml
st_postgresql_pgbackrest_enabled: true
st_postgresql_pgbackrest_stanza: "db01"
st_postgresql_pgbackrest_repo_type: "posix"
st_postgresql_pgbackrest_repo_path: "/srv/pgbackrest"
```

Use a directory on a separate disk or a mounted share. A backup on the same disk as the data does not protect you from
a disk failure.

In repmgr mode, a `posix` repository must be shared storage that every node mounts. A standby restores from the
backups of the primary. A local directory on each node does not work.

## Stanza

The stanza name must match `^[A-Za-z0-9._-]+$`. Each standalone server and each cluster must have its own stanza in a
repository. Do not reuse a stanza name for two servers.

- In standalone mode, the role runs `stanza-create` when the stanza does not exist. Then it runs
  `pgbackrest check`. The role skips both commands while a PostgreSQL restart is pending.
- In repmgr mode, the role does not create the stanza. The command `pgmanage init-primary` creates it, checks it,
  and runs the first full backup. See [03-replication.md](03-replication.md).

## Retention

`st_postgresql_pgbackrest_retention_full` sets `repo1-retention-full`. pgbackrest keeps this number of full backups.
After each backup, pgbackrest expires the full backups above this number, with their differential backups.
It also removes the archived WAL that is older than the oldest full backup that it keeps.

## Timers

The role creates two systemd timers. Each timer starts `pgbackrest-backup@<type>.service` as the user `postgres`.

| Timer | Backup type | Default schedule |
|-------|-------------|------------------|
| `pgbackrest-full.timer` | `full` | `Sun 6:00:00` |
| `pgbackrest-diff.timer` | `diff` | `Mon..Sat 6:00:00` |

Both timers have `Persistent=true`. After a downtime, systemd runs a missed backup at the next start.
When a timer file changes, the role restarts the timer.

## Additional Options

`st_postgresql_pgbackrest_options` adds options to the `global` section of the configuration.
The role writes a boolean value as `y` or `n`.

For example, an encrypted repository:

```yaml
st_postgresql_pgbackrest_options:
  repo1-cipher-type: "aes-256-cbc"
  repo1-cipher-pass: "{{ vault_pgbackrest_cipher_pass }}"
```

Set the cipher options before `stanza-create`. pgbackrest cannot encrypt an existing repository.
In standalone mode, set them before the first run of the role with pgbackrest. In repmgr mode, set them before you
run `pgmanage init-primary`.
Keep the cipher password in a safe place. You cannot restore an encrypted backup without it.

## Alerts

The role can send a Mattermost message when a backup unit fails.

```yaml
st_postgresql_pgbackrest_alert_enabled: true
st_postgresql_pgbackrest_alert_mattermost_webhook: "{{ vault_mattermost_webhook }}"
```

When you enable alerts, the role does these actions:

- It adds `OnFailure=pgbackrest-alert@%n.service` to the backup unit.
- It creates the unit `pgbackrest-alert@.service`.
- It creates the script `/usr/local/bin/pgbackrest-alert.sh` (owner `root`, mode `0700`).

The script posts a message with the host name, the failed unit, its result, and the last 10 lines of its journal.
The script passes the webhook to `curl` through standard input. The webhook does not show in the process list.

The validation fails when you enable alerts and the webhook is empty.
When you disable alerts, the role removes the alert unit and the script.

To ship the journal of the backup units and of the alert units to Loki, see
[Monitoring](01-postgresql.md#monitoring).

## Standalone and repmgr Behavior

The backup unit runs a check before each backup. The check asks PostgreSQL if the server is in recovery.

| Result of the check | Effect |
|---------------------|--------|
| The server is a primary | The backup runs |
| The server is a standby | The unit exits with 1. Systemd skips the run, and the alert unit does not start. |
| The connection fails | The unit exits with 255. Systemd reports a failure, and the alert unit starts. |

In standalone mode, the server is always a primary, so every timer run makes a backup.

In repmgr mode, the role installs the timers on every node. Only the primary makes backups.
After a switchover or a failover, the timers of the new primary make the backups.
You do not need to change the configuration.

## Disabled Backups

When `st_postgresql_pgbackrest_enabled` is `false`, the role removes the backup units from the host:

- It stops and disables `pgbackrest-full.timer` and `pgbackrest-diff.timer`.
- It removes the two timers, `pgbackrest-backup@.service`, `pgbackrest-alert@.service`, and
  `/usr/local/bin/pgbackrest-alert.sh`.
- The built-in template stops writing the archive settings to `st.conf`.

The role does not remove the `pgbackrest` package, `/etc/pgbackrest/pgbackrest.conf`, or the data of the repository.
The repmgr mode refuses to run when pgbackrest is disabled.

## Restore

The role does not run a restore for a standalone server. In repmgr mode, `pgmanage init-standby` restores a standby
from the repository. See [03-replication.md](03-replication.md).

For a standalone server, follow the pgbackrest documentation. This is the base procedure:

```bash
sudo -i
systemctl stop postgresql@18-main.service
sudo -u postgres pgbackrest --stanza=db01 info
sudo -u postgres pgbackrest --stanza=db01 restore
systemctl start postgresql@18-main.service
```

The option `delta=y` of the configuration lets pgbackrest restore into a data directory that is not empty.
For a point-in-time restore, add `--type=time --target="<timestamp>" --target-action=promote` to the `restore`
command.
See the [pgbackrest user guide](https://pgbackrest.org/user-guide.html).

## Troubleshooting

```bash
ssh <host>
sudo -i

# Timers
systemctl list-timers 'pgbackrest-*'
systemctl status pgbackrest-full.timer

# Backup units
systemctl status pgbackrest-backup@full.service
systemctl start pgbackrest-backup@full.service
journalctl -u pgbackrest-backup@full.service --since "3 hours ago"
journalctl -u pgbackrest-backup@diff.service --since today

# Stanza and archive
sudo -u postgres pgbackrest --stanza=db01 info
sudo -u postgres pgbackrest --stanza=db01 check

# pgbackrest log files
ls /var/log/pgbackrest
```

| Symptom | Cause and action |
|---------|------------------|
| The validation fails on `st_postgresql_pgbackrest_stanza` | The name has an invalid character. Use letters, digits, dots, dashes, and underscores. |
| The validation fails on the S3 variables | The `s3` type needs the endpoint, region, bucket, access key, and secret key. |
| The role skips `stanza-create` | A PostgreSQL restart is pending. Restart the service and run the role again. |
| A backup unit shows as skipped | The server is a standby. This is normal. |
| `pgbackrest check` fails | The archive does not work. Check the S3 variables, the clock, and the PostgreSQL log. |
| The WAL files fill the data disk | `archive_command` fails. Fix the repository. PostgreSQL keeps the WAL files until the archive works. |
| No alert arrives | Check `st_postgresql_pgbackrest_alert_enabled` and the webhook. Run `journalctl -u 'pgbackrest-alert@*'`. |
