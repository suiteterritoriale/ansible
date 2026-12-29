#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: podman_login
short_description: Log in to a container registry with podman
description:
  - This module runs C(podman login) and writes the credentials to an auth file.
  - It sends the password on the standard input, so the process arguments never contain it.
  - It logs in with a copy of the auth file, and compares the copy with the auth file.
  - It reports a change when the content of the auth file changes.
  - It also reports a change when it removes permissions from an auth file that is more open than V(0600).
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
options:
  registry:
    description: The registry, for example C(ghcr.io).
    type: str
    required: true
  username:
    description: The user name on the registry.
    type: str
    required: true
  password:
    description: The password or the token.
    type: str
  secret:
    description: The name of a podman secret that contains the password.
    type: str
  authfile:
    description: The auth file that receives the credentials.
    type: path
    required: true
  executable:
    description: The podman executable.
    type: str
    default: podman
attributes:
  check_mode:
    description: In check mode, the module logs in with a copy of the auth file and keeps the auth file.
    support: full
  diff_mode:
    description: The module does not show a diff.
    support: none
notes:
  - Set C(no_log) on the task, because the module arguments contain the password.
"""

EXAMPLES = r"""
- name: Log in to ghcr.io
  suitenumerique.st.podman_login:
    registry: ghcr.io
    username: deploy
    password: "{{ registry_token }}"
    authfile: /opt/app/.config/containers/auth.json
  no_log: true
"""

RETURN = r"""
authfile:
  description: The path of the auth file.
  returned: always
  type: str
"""

import os
import shutil
import tempfile

from ansible.module_utils.basic import AnsibleModule


def read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def login_command(module, authfile):
    p = module.params
    cmd = [
        module.get_bin_path(p["executable"], required=True),
        "login",
        "--authfile",
        authfile,
        "--username",
        p["username"],
    ]
    if p["secret"]:
        cmd += ["--secret", p["secret"]]
    else:
        cmd.append("--password-stdin")
    cmd.append(p["registry"])
    return cmd


def login_into_copy(module, authfile, workdir):
    copy = os.path.join(workdir, "auth.json")
    if os.path.exists(authfile):
        shutil.copy2(authfile, copy)
        # copy2 keeps the mode, and podman must write to the copy.
        os.chmod(copy, 0o600)
    data = None if module.params["secret"] else module.params["password"]
    rc, out, err = module.run_command(login_command(module, copy), data=data, binary_data=False)
    if rc != 0:
        module.fail_json(msg=f"podman login to {module.params['registry']} failed.", rc=rc, stdout=out, stderr=err)
    return copy


def is_loose(path):
    return bool(os.stat(path).st_mode & 0o177)


def main():
    module = AnsibleModule(
        argument_spec=dict(
            registry=dict(type="str", required=True),
            username=dict(type="str", required=True),
            password=dict(type="str", no_log=True),
            secret=dict(type="str", no_log=False),
            authfile=dict(type="path", required=True),
            executable=dict(type="str", default="podman"),
        ),
        required_one_of=[("password", "secret")],
        mutually_exclusive=[("password", "secret")],
        supports_check_mode=True,
    )
    authfile = module.params["authfile"]
    parent = os.path.dirname(authfile) or "."
    if not os.path.isdir(parent):
        if module.check_mode:
            module.exit_json(changed=True, authfile=authfile)
        os.makedirs(parent, mode=0o700)

    workdir = tempfile.mkdtemp(dir=parent, prefix=".podman-login-")
    try:
        copy = login_into_copy(module, authfile, workdir)
        changed = read_bytes(copy) != read_bytes(authfile)
        if changed and not module.check_mode:
            # atomic_move gives a new file the umask mode, so set the mode and rename in place.
            os.chmod(copy, 0o600)
            os.replace(copy, authfile)
        elif not changed and os.path.exists(authfile) and is_loose(authfile):
            changed = True
            if not module.check_mode:
                # A new file could change the owner, so change the mode of the current file.
                try:
                    os.chmod(authfile, 0o600)
                except PermissionError:
                    # Another user owns the file, so only a new file can have this mode.
                    os.chmod(copy, 0o600)
                    os.replace(copy, authfile)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    module.exit_json(changed=changed, authfile=authfile)


if __name__ == "__main__":
    main()
