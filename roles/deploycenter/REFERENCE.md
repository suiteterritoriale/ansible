<!-- BEGIN_ANSIBLE_DOCS -->
# Ansible Role: suitenumerique.st.deploycenter
Version: 0.8.2
This role deploys the Deploy Center application from La Suite Territoriale on a rootless podman base on Debian systems.

Tags: suiteterritoriale, system

## Requirements

| Platform | Versions |
| -------- | -------- |
| Debian | trixie |

## Role Arguments

### Entrypoint: main

Installs and configures the Deploy Center application from La Suite Territoriale on Debian systems.

|Option|Description|Type|Required|Default|
|---|---|---|---|---|
| st_deploycenter_public_host | The public hostname used to access the deploycenter application. | str | no |  |
| st_deploycenter_uid | UID of the `deploycenter` user, used for the podman role. | int | no | `1112` |
| st_deploycenter_gid | GID of the `deploycenter` group, used for the podman role. | int | no | `{{ st_deploycenter_uid }}` |
| st_deploycenter_registries | Optional private container registries to login the `deploycenter` user onto. | list of `dict` | no |  |
| st_deploycenter_frontend_image | Image repository for the deploycenter frontend. | str | no | `ghcr.io/suiteterritoriale/deploycenter-frontend` |
| st_deploycenter_backend_image | Image repository for the deploycenter backend. | str | no | `ghcr.io/suiteterritoriale/deploycenter-backend` |
| st_deploycenter_tag | Tag of the deploycenter images to deploy. Deploy Center has no release yet, so the default is the mutable `main` tag. Do not pin `main` by digest: the upstream CI deletes untagged images. | str | no | `main` |
| st_deploycenter_enabled | Triggers the installation of the deploycenter application. | bool | no | `False` |
| st_deploycenter_dir | Remote path to the base directory for deploycenter app. | str | no | `/opt/deploycenter/deploycenter` |
| st_deploycenter_port | The host published port for the deploycenter frontend. | str | no | `51200` |
| st_deploycenter_rollback_enabled | Whether or not to trigger the rollback tasks if the deploycenter deployment fails. | bool | no | `False` |
| st_deploycenter_compose_template | Local path to the custom template to use for deploycenter compose file. | str | no | `deploycenter/compose.yaml.j2` |
| st_deploycenter_frontend_env_template | Local path to the custom template to use for deploycenter frontend env file. | str | no | `deploycenter/frontend_env.j2` |
| st_deploycenter_frontend_env | Content of the default frontend_env_template, not used if st_deploycenter_frontend_env_template is defined. The frontend is a Caddy server. Set DEPLOYCENTER_BACKEND_SERVER=deploycenter-backend:8000. The other keys are optional: DJANGO_ADMIN_URL, DEPLOYCENTER_ADMIN_IP_ALLOWLIST and DEPLOYCENTER_TRUSTED_PROXIES. | str | no |  |
| st_deploycenter_backend_env_template | Local path to the custom template to use for deploycenter backend env file. | str | no | `deploycenter/backend_env.j2` |
| st_deploycenter_backend_env | Content of the default backend_env_template, not used if st_deploycenter_backend_env_template is defined. | str | no |  |
| st_deploycenter_backend_run_migrations | Whether to run the database migrations on deploy. | bool | no | `True` |
| st_deploycenter_cadvisor_enabled | Triggers the installation of the cadvisor container, a Prometheus-compliant containers monitoring tool. | bool | no | `False` |
| st_deploycenter_cadvisor_image | Image repository for the cadvisor container. | str | no | `ghcr.io/google/cadvisor` |
| st_deploycenter_cadvisor_tag | Tag of the cadvisor docker image to deploy. | str | no | `v0.61.1` |
| st_deploycenter_cadvisor_port | The host published port of the cadvisor container. | str | no | `127.0.0.1:51299` |

## Dependencies

None.

## Example Playbook

```yaml
- hosts: all
  tasks:
    - name: Importing role: suitenumerique.st.deploycenter
      ansible.builtin.import_role:
        name: suitenumerique.st.deploycenter
      vars:
```

## License

MIT

## Author and Project Information

La Suite territoriale @ Agence Nationale de la Cohésion des Territoires

Issues: [tracker](https://github.com/suiteterritoriale/ansible/issues)
<!-- END_ANSIBLE_DOCS -->
