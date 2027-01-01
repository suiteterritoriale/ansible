# Contacts Workers

Dramatiq worker for the Contacts application. It uses the same backend image with
`python worker.py`.

## Features That Run on the Workers

In `Production`, the backend queues the Dramatiq tasks in Redis. Without this unit, the features
below do not run.

| Feature | Task | When it fires |
|---------|------|---------------|
| vCard and CSV import | `core.tasks.import_contacts_task` | A user imports a file into their contacts, or an administrator into the organization address book. |
| Trash purge | `core.tasks.purge_trashed_contacts_task` | Each day at 03:00 UTC. It deletes the contacts that stay in the trash for more than `TRASHBIN_CUTOFF_DAYS` days (default 30). |
| CardDAV journal purge | `carddav.tasks.purge_carddav_changes_task` | Each day at 03:30 UTC. It deletes the CardDAV tombstones that are older than `TRASHBIN_CUTOFF_DAYS` days. |
| Task history purge | `core.tasks.purge_dramatiq_tasks_task` | Each day at 04:00 UTC. It deletes the task history of the Django admin that is older than 30 days. |

## Scheduled Tasks

Each worker starts a scheduler process. The schedulers use a Redis lock, so only one worker sends
the daily tasks, also when there are many worker hosts. When the worker that has the lock stops,
another worker takes the lock in less than 15 seconds.

- The lock uses the Redis of the broker (`DRAMATIQ_BROKER_URL`). Set `DRAMATIQ_CRONTAB_REDIS_URL`
  in `st_contacts_workers_env` to use another Redis.
- The Redis user must have access to the key `contacts:dramatiq-scheduler`. If Redis refuses
  access, the workers log `Cannot reach Redis to get the scheduler lock.` and the daily tasks do
  not run. The other features continue to work.
- The worker that has the lock logs `This worker holds the scheduler lock.`

## Container Stack

```text
contacts-worker (ghcr.io/suiteterritoriale/contacts-backend)
  └── python worker.py
```

## Prerequisites

| Requirement | Value |
|-------------|-------|
| Platform | Debian Trixie |
| RAM | 512 MB minimum |
| Depends on | Contacts application (shared database, Redis, env) |

## Variable Reference

See [roles/contacts/REFERENCE.md](../../roles/contacts/REFERENCE.md) for the complete variable reference.

## Key Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `st_contacts_workers_enabled` | Enable the workers | `false` |
| `st_contacts_workers_dir` | Application directory | `/opt/contacts/workers` |
| `st_contacts_workers_env` | Environment content | `{{ st_contacts_backend_env }}` |
| `st_contacts_workers_rollback_enabled` | Rollback on failure | `false` |

## Network & Ports

No ports are published to the host.

## Data & Volumes

Stateless. No persistent bind mounts.

## Troubleshooting

```bash
ssh <host>
sudo -iu contacts

# Service lifecycle
systemctl --user status workers.service
systemctl --user start workers.service
systemctl --user stop workers.service

# Logs
journalctl --user -u workers.service -f
journalctl --user -u workers.service --since today

# Containers
podman-compose -f /opt/contacts/workers/compose.yaml ps

# Healthcheck: exit 0 if the worker of this container answers a ping
podman exec contacts-worker python worker.py --ping

# Scheduler: the worker that has the lock logs "This worker holds the scheduler lock."
podman logs contacts-worker 2>&1 | grep -i scheduler

# Run a daily task now
podman exec contacts-worker python manage.py purge_trashed_contacts
```
