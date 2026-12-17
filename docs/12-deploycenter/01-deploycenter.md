# Deploy Center Application

The `deploycenter` role deploys the [Deploy Center](https://github.com/suiteterritoriale/deploycenter)
application from La Suite Territoriale. Operators of La Suite territoriale use it to manage
operators, organizations, services, subscriptions and entitlements. It has an entitlements API and
a metrics view.

The role deploys one compose application under the `deploycenter` Unix user, as a systemd user
unit. The application is disabled by default and you must enable it.

> [!NOTE]
> This collection does not provision PostgreSQL or Redis. You must provide them externally
> before you deploy Deploy Center. Deploy Center uses Redis for the cache and for the sessions.
> It has no S3 storage and sends no email.

## Container Stack

```text
deploycenter-frontend (ghcr.io/suiteterritoriale/deploycenter-frontend, Caddy), published on the host
  ├── /api/*, /static/*, the Django admin URL
  │     → deploycenter-backend (ghcr.io/suiteterritoriale/deploycenter-backend, gunicorn)
  └── everything else → the static frontend, served by the same Caddy
```

The frontend image is a Caddy server. It serves the static frontend and proxies the backend paths
to `DEPLOYCENTER_BACKEND_SERVER`. Set it in `st_deploycenter_frontend_env`, see
[Frontend Environment](#frontend-environment).

## Prerequisites

| Requirement | Value |
|-------------|-------|
| Platform | Debian Trixie |
| RAM | 1 GB minimum |
| Disk | 1 GB for images |
| Database | External PostgreSQL (configured via env) |
| Redis | External Redis, for the cache and the sessions (configured via env) |
| Identity | An OIDC provider, for example ProConnect or Keycloak (see [02-keycloak](../02-keycloak/01-keycloak.md)) |
| TLS | A load balancer in front of the frontend that terminates TLS |

## Variable Reference

See [roles/deploycenter/REFERENCE.md](../../roles/deploycenter/REFERENCE.md) for the complete variable reference.

## Key Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `st_deploycenter_public_host` | Public hostname for the app | **(required)** |
| `st_deploycenter_enabled` | Enable the deploycenter app | `false` |
| `st_deploycenter_tag` | Tag of the frontend and backend images | `main` |
| `st_deploycenter_frontend_image` | Image repository of the frontend | `ghcr.io/suiteterritoriale/deploycenter-frontend` |
| `st_deploycenter_backend_image` | Image repository of the backend | `ghcr.io/suiteterritoriale/deploycenter-backend` |
| `st_deploycenter_dir` | Application directory | `/opt/deploycenter/deploycenter` |
| `st_deploycenter_uid` | Unix UID for the deploycenter user | `1112` |
| `st_deploycenter_port` | Host port for the frontend | `51200` |
| `st_deploycenter_backend_env` | Backend environment content | _(empty)_ |
| `st_deploycenter_frontend_env` | Frontend (Caddy) environment content | _(empty)_ |
| `st_deploycenter_backend_run_migrations` | Run Django migrations on deploy | `true` |
| `st_deploycenter_rollback_enabled` | Run the rollback tasks if the deploy fails | `false` |
| `st_deploycenter_registries` | Private registries to log in to | _(none)_ |

> [!NOTE]
> Deploy Center has no release yet. The images default to the `main` tag, which moves with each
> merge upstream. Do not pin `main` by digest: the upstream CI deletes untagged images, so the
> digest disappears from the registry when `main` moves. Pin the first release when it exists.

## Network & Ports

| Variable | Default | Container port |
|----------|---------|---------------|
| `st_deploycenter_port` | `51200` | 8080 (frontend) |

The frontend is the only container published to the host. The backend is only reachable from
the frontend via the Podman bridge network.

Production forces the redirection to HTTPS and sets secure cookies. The load balancer in front of
the frontend must terminate TLS. The frontend Caddy sends `X-Forwarded-Proto: https` to the
backend.

The backend needs these outbound connections:

- the OIDC provider;
- the ProConnect partner API, when you set `PROCONNECT_API_PARTENAIRES_URL`;
- the webhook URLs;
- the DNS servers.

## Backend Environment

The role sets `DJANGO_CONFIGURATION=Production` in the compose file. Do not set it in the
env.

Example of `st_deploycenter_backend_env`:

```text
DJANGO_SECRET_KEY=<secret>
DJANGO_ALLOWED_HOSTS=deploycenter.example.org
DJANGO_CSRF_TRUSTED_ORIGINS=https://deploycenter.example.org
# Same value as in the frontend env, without slashes.
DJANGO_ADMIN_URL=admin
DB_HOST=postgres.example.org
DB_PORT=5432
DB_NAME=deploycenter
DB_USER=deploycenter
DB_PASSWORD=<secret>
REDIS_URL=redis://:<password>@redis.example.org:6379/0
API_PUBLIC_URL=https://deploycenter.example.org/api/v1.0/
OIDC_RP_CLIENT_ID=deploycenter
OIDC_RP_CLIENT_SECRET=<secret>
OIDC_RP_SCOPES=openid email
OIDC_OP_JWKS_ENDPOINT=https://auth.example.org/realms/main/protocol/openid-connect/certs
OIDC_OP_AUTHORIZATION_ENDPOINT=https://auth.example.org/realms/main/protocol/openid-connect/auth
OIDC_OP_TOKEN_ENDPOINT=https://auth.example.org/realms/main/protocol/openid-connect/token
OIDC_OP_USER_ENDPOINT=https://auth.example.org/realms/main/protocol/openid-connect/userinfo
OIDC_OP_LOGOUT_ENDPOINT=https://auth.example.org/realms/main/protocol/openid-connect/logout
LOGIN_REDIRECT_URL=https://deploycenter.example.org
LOGIN_REDIRECT_URL_FAILURE=https://deploycenter.example.org
LOGOUT_REDIRECT_URL=https://deploycenter.example.org
```

These variables use the `DJANGO_` prefix: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`,
`DJANGO_CSRF_TRUSTED_ORIGINS` and `DJANGO_ADMIN_URL`. The other variables use their bare name.

In the OIDC provider, register these URIs for the client:

| URI | Value |
|-----|-------|
| Redirect URI | `https://<host>/api/v1.0/callback/` |
| Post-logout redirect URI | `https://<host>/api/v1.0/logout-callback/` |

To refuse the logins without a second factor, set `OIDC_REQUIRE_MFA=True`. Use a provider that
supports the `acr` claim. See the upstream
[authentication guide](https://github.com/suiteterritoriale/deploycenter/blob/main/docs/authentication.md).

## Frontend Environment

The frontend Caddy reads these variables. Set them as lines in `st_deploycenter_frontend_env`:

```text
DEPLOYCENTER_BACKEND_SERVER=deploycenter-backend:8000
DJANGO_ADMIN_URL=admin
DEPLOYCENTER_TRUSTED_PROXIES=203.0.113.0/24
DEPLOYCENTER_ADMIN_IP_ALLOWLIST=198.51.100.0/24
```

| Variable | Default | Description |
|----------|---------|-------------|
| `DEPLOYCENTER_BACKEND_SERVER` | `localhost:8000` | **Required.** Address of the backend. Set `deploycenter-backend:8000`. |
| `DJANGO_ADMIN_URL` | `admin` | Django admin path, without slashes. Set the same value in the backend env. |
| `DEPLOYCENTER_ADMIN_IP_ALLOWLIST` | `0.0.0.0/0 ::/0` | Space-separated CIDR list of client IPs allowed on the admin URL. Caddy answers 403 to the others. |
| `DEPLOYCENTER_TRUSTED_PROXIES` | _(empty)_ | Space-separated CIDR list of upstream proxies whose `X-Forwarded-For` sets the client IP. Empty: the TCP peer is the client. |

Follow these rules:

- If you set `DEPLOYCENTER_ADMIN_IP_ALLOWLIST`, add your own administration network. When the list
  does not include it, you lose access to the Django admin.
- Do not set `DEPLOYCENTER_ADMIN_IP_ALLOWLIST` to an empty value. An empty list denies every admin
  request. Remove the line to allow all.
- Behind a load balancer, set `DEPLOYCENTER_TRUSTED_PROXIES` to its range. When you do not,
  Caddy uses the load balancer IP as the client IP, and the admin allowlist does not work.
- Set `DJANGO_ADMIN_URL` to the same value in the backend env and in the frontend env.

Only the active staff users that are also superusers can use the Django admin.

## Data & Volumes

The deploycenter application is stateless: it stores data in an external PostgreSQL database. No
persistent bind mounts are needed.

## Database Migrations

The role runs `python manage.py migrate` via `podman-compose run` after deployment. This task
has `run_once: true`, which limits execution to one host per Ansible batch. When `serial:` is
used, each host is its own batch, so `run_once: true` does **not** prevent migrations from
running on every host. Set `st_deploycenter_backend_run_migrations: false` on all hosts except the
first to avoid duplicate migrations. For example:

```yaml
st_deploycenter_backend_run_migrations: "{{ true if inventory_hostname == ansible_play_hosts_all[0] else false }}"
```

## Custom Environment

You can either:

- Set `st_deploycenter_backend_env` / `st_deploycenter_frontend_env` to provide env content inline.
- Set the matching `_env_template` variable to use a custom template.

## First Deploy

Create a superuser once, after the first deploy:

```bash
sudo -iu deploycenter
podman-compose -f /opt/deploycenter/deploycenter/compose.yaml run --rm backend python manage.py createsuperuser --email admin@example.org --password '<password>'
```

## Bootstrap with st-cli

`st-cli bootstrap` prompts for the Deploy Center settings: the domain, the database, `REDIS_URL`,
the identity provider, and cadvisor. Deploy Center has no S3 storage, sends no email and has no
worker, so `st-cli` does not ask for them. See
[00-getting-started/01-st-cli.md](../00-getting-started/01-st-cli.md) for general st-cli usage.

## Troubleshooting

```bash
ssh <host>
sudo -iu deploycenter

# Service lifecycle
systemctl --user status deploycenter.service
systemctl --user start deploycenter.service
systemctl --user stop deploycenter.service

# Logs
journalctl --user -u deploycenter.service -f
journalctl --user -u deploycenter.service --since today

# Containers
podman-compose -f /opt/deploycenter/deploycenter/compose.yaml ps
```
