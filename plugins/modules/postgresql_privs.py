#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: postgresql_privs
short_description: Grant table privileges to a PostgreSQL role
description:
  - This module grants table privileges to one role, in the database O(login_db).
  - With O(type=table), it grants the privileges on all the tables, views and foreign tables of a schema.
  - With O(type=default_privs), it grants the privileges on the tables that O(target_role) creates later in a schema.
  - The module compares only the direct grants of the role. It ignores inherited privileges and C(PUBLIC) privileges.
  - The module does not revoke privileges.
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
extends_documentation_fragment: suitenumerique.st.postgresql
options:
  role:
    description: The role that receives the privileges.
    type: str
    required: true
  privs:
    description:
      - The table privileges. The module ignores the letter case.
      - The values are C(SELECT), C(INSERT), C(UPDATE), C(DELETE), C(TRUNCATE), C(REFERENCES), C(TRIGGER), C(MAINTAIN) and C(ALL).
      - C(MAINTAIN) needs PostgreSQL 17 or later.
      - A string with commas is also a valid list.
    type: list
    elements: str
    required: true
  schema:
    description: The schema.
    type: str
    default: public
  type:
    description: The kind of grant.
    type: str
    choices: [table, default_privs]
    required: true
  target_role:
    description:
      - The role whose new tables get the default privileges.
      - Required when O(type=default_privs).
    type: str
attributes:
  check_mode:
    description: In check mode, the module reports the change and does not change the server.
    support: full
  diff_mode:
    description: The module does not show a diff.
    support: none
"""

EXAMPLES = r"""
- name: Let the reader role read the tables
  suitenumerique.st.postgresql_privs:
    role: reader
    privs: SELECT
    type: table
    login_db: docs
  become: true
  become_user: postgres

- name: Let the reader role read the new tables of the docs role
  suitenumerique.st.postgresql_privs:
    role: reader
    privs: SELECT
    type: default_privs
    target_role: docs
    login_db: docs
  become: true
  become_user: postgres
"""

RETURN = r"""
privs:
  description: The privileges that the module compared, with C(ALL) expanded.
  returned: success
  type: list
  elements: str
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.suitenumerique.st.plugins.module_utils import postgresql as pg

PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")


def expand_privileges(privs, version):
    """Return the validated privileges, in a fixed order. Raise ValueError for an unknown privilege."""
    available = PRIVILEGES + (("MAINTAIN",) if version >= 170000 else ())
    wanted = {priv.strip().upper() for priv in privs}
    unknown = sorted(wanted - set(available) - {"ALL"})
    if unknown or not wanted:
        raise ValueError(f"Invalid table privileges: {', '.join(unknown) or 'the list is empty'}. Valid values: {', '.join(available)}, ALL.")
    return [priv for priv in available if "ALL" in wanted or priv in wanted]


def find_oid(module, connection, sql, kind, name):
    rows = pg.query(connection, sql, (name,))
    if not rows:
        module.fail_json(msg=f"The {kind} {name} does not exist.")
    return rows[0]["oid"]


def role_oid(module, connection, name):
    return find_oid(module, connection, "SELECT oid FROM pg_catalog.pg_roles WHERE rolname = %s", "role", name)


def tables_lack_privileges(connection, schema_oid, grantee_oid, privs):
    # A NULL relacl means the default privileges of the owner.
    rows = pg.query(
        connection,
        "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_class c CROSS JOIN pg_catalog.unnest(%s::pg_catalog.text[]) AS wanted(priv)"
        " WHERE c.relnamespace = %s::pg_catalog.oid AND c.relkind IN ('r', 'p', 'v', 'm', 'f')"
        " AND NOT EXISTS (SELECT 1 FROM pg_catalog.aclexplode(coalesce(c.relacl, pg_catalog.acldefault('r', c.relowner))) a"
        " WHERE a.grantee = %s::pg_catalog.oid AND a.privilege_type = wanted.priv)) AS missing",
        (privs, schema_oid, grantee_oid),
    )
    return rows[0]["missing"]


def defaults_lack_privileges(connection, schema_oid, grantee_oid, target_oid, privs):
    rows = pg.query(
        connection,
        "SELECT a.privilege_type FROM pg_catalog.pg_default_acl d CROSS JOIN LATERAL pg_catalog.aclexplode(d.defaclacl) a"
        " WHERE d.defaclrole = %s::pg_catalog.oid AND d.defaclnamespace = %s::pg_catalog.oid AND d.defaclobjtype = 'r'"
        " AND a.grantee = %s::pg_catalog.oid",
        (target_oid, schema_oid, grantee_oid),
    )
    return bool(set(privs) - {row["privilege_type"] for row in rows})


def grant_statement(params, privs):
    schema = pg.quote_ident(params["schema"])
    grantee = pg.quote_ident(params["role"])
    if params["type"] == "table":
        return f"GRANT {', '.join(privs)} ON ALL TABLES IN SCHEMA {schema} TO {grantee}"
    target = pg.quote_ident(params["target_role"])
    return f"ALTER DEFAULT PRIVILEGES FOR ROLE {target} IN SCHEMA {schema} GRANT {', '.join(privs)} ON TABLES TO {grantee}"


def main():
    module = AnsibleModule(
        argument_spec=dict(
            pg.connection_argument_spec(),
            role=dict(type="str", required=True),
            privs=dict(type="list", elements="str", required=True),
            schema=dict(type="str", default="public"),
            type=dict(type="str", choices=["table", "default_privs"], required=True),
            target_role=dict(type="str"),
        ),
        required_if=[("type", "default_privs", ("target_role",))],
        supports_check_mode=True,
    )
    p = module.params
    connection = pg.connect(module, autocommit=True)
    try:
        privs = expand_privileges(p["privs"], pg.server_version(connection))
    except ValueError as e:
        module.fail_json(msg=str(e))

    grantee_oid = role_oid(module, connection, p["role"])
    schema_oid = find_oid(module, connection, "SELECT oid FROM pg_catalog.pg_namespace WHERE nspname = %s", "schema", p["schema"])
    if p["type"] == "table":
        lack_privileges, check_args = tables_lack_privileges, (schema_oid, grantee_oid, privs)
    else:
        target_oid = role_oid(module, connection, p["target_role"])
        lack_privileges, check_args = defaults_lack_privileges, (schema_oid, grantee_oid, target_oid, privs)
    changed = lack_privileges(connection, *check_args)

    if changed and not module.check_mode:
        try:
            pg.query(connection, grant_statement(p, privs))
        except Exception as e:
            module.fail_json(msg=f"Cannot grant the privileges to the role {p['role']}: {str(e).strip()}")
        # PostgreSQL sends only a warning when the login user cannot grant a privilege.
        if lack_privileges(connection, *check_args):
            module.fail_json(
                msg=f"PostgreSQL did not grant all the privileges to the role {p['role']}."
                f" The login user {p['login_user']} probably does not have the grant option or the ownership."
            )
    module.exit_json(changed=changed, privs=privs)


if __name__ == "__main__":
    main()
