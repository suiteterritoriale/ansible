# PostgreSQL Replication

The `repmgr` mode of the `postgresql` role installs streaming replication and [repmgr](https://repmgr.org).
It also installs the `pgmanage` script, which manages the cluster lifecycle.
See [01-postgresql.md](01-postgresql.md) for the role and [02-backups.md](02-backups.md) for pgbackrest.

> [!WARNING]
> Read this list before you run the role in repmgr mode. The default SSH settings change the hosts.
>
> - The default value `ecdsa` of `st_postgresql_repmgr_ssh_hostkey_type` **replaces `/etc/ssh/ssh_host_ecdsa_key`** on
>   each node where the key is not a P-384 key. The Debian default key has 256 bits, so the first run replaces it on
>   every node. The role then **restarts the `ssh` unit** on these nodes immediately. This includes nodes outside
>   the play or the `--limit`. The SSH clients that know the old host key show a host key warning. The Ansible
>   controller is one of these clients.
> - The role **asserts specific `sshd` algorithms** on every node, with `sshd -T`. See [SSH](#ssh). The run fails when
>   `sshd` does not allow them.
> - The role **writes a sudoers file**, `/etc/sudoers.d/postgres-repmgr`. The user `postgres` can start, stop,
>   restart, and reload the PostgreSQL service as root without a password.
> - The repmgr PostgreSQL role is a **SUPERUSER**. A client with the repmgr password and an address that `pg_hba.conf`
>   accepts has full control. Do not add remote `pg_hba` rules with `users: all`.
>
> Use `st_postgresql_repmgr_ssh_hostkey_type: "ed25519"` when another tool manages `sshd` or the host keys.

## How It Works

In repmgr mode, the role does these actions in addition to the standalone setup:

1. It installs `postgresql-<version>-repmgr`, `sudo`, `openssh-server`, and `openssh-client`.
2. It writes the replication settings to `conf.d/st.conf`: `wal_level = replica`, `hot_standby = on`,
   `archive_timeout`, `wal_keep_size`, `max_wal_senders`, and a `restore_command` that uses `pgbackrest archive-get`.
3. It writes `/etc/repmgr.conf` (mode `0640`), `/etc/pgmanage.conf` (mode `0640`), and the script `pgmanage`
   (mode `0750`, owner `root`).
4. It writes `/var/lib/postgresql/.pgpass` (mode `0600`) with the repmgr password for every node.
5. It adds two `host` rules with the method `scram-sha-256` for each node address. One rule is for the repmgr
   database. The other rule is for the `replication` pseudo-database.
6. It creates the SSH keys and the SSH client configuration of the `postgres` user. See [SSH](#ssh).
7. It stops, disables, and masks the Debian `repmgrd` SysV service. The role runs `repmgrd` only through the
   `repmgrd@<version>-main` unit.
8. On the primary, it creates the repmgr PostgreSQL role (`SUPERUSER,LOGIN`) and the repmgr database.

The role does not set which node is the primary and which nodes are standbys. The administrator runs `pgmanage` on
each node. See [Cluster Lifecycle](#cluster-lifecycle).

The role does not use replication slots (`use_replication_slots=false`). `wal_keep_size` and the pgbackrest archive
keep the WAL files that a standby needs.

## Requirements

- The mode is for **new clusters** only. Do not convert an existing server.
- pgbackrest must be enabled, because `pgmanage` builds a standby from a backup. See [02-backups.md](02-backups.md).
- `st_postgresql_repmgr_password` must be set.
- `st_postgresql_listen_addresses` must not be `localhost`. It must include the address of the node.
- Every node must use the same `st_postgresql_port`.
- The cluster needs at least one node that can become primary.
- Each node needs a unique name and a unique `node_id` above 0.
- Names and addresses must hold only letters, digits, dots, dashes, and underscores. An address can also hold colons.
- The values of `st_postgresql_repmgr_user` and `st_postgresql_repmgr_database` must hold only letters, digits,
  and underscores.

The validation of the role fails when the variables do not meet a checked requirement.

## Configuration

```yaml
- name: "Deploy a PostgreSQL cluster."
  hosts: postgresql
  become: true
  tasks:
    - name: "Install PostgreSQL"
      ansible.builtin.import_role:
        name: suitenumerique.st.postgresql
      vars:
        st_postgresql_mode: "repmgr"
        st_postgresql_listen_addresses: "localhost,{{ ansible_facts['default_ipv4']['address'] }}"
        st_postgresql_repmgr_password: "{{ vault_repmgr_password }}"
        st_postgresql_repmgr_nodes:
          - name: "db01"
            address: "10.0.0.11"
            node_id: 1
          - name: "db02"
            address: "10.0.0.12"
            node_id: 2
          - name: "db03"
            address: "10.0.0.13"
            node_id: 3
            never_primary: true
        st_postgresql_pgbackrest_enabled: true
        st_postgresql_pgbackrest_stanza: "cluster01"
        st_postgresql_pgbackrest_s3_endpoint: "s3.example.com"
        st_postgresql_pgbackrest_s3_region: "eu-west-1"
        st_postgresql_pgbackrest_s3_bucket: "backups"
        st_postgresql_pgbackrest_s3_accesskey: "{{ vault_s3_accesskey }}"
        st_postgresql_pgbackrest_s3_secretkey: "{{ vault_s3_secretkey }}"
```

The listen address must include the node `address`. Set it per host when `default_ipv4` is not that address.

### Key Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `st_postgresql_mode` | Set to `repmgr` | `"standalone"` |
| `st_postgresql_repmgr_nodes` | Nodes of the cluster | **(required)** |
| `st_postgresql_repmgr_password` | Password of the repmgr PostgreSQL role | **(required)** |
| `st_postgresql_repmgr_user` | repmgr PostgreSQL role. It is also the replication role. | `"repmgr"` |
| `st_postgresql_repmgr_database` | Database of the repmgr metadata | `"repmgr"` |
| `st_postgresql_repmgr_failover` | `manual` or `automatic` | `"manual"` |
| `st_postgresql_repmgr_ssh_hostkey_type` | `ecdsa` or `ed25519` | `"ecdsa"` |
| `st_postgresql_repmgr_standby_wait_timeout` | Seconds that `pgmanage init-standby` waits for streaming | `600` |
| `st_postgresql_repmgr_config_template` | Local path of the `repmgr.conf` template | `repmgr.conf.j2` |
| `st_postgresql_replication_archive_timeout` | `archive_timeout` setting, in seconds | `300` |
| `st_postgresql_replication_wal_keep_size` | `wal_keep_size` setting | `"1GB"` |
| `st_postgresql_replication_max_wal_senders` | `max_wal_senders` setting | `10` |
| `st_postgresql_pgmanage_path` | Path of the `pgmanage` script | `"/usr/local/sbin/pgmanage"` |

See [roles/postgresql/REFERENCE.md](../../roles/postgresql/REFERENCE.md) for the complete variable reference.

### Node Items

| Key | Description | Default |
|-----|-------------|---------|
| `name` | Inventory hostname of the node. It is also the repmgr node name. | **(required)** |
| `address` | IP address or DNS name that the other nodes use to reach the node | The `name` |
| `node_id` | repmgr node id. Each node needs a unique id. Do not change it after the node is registered. | **(required)** |
| `never_primary` | The node cannot become primary | `false` |

A node with `never_primary: true` gets the repmgr priority `0`. Otherwise the priority is `100`.
`pgmanage` refuses `init-primary` and `switchover` on a `never_primary` node.

A DNS name in `pg_hba.conf` needs a working reverse DNS for the client address.
Use an IP address when you cannot guarantee this.

The role inserts the repmgr rules below the specific rules of `st_postgresql_hba_rules`. A broad `reject` rule for
`replication` or for the repmgr database blocks the standbys, for example with the address `0.0.0.0/0`.

### Inventory Constraints

- The `name` of each node must be equal to its `inventory_hostname`. The role fails when the host is not in the list.
- Ansible must reach every node of `st_postgresql_repmgr_nodes`, also when the node is not in the play.
  The role reads the SSH keys of every node through delegation. When Ansible cannot reach a node, the role continues
  without that node. The SSH checks and the key exchange then stay incomplete.
- A node authorizes the SSH user keys of the other nodes only when it runs after them. A new cluster, or a migration
  from Ed25519 keys, needs one full run without `serial` or `--limit`, or a second run, before a switchover.
- `st_postgresql_repmgr_failover` and `st_postgresql_repmgr_ssh_hostkey_type` must have the same value on all nodes.
  The role checks the nodes in the run and the inventory value of the other nodes.

## Cluster Lifecycle

The role does not set which node is the primary and which nodes are standbys. The administrator runs `pgmanage` as
root on each node. Run each command on the node that the command targets.

| Command | Where | Action |
|---------|-------|--------|
| `pgmanage status` | Any node | Shows the repmgr cluster, the replication state, and the latest backup |
| `pgmanage init-primary` | First node | Sets up the node as primary |
| `pgmanage init-standby --force` | Each other node | Rebuilds the node as a standby from a backup |
| `pgmanage switchover` | New primary | Promotes the local standby to primary |
| `pgmanage register` | A standby | Pushes a priority change into `repmgr.nodes` |

1. Run `pgmanage init-primary` on the first node.
2. Run `pgmanage init-standby --force` on each other node.
3. Run `pgmanage status` to see the state of the cluster.
4. Run `pgmanage switchover` on the node that becomes the new primary.
5. Run `pgmanage register` on a node after a change of its priority.

After the role runs, each new node has an empty default cluster. `pgmanage init-standby` refuses to run on a node
with a data directory, unless you pass `--force`. So the steps use `--force`.

What each command does:

- `status` runs `repmgr cluster show`, shows the replication state, and shows the latest pgbackrest backup.
  With automatic failover, it also shows `repmgr service status`. It warns about stale timelines in the archive.
- `init-primary` checks that PostgreSQL runs, is not in recovery, and has `archive_mode = on`.
  It refuses to run when another node is a registered primary. It creates the stanza and runs `pgbackrest check`.
  It runs a first full backup when the stanza has none. Then it registers the node with repmgr.
- `init-standby` needs a backup and a registered primary. Without `--force`, it refuses to run when the data
  directory exists. It stops PostgreSQL. With `--force`, it deletes the data directory. It restores the latest
  backup as a standby, starts PostgreSQL, and waits for streaming. Then it registers the standby.
  It refuses to run on the current primary.
- `switchover` runs on a standby that streams from the primary. It runs a dry run, asks for a confirmation, and then
  runs `repmgr standby switchover --siblings-follow`. It needs a terminal.
- `register` runs `repmgr standby register --force` on a running standby. With automatic failover, it also starts
  `repmgrd`.

`pgmanage` never deletes archive data. When the archive holds a timeline newer than the timeline of the primary,
`init-standby` refuses to run. It prints the `pgbackrest` commands that clean the archive. You must run them manually.

When `repmgr.conf` changes, the role shows a warning. repmgr keeps the priority in `repmgr.nodes`, so a change of the
file alone does not apply it. Run `pgmanage register` on a standby. On the primary, run
`repmgr -f /etc/repmgr.conf primary register --force` as `postgres`.

The role refuses to start a stopped old primary when another node is primary. The run fails with a message that names
`pgmanage init-standby --force`. This check runs in both failover modes.

### Remove a Node

The role does not withdraw the access of a node that you remove from `st_postgresql_repmgr_nodes`.

1. If the node is the primary, run `pgmanage switchover` on another node first.
2. Stop PostgreSQL and `repmgrd` on the removed node. Make sure that they cannot start again.
3. On a running node, as `postgres`, run `repmgr -f /etc/repmgr.conf standby unregister --node-id=<id>`.
   If `repmgr cluster show` lists the removed node as a primary, use `primary unregister` instead.
4. Remove the node from `st_postgresql_repmgr_nodes`, and run the role again. In automatic mode, the list must still
   hold at least 3 nodes, because the validation rejects fewer. Otherwise, add a node, or set
   `st_postgresql_repmgr_failover` to `manual`.
5. On each remaining node, delete the `postgres@<name>` line from `/var/lib/postgresql/.ssh/authorized_keys`.
6. On each remaining node, delete the entry of the node address from `/var/lib/postgresql/.ssh/known_hosts`.
7. On each remaining node, delete the two repmgr rules of the node address from
   `/etc/postgresql/<version>/main/pg_hba.conf`. These rules are for the repmgr database and `replication`.
8. On each remaining node, reload PostgreSQL with `systemctl reload postgresql@<version>-main`.

If you do not trust the removed host, change `st_postgresql_repmgr_password` and run the role again.
You must also replace the credentials of the pgbackrest repository, because the host keeps the S3 keys.

## Failover

### Manual Failover

By default, an operator fails over the cluster manually (`st_postgresql_repmgr_failover: "manual"`).
`repmgrd` does not run. The role stops, disables, and masks the `repmgrd@<version>-main` unit in this mode.

`pgmanage` cannot promote a standby when the primary is down. When the primary fails, do these steps:

1. Fence the failed primary. Run `systemctl mask --now postgresql@<version>-main` on it.
   If you cannot reach the host, keep it powered off or isolated from the network.
   The role does no fencing, and a reboot starts PostgreSQL.
2. On each standby, run this query with `sudo -u postgres psql -p <port> -Atc "<query>"`:
   `select greatest(pg_last_wal_receive_lsn(), pg_last_wal_replay_lsn()) - '0/0'::pg_lsn`.
   The result is a number of bytes. Promote the standby with the highest value, because another choice can lose
   transactions.
3. On the standby that becomes the primary, run `sudo -u postgres repmgr -f /etc/repmgr.conf standby promote`.
   Do not promote a node with `never_primary: true`.
4. On each other standby, run `sudo -u postgres repmgr -f /etc/repmgr.conf standby follow`.
5. Rebuild the old primary. Run `systemctl unmask postgresql@<version>-main` on it.
   Then run `pgmanage init-standby --force` on it.

### Automatic Failover

To let `repmgrd` promote a standby when the primary fails, set the variable to `automatic`:

```yaml
st_postgresql_repmgr_failover: "automatic"
```

The role checks these rules before it changes a node:

- `st_postgresql_repmgr_nodes` holds at least 3 nodes. A node with `never_primary: true` counts, because it votes.
- At least 2 nodes can become primary.

The role makes these changes in automatic mode:

- It adds `failover=automatic`, the promote and follow commands, and `primary_visibility_consensus=true` to
  `repmgr.conf`.
- It adds `repmgr` to `shared_preload_libraries`. This change needs one restart of PostgreSQL.
- It configures the `repmgrd@<version>-main` systemd unit with a drop-in, `repmgrd@.service.d/st.conf`.
  The role starts the unit only on a node that has a repmgr registration.

`repmgrd` starts after `pgmanage init-primary`, `init-standby`, or `register` registers the node.
`init-standby` stops `repmgrd` on the local node before it changes the node. `init-primary` stops it only when it
registers the node. Both commands start it again at the end.
`pgmanage switchover` still works, because repmgr pauses `repmgrd` during a switchover.

After a failover, the administrator must rebuild the old primary:

1. Stop PostgreSQL on the old primary.
2. Run `pgmanage init-standby --force` on it.

The command refuses to run while two primaries are active.

A reboot still starts PostgreSQL on the old primary, because the role enables the unit.
The role gives no protection at boot.
The administrator must stop and rebuild the old primary before it reboots or gets traffic.

In automatic mode, the role pauses `repmgrd` on the cluster around each PostgreSQL restart that it does.
This includes the restart after it generates a new locale. The role uses `repmgr service pause` and
`repmgr service unpause`. After the pause, the role checks that every running `repmgrd` is paused. If one is not,
the run fails and the role does not restart PostgreSQL.

The pause has two limits:

- The role cannot read the `repmgrd` state of a node when PostgreSQL on that node does not answer. The role
  then restarts PostgreSQL. If the node is up but the current node cannot connect to it, its `repmgrd` is not paused.
- When `repmgr service status` fails, the role restarts PostgreSQL without a pause. This is correct for a node that
  is not registered. On a registered node, the command can fail, for example when `.pgpass` is absent.

In these two cases, a restart of the primary can start a failover. To prevent it, set
`st_postgresql_restart_on_change` to `false` in the inventory and run the role. Repair the cluster.
Then set the variable back to `true` and run the role again: the role pauses `repmgrd` and restarts PostgreSQL.

If a node was already paused before the run, the role does not unpause the cluster after the restart. It shows a
warning. You must then run `repmgr -f /etc/repmgr.conf service unpause` as `postgres`.

Use `serial: 1` to restart one node at a time.
When the unpause fails, the role shows a warning. The automatic failover stays off until you unpause `repmgrd`.

A custom `st_postgresql_config_template` must add `repmgr` to `shared_preload_libraries` itself.
When `st_postgresql_restart_on_change` is `false`, the administrator must restart PostgreSQL before `repmgrd` can start.

A change of `repmgr.conf` reloads `repmgrd`. When the administrator sets the variable back to `manual`, the role stops
and masks `repmgrd`.

`repmgrd` logs to journald, in the unit `repmgrd@<version>-main`. To ship these logs to Loki, see
[Monitoring](01-postgresql.md#monitoring).

## SSH

repmgr uses SSH between the nodes, for example during a switchover. The role sets up the SSH keys.

For the `postgres` user, the role does these actions on each node:

- It creates an ECDSA P-384 key, `/var/lib/postgresql/.ssh/id_ecdsa`.
- It removes the old Ed25519 key and the `postgres@` Ed25519 lines of `authorized_keys`.
- It writes `/var/lib/postgresql/.ssh/config`. The client uses only the key exchanges `mlkem768x25519-sha256` and
  `sntrup761x25519-sha512`, the user key algorithm `ecdsa-sha2-nistp384`, and the host key algorithm of the selected
  mode.
- It authorizes the public keys of all the nodes, and it adds the host keys of all the nodes to `known_hosts`.

The role manages the node keys in `authorized_keys` without options. If you add options such as `from=` to a line
by hand, the role adds a second line for the same key.

The role checks the `sshd` configuration of every node with `sshd -T`. In both host key modes, it fails when one of
these conditions is true:

- `sshd` does not accept `ecdsa-sha2-nistp384` in `PubkeyAcceptedAlgorithms`.
- `sshd` allows neither `mlkem768x25519-sha256` nor `sntrup761x25519-sha512` in `KexAlgorithms`.
- `sshd` does not list the selected host key file, or its algorithm in `HostKeyAlgorithms`.

### Host Key Modes

`st_postgresql_repmgr_ssh_hostkey_type` selects the host key type of the nodes. The value must be the same on all
nodes.

| Value | Host key file | Algorithm |
|-------|---------------|-----------|
| `ecdsa` (default) | `/etc/ssh/ssh_host_ecdsa_key` | `ecdsa-sha2-nistp384` |
| `ed25519` | `/etc/ssh/ssh_host_ed25519_key` | `ssh-ed25519` |

With `ecdsa`, the role checks the ECDSA host key of every node. It replaces each key that is not a P-384 key
with a new P-384 key, before any node reads it. The role restarts the `ssh` unit at once. With `serial` or
`--limit`, the host keys are correct on every run. The role fails when the host key file is a symlink, because
another tool manages it.

With `ed25519`, the role uses the existing `/etc/ssh/ssh_host_ed25519_key`. Use this value when another tool manages
`sshd` or the host keys, for example with a host certificate.

- The role never creates, replaces, or deletes a host key. The role never restarts the `ssh` unit.
- The role fails when the `.pub` file is missing.
- The `postgres` client pins the plain `ssh-ed25519` algorithm. A host certificate does not need a `@cert-authority`
  line, because the client checks the plain key in `known_hosts`.

NSA PP-26-4956 flags EdDSA. For this reason, `ecdsa` stays the default.

```yaml
st_postgresql_repmgr_ssh_hostkey_type: "ed25519"
```

## Client Connections

The role does not manage a virtual IP address. The client must find the primary by itself.
Use a connection string with all the nodes, and require a writable server.

libpq:

```text
host=db01,db02,db03 port=5432 target_session_attrs=read-write
```

A Django application sets the same option in `DATABASES`:

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "app",
        "HOST": "db01,db02,db03",
        "PORT": "5432",
        "OPTIONS": {"target_session_attrs": "read-write"},
    }
}
```

When the application cannot set `OPTIONS`, set the libpq environment variable `PGTARGETSESSIONATTRS=read-write`.

A JDBC application uses this URL:

```text
jdbc:postgresql://db01:5432,db02:5432,db03:5432/app?targetServerType=primary
```

## Limits

- The role does no fencing. A restarted old primary starts as a primary again. The administrator must check and
  rebuild this node before it gets traffic.
- The role does not manage a virtual IP address.
- The role does not withdraw the access of a removed node. See [Remove a Node](#remove-a-node).
- Automatic failover needs at least 3 nodes. With 2 nodes, use manual failover.
- The role does not convert an existing server into a cluster node.
- A `posix` pgbackrest repository must be shared storage that every node mounts.

## Troubleshooting

```bash
ssh <host>
sudo -i

# Cluster state
pgmanage status
sudo -u postgres repmgr -f /etc/repmgr.conf cluster show

# Services (replace 18 with st_postgresql_version)
systemctl status postgresql@18-main.service
systemctl status repmgrd@18-main.service

# Logs
journalctl -u postgresql@18-main.service --since today
journalctl -u repmgrd@18-main.service --since today
tail -n 50 /var/log/postgresql/postgresql-18-main.log

# Files of the role
cat /etc/repmgr.conf /etc/pgmanage.conf
sudo -u postgres cat /var/lib/postgresql/.ssh/config

# SSH between the nodes
sudo -u postgres ssh <other-node-address> true
sshd -T | grep -iE '^(hostkey|hostkeyalgorithms|pubkeyacceptedalgorithms|kexalgorithms) '
```

| Symptom | Cause and action |
|---------|------------------|
| The validation fails on `st_postgresql_repmgr_nodes` | The host is not in the list, or an id, a name, or an address is invalid. See [Requirements](#requirements). |
| The role fails on the `sshd` configuration | `sshd` does not allow the algorithms of the role. See [SSH](#ssh). |
| The role fails on a symlink host key | Another tool manages `/etc/ssh/ssh_host_ecdsa_key`. Set `st_postgresql_repmgr_ssh_hostkey_type: "ed25519"`. |
| The role fails on a missing Ed25519 key | Create `/etc/ssh/ssh_host_ed25519_key` on the node. The role does not create it. |
| The role fails because `/var/lib/postgresql/.ssh/id_ecdsa` is not an ECDSA P-384 key | Remove `id_ecdsa` and `id_ecdsa.pub` on that node. Then run the role again on all nodes, without `serial` or `--limit`. |
| A task fails with "Permission denied" | A file under `/var/lib/postgresql/.ssh` or `/var/lib/postgresql/pgbackrest`, in `conf.d`, or `.pgpass` has the wrong owner. Run `chown -R -h postgres:postgres <path>`. |
| The role fails on a node value | `st_postgresql_repmgr_failover` or `st_postgresql_repmgr_ssh_hostkey_type` differs between nodes. |
| The role fails with "was a primary and another node is primary now" | Run `pgmanage init-standby --force` on this node. |
| `pgmanage init-primary` refuses to run | The node is in recovery, `archive_mode` is off (restart PostgreSQL), another node is primary, the node has `never_primary: true`, or the PostgreSQL unit is not active. |
| `pgmanage init-standby` refuses to run | The stanza has no backup, no primary is registered, or the archive holds a stale timeline. The data directory exists and `--force` is absent. The `node_id` differs from `repmgr.nodes` on the primary. The local node is a registered primary. Read the message. |
| `pgmanage init-standby` times out | The standby does not stream. Read the log lines that the script prints. When the standby streams, run `pgmanage register`. It registers the standby and, in automatic mode, starts `repmgrd`. |
| `repmgrd` does not start | The node is not registered, a restart is pending, or `repmgr` is not in `shared_preload_libraries`. On a primary: another node is primary, or a peer is up but the role cannot read its state. |
| An SSH host key warning appears on the controller | The role replaced the ECDSA host key. Remove the old key from `known_hosts` on the controller. |
| A switchover fails on SSH | The key exchange is incomplete. Run the role again on all nodes, without `serial` or `--limit`. |
