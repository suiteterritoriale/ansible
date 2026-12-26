# PostgreSQL

The `postgresql` role installs and configures PostgreSQL on Debian hosts. It uses the packages of the PGDG
repository. The role manages one standalone server or one repmgr cluster. It can set up backups with pgbackrest.

The role runs as a **system role**. It does not use the `podman` role and it does not use rootless containers.
PostgreSQL runs as the Debian `postgresql@<version>-main` systemd service.

> [!NOTE]
> No application role imports the `postgresql` role. Use it, replace it, or skip it, as your database strategy needs.
> The application roles connect to the database with the variables of their env file.
> `st-cli` does not manage this role. Use Ansible to run it.

## Pages

| Page | Description |
|------|-------------|
| **01-postgresql.md** | Installation, settings, users, databases, tags (this page) |
| [02-backups.md](02-backups.md) | pgbackrest backups, WAL archiving, timers, alerts |
| [03-replication.md](03-replication.md) | repmgr cluster, `pgmanage`, failover, SSH, client connections |

## How It Works

The role runs these phases in order. Each phase has a tag. See [Tags](#tags).

1. **Validate.** The role checks the variables before it changes the host.
2. **Install.** The role adds the PGDG apt repository. It installs `postgresql-<version>`, `python3-psycopg2`,
   `locales`, and `acl`. It installs `pgbackrest` when backups are enabled. In repmgr mode, it also installs
   `postgresql-<version>-repmgr`, `sudo`, `openssh-server`, and `openssh-client`.
3. **Configure.** The role writes the settings file and the `pg_hba` rules.
4. **Services.** The role starts and enables the service. It restarts PostgreSQL when a setting needs a restart.
5. **Primary detection.** The role determines if the host is the primary server. Only the primary runs the database
   changes.
6. **pgbackrest.** The role configures backups, or removes the backup units when backups are disabled.
7. **repmgr.** In repmgr mode, the role configures the cluster tools.
8. **Provisioning.** The role creates the users, the databases, the extensions, and the privileges.

### PGDG repository

The role adds the PGDG repository as a `deb822` source named `postgresql`:

- The URI is `https://apt.postgresql.org/pub/repos/apt`.
- The suite is `<distribution_release>-pgdg`, for example `trixie-pgdg`.
- The signing key comes from `https://www.postgresql.org/media/keys/ACCC4CF8.asc`.

The host must reach these two URLs when the role runs.

### Debian cluster

The role manages the Debian cluster `main` of the selected major version. It uses these paths:

| Item | Path |
|------|------|
| Cluster configuration directory | `/etc/postgresql/<version>/main/` |
| Configuration file of the role | `/etc/postgresql/<version>/main/conf.d/st.conf` |
| `pg_hba` file | `/etc/postgresql/<version>/main/pg_hba.conf` |
| Data directory | `/var/lib/postgresql/<version>/main` |
| Systemd unit | `postgresql@<version>-main.service` |

The role never edits `postgresql.conf`. It writes only `conf.d/st.conf`, which the Debian `postgresql.conf` includes.
The file has the owner `postgres` and the mode `0640`.

### Restart control

Some PostgreSQL settings need a restart. After the service starts, the role reads `pending_restart` in `pg_settings`.
The role also compares the running port with `st_postgresql_port`.

- When `st_postgresql_restart_on_change` is `true` (default), the role restarts PostgreSQL.
- When it is `false`, the role shows a warning and does not restart PostgreSQL.

When the variable is `false`, the role also does these actions:

- It skips the pgbackrest stanza creation and check, in standalone mode, while a restart is pending.
- It skips the databases, the extensions, and the privileges when it generated a new locale.
- It skips all the database changes, users included, in standalone mode, when the port changed and a restart is
  pending. The server still listens on the old port.

Restart `postgresql@<version>-main` manually. Then run the role again.

A change of `st.conf` or of the `pg_hba` rules only reloads PostgreSQL.

In repmgr mode, a restart restarts every node of the play at once. Use `serial: 1` or `--limit` for a rolling restart.
See [03-replication.md](03-replication.md) for the effect on `repmgrd`.

## Prerequisites

| Requirement | Value |
|-------------|-------|
| Platform | Debian Trixie |
| Privileges | Root, with `become: true` |
| Network | Access to `apt.postgresql.org` and `www.postgresql.org` |
| RAM and disk | Depend on the workload and the `shared_buffers` value |
| Collections | None. The role uses `ansible.builtin` and the modules of `suitenumerique.st` |
| Backups (optional) | An S3-compatible bucket, or a shared directory. See [02-backups.md](02-backups.md) |

## Variable Reference

See [roles/postgresql/REFERENCE.md](../../roles/postgresql/REFERENCE.md) for the complete variable reference.

## Key Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `st_postgresql_version` | PostgreSQL major version to install from PGDG | `"18"` |
| `st_postgresql_port` | TCP port of the server | `5432` |
| `st_postgresql_listen_addresses` | Value of the `listen_addresses` setting | `"localhost"` |
| `st_postgresql_settings` | Extra PostgreSQL settings, as a dict | `{}` |
| `st_postgresql_config_template` | Local path of the template of `conf.d/st.conf` | `postgresql.conf.j2` |
| `st_postgresql_restart_on_change` | Restart PostgreSQL when a setting needs it | `true` |
| `st_postgresql_hba_rules` | Rules to add to `pg_hba.conf` | `[]` |
| `st_postgresql_users` | PostgreSQL roles to create | `[]` |
| `st_postgresql_databases` | Databases to create | `[]` |
| `st_postgresql_mode` | `standalone` or `repmgr` | `"standalone"` |
| `st_postgresql_pgbackrest_enabled` | Install and configure pgbackrest | `false` |
| `st_postgresql_pgbackrest_stanza` | pgbackrest stanza name | **(required when enabled)** |
| `st_postgresql_repmgr_nodes` | Nodes of the repmgr cluster | **(required in repmgr mode)** |
| `st_postgresql_repmgr_password` | Password of the repmgr PostgreSQL role | **(required in repmgr mode)** |

The backup variables are in [02-backups.md](02-backups.md). The cluster variables are in
[03-replication.md](03-replication.md).

## Basic Installation

```yaml
- name: "Deploy PostgreSQL."
  hosts: all
  become: true
  tasks:
    - name: "Install PostgreSQL"
      ansible.builtin.import_role:
        name: suitenumerique.st.postgresql
      vars:
        st_postgresql_version: "18"
        st_postgresql_listen_addresses: "localhost,10.0.0.10"
        st_postgresql_settings:
          max_connections: 200
          shared_buffers: "1GB"
        st_postgresql_hba_rules:
          - type: "host"
            databases: "app"
            users: "app"
            address: "10.0.0.0/24"
            method: "scram-sha-256"
        st_postgresql_users:
          - name: "app"
            password: "{{ vault_app_password }}"
          - name: "reader"
            password: "{{ vault_reader_password }}"
            privs:
              - db: "app"
                privs: "SELECT"
        st_postgresql_databases:
          - name: "app"
            owner: "app"
            encoding: "UTF8"
            lc_collate: "en_US.UTF-8"
            lc_ctype: "en_US.UTF-8"
            extensions:
              - pg_trgm
```

The role sets `st_postgresql_pgbackrest_enabled` to `false` by default. This example has no backups.

## Settings

The role renders the template `st_postgresql_config_template` to `conf.d/st.conf`.
The built-in template writes these items, in this order:

1. `port` and `listen_addresses`.
2. The archive settings, when pgbackrest is enabled.
3. The replication settings, in repmgr mode.
4. The `shared_preload_libraries` value, in repmgr mode with automatic failover.
5. The entries of `st_postgresql_settings`.

The template writes `st_postgresql_settings` last. These entries override the settings of the role.
The role refuses `port` in `st_postgresql_settings`. To change the port, set `st_postgresql_port`.
The template converts each value by its type:

| Value in Ansible | Value in `st.conf` |
|------------------|--------------------|
| Boolean | `on` or `off` |
| Number | The number |
| List | A quoted string, items joined with commas |
| Other | A quoted string, with `'` doubled |

In automatic failover mode, the template adds `repmgr` to your `shared_preload_libraries` entry. It does not
replace your libraries.

A custom template replaces the built-in one. The custom template must write every setting that the role needs.
With pgbackrest, this includes `archive_mode` and `archive_command`. In repmgr mode, it also includes
`restore_command` and the replication settings. With automatic failover, it also includes `repmgr` in
`shared_preload_libraries`.

## `pg_hba` Rules

`st_postgresql_hba_rules` is a list of rules. The role adds each rule to `pg_hba.conf` with the module
`suitenumerique.st.postgresql_pg_hba`.

| Key | Description | Default |
|-----|-------------|---------|
| `type` | `local`, `host`, `hostssl`, `hostnossl`, `hostgssenc`, or `hostnogssenc` | **(required)** |
| `databases` | Comma-separated database names | `all` |
| `users` | Comma-separated user names | `all` |
| `address` | Client address in CIDR notation, or a host name. Do not set it for `local`. | `samehost` for a host type |
| `method` | Authentication method | **(required)** |
| `options` | Authentication options, separated by spaces | _(none)_ |

Follow these rules:

- The role removes only duplicate rules. To remove another rule, edit `pg_hba.conf` manually.
- The role replaces a rule with the same type, databases, users, and address at its position.
  If several rules have these values, the role keeps the first one and removes the others.
- It adds a new rule for all databases and all users at the end of the file.
- It inserts every other new rule above the first rule for all databases and all users.
  If there is no such rule, it appends the new rule.
- PostgreSQL uses the first rule that matches. So specific rules come before the rules for all databases and all users.
  The new rules of each of these two groups keep their list order.
- The role does not move existing rules. A rule that you add to the list later goes below the existing rules of
  its group. To change the order, edit `pg_hba.conf` manually.
- When one rule has `options`, the role hides the output of all the rules, because the options can hold secrets.
- In repmgr mode, the role adds its own rules for the repmgr user. See [03-replication.md](03-replication.md).

## Users

`st_postgresql_users` is a list of PostgreSQL roles to create.

| Key | Description | Default |
|-----|-------------|---------|
| `name` | Name of the PostgreSQL role | **(required)** |
| `password` | Password of the PostgreSQL role | _(none)_ |
| `role_attr_flags` | Role attributes, separated by commas | `LOGIN` |
| `conn_limit` | Maximum number of connections of the PostgreSQL role | _(none)_ |
| `expires` | Expiry date of the password | _(none)_ |
| `privs` | Table privileges, see [Privileges](#privileges) | _(none)_ |

The role hides the output of this task. In repmgr mode, the role creates the users on the primary only.
The standbys receive them through replication.

## Databases

`st_postgresql_databases` is a list of databases to create.

| Key | Description | Default |
|-----|-------------|---------|
| `name` | Name of the database | **(required)** |
| `owner` | Owner of the database. Define the owner in `st_postgresql_users`. | _(none)_ |
| `encoding` | Encoding of the database | _(none)_ |
| `lc_collate` | Collation locale. The role generates the locale on the host. | _(none)_ |
| `lc_ctype` | Character type locale. The role generates the locale on the host. | _(none)_ |
| `extensions` | Extensions to create in the database | _(none)_ |

For `lc_collate` and `lc_ctype`, use `C`, `POSIX`, `C.UTF-8`, or a name such as `fr_FR.UTF-8` or `fr_FR.utf8`.
The validation fails on other names, for example `fr_FR` or `de_DE@euro`.

A database with an `encoding`, a `lc_collate`, or a `lc_ctype` uses the template `template0`.

When a locale is missing from `locale -a`, the role enables it in `/etc/locale.gen` and runs `locale-gen`.
The role fails when the locale is still missing.
The running server keeps the old locale archive.
So, when the role generates a new locale, it restarts PostgreSQL before it creates the databases.
When `st_postgresql_restart_on_change` is `false`, the role skips the databases and shows a warning.
Restart PostgreSQL, then run the role again.

In repmgr mode, the role creates the databases on the primary only.

## Extensions

Add the names of the extensions to the `extensions` list of a database. On each run, the role creates the missing
extensions in this database.
The role creates an extension in the schema that the extension sets, or else in `public`.
The schema `public` must exist.

The role does not install extension packages. Install the packages before you run the role.
The role does not add a library to `shared_preload_libraries` for an extension. Use `st_postgresql_settings`.

## Privileges

Add a `privs` list to a user to grant table privileges.

```yaml
st_postgresql_users:
  - name: "reader"
    password: "{{ vault_reader_password }}"
    privs:
      - db: "app"
        privs: "SELECT"
```

Each item has two keys:

- `db` is the name of the database. It must be in `st_postgresql_databases`, with an `owner`.
- `privs` is the list of privileges, separated by commas. For example `SELECT,INSERT`.

The role makes two grants for each item, in the `public` schema of the database:

- The role grants the privileges on all the tables that exist.
- The role grants the privileges by default on the tables that the owner of the database creates later.

The validation fails when the database of an item has no owner in `st_postgresql_databases`.

## Tags

Each phase of the role has a tag. Use `--tags` or `--skip-tags` to run only some phases.

| Tag | Phase |
|-----|-------|
| `st_postgresql_install` | Repository and packages |
| `st_postgresql_configure` | `conf.d/st.conf` and `pg_hba` rules |
| `st_postgresql_services` | Service start, restart control |
| `st_postgresql_pgbackrest` | pgbackrest configuration, or removal when disabled |
| `st_postgresql_repmgr` | repmgr, `pgmanage`, SSH keys, repmgr PostgreSQL role and database |
| `st_postgresql_provisioning` | Locales, users, databases, extensions, privileges |

The validation and the primary detection have the tag `always`. They run whatever tags you select.

```bash
ansible-playbook -i hosts playbook_postgresql.yml --tags st_postgresql_provisioning
```

## Check Mode

Check mode (`--check`) works on a host where the role ran once.
On a new host, check mode fails, because the packages, the service, and the server do not exist yet.
A check mode run also fails when the inventory adds a user that has privileges, or a database that has extensions
or privileges, because they do not exist yet.

## Monitoring

The collection gives an example Grafana Alloy template for PostgreSQL hosts:
[postgresql.config.alloy.j2](../99-examples/monitoring/postgresql.config.alloy.j2).
The `alloy` role deploys it with the variable `st_alloy_config_template`.
See [monitoring.md](../monitoring.md) for the `alloy` role.
The `postgresql` role does not deploy Alloy and does not create the monitoring user.

### What the Example Collects

| Data | Source | Labels |
|------|--------|--------|
| Host metrics | `prometheus.exporter.unix` | `instance` |
| PostgreSQL metrics | `prometheus.exporter.postgres`, through the Unix socket | `instance` |
| pgbackrest logs | journald units `pgbackrest-backup@*` and `pgbackrest-alert@*` | `service_name="pgbackrest"`, `unit`, `level` |
| repmgrd logs | journald unit `repmgrd@<version>-main` | `service_name="repmgrd"`, `unit`, `level` |
| PostgreSQL server logs | File `/var/log/postgresql/postgresql-*-main.log` | `service_name="postgresql"`, `level`, `filename` |
| ssh and sudo logs | journald | `service_name="auth"`, `unit`, `level`, `comm` |

The example adds the label `instance` to all metrics and logs.

Follow these notes:

- The exporter connects to the database `postgres`. The default collectors read cluster-wide views,
  for example `pg_stat_database`, so they give metrics for every database.
  The example enables no table-level collector and no `autodiscovery` block.
- `repmgrd` logs to journald only in repmgr mode with `st_postgresql_repmgr_failover: "automatic"`.
  In other modes, the unit does not run and the example collects no `repmgrd` log.
- The pgbackrest rule selects the units with a regular expression, because journald `matches` has no glob.
  The example does not collect the pgbackrest log files in `/var/log/pgbackrest`.
- The server log file name contains the major version. The example uses a glob, so it needs no version variable.
- The `level` label of the server logs has the PostgreSQL values, for example `LOG`, `WARNING`, `ERROR`, and `FATAL`.
  The `level` label of the journald logs has the Alloy values, for example `info`, `warning`, and `error`.
  systemd gives the priority `info` to all the output of the pgbackrest and `repmgrd` units.
  The example also collects the messages that systemd writes about these units, with their real priority.
  For example, `Failed to start pgbackrest-backup@full.service` has the level `error`.

### Monitoring Prerequisites

Do these four steps before you deploy the template.

#### 1. Monitoring user

Add a PostgreSQL user for the exporter to `st_postgresql_users`. The role creates it on the primary only.
In repmgr mode, the standbys receive it through replication.

```yaml
st_postgresql_monitoring_user: "alloy_monitor"

st_postgresql_users:
  - name: "{{ st_postgresql_monitoring_user }}"
    password: "{{ vault_postgresql_monitoring_password }}"
    conn_limit: 3
```

The password must not contain a space. The template encodes the other special characters in the connection URL.

#### 2. `pg_hba` rule

The exporter connects through the Unix socket `/var/run/postgresql`. The default Debian rule for a local
connection is `peer`. The `alloy` Unix user does not match a PostgreSQL user. Add a rule with a password.

```yaml
st_postgresql_hba_rules:
  - type: "local"
    databases: "postgres"
    users: "{{ st_postgresql_monitoring_user }}"
    method: "scram-sha-256"
```

The role applies the `pg_hba` rules on every node.
On the default Debian file, the role inserts this rule above the rule `local all all peer`.
To check the result, run `select * from pg_hba_file_rules` as the `postgres` user.

The example uses the Unix socket for these reasons:

- It does not depend on `st_postgresql_listen_addresses`.
- It opens no network port and needs no TLS.
- It works on a primary and on a standby.

#### 3. `pg_monitor` membership

The monitoring user needs the membership in the predefined PostgreSQL role `pg_monitor`.
The `postgresql` role cannot grant it. The keys of `st_postgresql_users` do not include a role membership,
and `privs` grants table privileges only.

Grant the membership one time, as the `postgres` user, on the primary:

```bash
sudo -u postgres psql -p 5432 -c 'GRANT pg_monitor TO alloy_monitor;'
```

The membership replicates to the standbys. To grant it in the playbook, use the module
`suitenumerique.st.postgresql_membership`. The example playbook below does this on the primary.

#### 4. Group `adm`

PostgreSQL writes its server log to a file with the owner `postgres:adm` and the mode `0640`.
The Alloy user must be in the group `adm`. It must also be in the group `systemd-journal` to read the system units.
The package `alloy` adds the user `alloy` to both groups when it installs.
When you set `st_alloy_user` to another name, add the groups yourself. See the playbook below.
To check the groups, run `id alloy`.

### Example Playbook

```yaml
- name: "Deploy PostgreSQL and its monitoring"
  hosts: postgresql
  become: true
  vars:
    st_postgresql_monitoring_user: "alloy_monitor"
    st_postgresql_users:
      - name: "{{ st_postgresql_monitoring_user }}"
        password: "{{ vault_postgresql_monitoring_password }}"
        conn_limit: 3
    st_postgresql_hba_rules:
      - type: "local"
        databases: "postgres"
        users: "{{ st_postgresql_monitoring_user }}"
        method: "scram-sha-256"
    st_alloy_config_template: "alloy/postgresql.config.alloy.j2"
    st_postgresql_monitoring_prometheus_url: "https://mimir.example.org/api/v1/push"
    st_postgresql_monitoring_loki_url: "https://loki.example.org/loki/api/v1/push"
  roles:
    - role: suitenumerique.st.postgresql
  post_tasks:
    - name: "Grant pg_monitor to the monitoring user."
      when: st_postgresql_is_primary | default(false)
      suitenumerique.st.postgresql_membership:
        groups: ["pg_monitor"]
        target_roles: ["{{ st_postgresql_monitoring_user }}"]
        login_unix_socket: /var/run/postgresql
        login_port: "{{ st_postgresql_port }}"
      become_user: postgres

    - name: "Deploy Alloy."
      ansible.builtin.include_role:
        name: suitenumerique.st.alloy
```

Follow these notes:

- Copy the example template to `alloy/postgresql.config.alloy.j2` in your playbook directory.
- Define `vault_postgresql_monitoring_password` in an Ansible Vault file.
  The template writes it to `/etc/alloy/config.alloy`.
  This file has the owner `root`, the group `alloy`, and the mode `0640`.
  The examples for the application roles use the same method for their secrets.
  The `alloy` role shows the content of this file in the `--diff` output. Do not run it with `--diff`.
- Run the `alloy` role in the same play as the `postgresql` role, or define the variables in `group_vars`.
  The template reads `st_postgresql_port` and `st_postgresql_monitoring_user`, and uses `5432` and `alloy_monitor`
  when they are not defined.

When `st_alloy_user` is not `alloy`, add these tasks after the `alloy` role:

```yaml
    - name: "Add the Alloy user to the log groups."
      ansible.builtin.user:
        name: "{{ st_alloy_user }}"
        groups: ["adm", "systemd-journal"]
        append: true
      register: st_alloy_log_groups

    - name: "Restart Alloy to load the groups."
      when: st_alloy_log_groups.changed
      ansible.builtin.systemd_service:
        name: alloy
        state: restarted
```

### Queries

These PromQL queries use the metrics of the exporter:

```promql
# The exporter reaches the server (1) or not (0)
pg_up

# Replication lag in seconds, on the standbys only
pg_replication_lag_seconds and on (instance) (pg_replication_is_replica == 1)

# Share of the connection slots in use
sum by (instance) (pg_stat_database_numbackends) / max by (instance) (pg_settings_max_connections)
```

These LogQL queries use the labels of the example:

```logql
# All pgbackrest logs
{service_name="pgbackrest"}

# The backup errors (systemd gives the priority info to all pgbackrest output)
{service_name="pgbackrest", unit=~"pgbackrest-backup@.*"} |= "ERROR:"

# The failed backup runs, from the systemd messages
{service_name="pgbackrest", unit=~"pgbackrest-backup@.*", level="error"}

# The alert runs, one run for each failed backup
{service_name="pgbackrest", unit=~"pgbackrest-alert@.*"}

# The logs of one backup type
{service_name="pgbackrest", unit="pgbackrest-backup@full.service"}

# PostgreSQL server errors
{service_name="postgresql", level=~"ERROR|FATAL|PANIC"}

# repmgrd decisions (repmgr mode with automatic failover)
{service_name="repmgrd"}
```

## Troubleshooting

```bash
ssh <host>
sudo -i

# Service lifecycle (system service, not a user unit)
systemctl status postgresql@18-main.service
systemctl restart postgresql@18-main.service
pg_lsclusters

# Logs
journalctl -u postgresql@18-main.service --since today
tail -n 50 /var/log/postgresql/postgresql-18-main.log

# Settings written by the role
cat /etc/postgresql/18/main/conf.d/st.conf

# Settings that wait for a restart
sudo -u postgres psql -p 5432 -c "select name, setting from pg_settings where pending_restart"

# Roles and databases
sudo -u postgres psql -p 5432 -c '\du'
sudo -u postgres psql -p 5432 -c '\l'
```

Replace `18` with the value of `st_postgresql_version`.

| Symptom | Cause and action |
|---------|------------------|
| The role shows "PostgreSQL has settings that need a restart" | `st_postgresql_restart_on_change` is `false`. Restart the service and run the role again. |
| The role skips the databases | The role generated a new locale and `st_postgresql_restart_on_change` is `false`. Restart the service and run the role again. |
| The validation fails on the privileges | A `privs` item names a database that has no `owner`. Add the database with an owner. |
| A client cannot connect | Check `st_postgresql_listen_addresses` and the `pg_hba` rules. The role removes only duplicate rules. |
| Check mode fails | The host has no PostgreSQL yet. Run the role once without `--check`. |
| The apt update fails | The host cannot reach `apt.postgresql.org` or `www.postgresql.org`. |
