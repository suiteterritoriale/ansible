#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: postgresql_membership
short_description: Grant PostgreSQL group roles to roles
description:
  - This module grants each group role to each target role that is not a direct member of the group role.
  - The module never revokes a membership.
  - All the roles must exist before the task.
  - In check mode, a missing role causes a warning, and the module reports its memberships as granted.
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
extends_documentation_fragment:
  - suitenumerique.st.postgresql
options:
  groups:
    description: The group roles to grant.
    type: list
    elements: str
    required: true
  target_roles:
    description: The roles that become members of the group roles.
    type: list
    elements: str
    required: true
attributes:
  check_mode:
    description: In check mode, the module reads the memberships and writes nothing.
    support: full
  diff_mode:
    description: The module does not show a diff.
    support: none
"""

EXAMPLES = r"""
- name: Let the application role read all data
  suitenumerique.st.postgresql_membership:
    groups:
      - pg_read_all_data
    target_roles:
      - app
  become: true
  become_user: postgres
"""

RETURN = r"""
granted:
  description: The memberships that the module granted, or grants outside check mode.
  returned: success
  type: list
  elements: dict
  sample: [{"group": "pg_read_all_data", "role": "app"}]
  contains:
    group:
      description: The group role.
      type: str
    role:
      description: The new member.
      type: str
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.suitenumerique.st.plugins.module_utils.postgresql import (
    connect,
    connection_argument_spec,
    query,
    quote_ident,
)


def missing_roles(connection, names):
    rows = query(connection, "SELECT rolname FROM pg_catalog.pg_roles WHERE rolname = ANY(%s)", (names,))
    found = {row["rolname"] for row in rows}
    return [name for name in names if name not in found]


def missing_memberships(connection, groups, target_roles):
    sql = (
        "SELECT 1 FROM pg_catalog.pg_auth_members m"
        " JOIN pg_catalog.pg_roles g ON g.oid = m.roleid"
        " JOIN pg_catalog.pg_roles r ON r.oid = m.member"
        " WHERE g.rolname = %s AND r.rolname = %s"
    )
    return [
        {"group": group, "role": role}
        for group in dict.fromkeys(groups)
        for role in dict.fromkeys(target_roles)
        if not query(connection, sql, (group, role))
    ]


def main():
    module = AnsibleModule(
        argument_spec=dict(
            groups=dict(type="list", elements="str", required=True),
            target_roles=dict(type="list", elements="str", required=True),
            **connection_argument_spec(),
        ),
        supports_check_mode=True,
    )
    groups = module.params["groups"]
    target_roles = module.params["target_roles"]

    connection = connect(module)
    try:
        missing = missing_roles(connection, list(dict.fromkeys(groups + target_roles)))
        if missing:
            message = f"These roles do not exist: {', '.join(missing)}."
            if not module.check_mode:
                module.fail_json(msg=message)
            # An earlier task can create these roles outside check mode.
            module.warn(message)
        granted = missing_memberships(connection, groups, target_roles)
        if granted and not module.check_mode:
            for pair in granted:
                query(connection, f"GRANT {quote_ident(pair['group'])} TO {quote_ident(pair['role'])}")
            connection.commit()
    except Exception as err:
        module.fail_json(msg=f"Cannot grant the memberships: {str(err).strip()}")
    finally:
        connection.close()
    module.exit_json(changed=bool(granted), granted=granted)


if __name__ == "__main__":
    main()
