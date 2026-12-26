#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: postgresql_db
short_description: Create a PostgreSQL database
description:
  - This module creates a database when the database does not exist.
  - When the database exists, the module changes the owner if the owner differs.
  - PostgreSQL cannot change the encoding or the locale of a database.
    The module fails when O(encoding), O(lc_collate) or O(lc_ctype) differs from the existing database.
  - The module does not remove a database.
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
extends_documentation_fragment: suitenumerique.st.postgresql
options:
  name:
    description: The name of the database.
    type: str
    required: true
  owner:
    description: The role that owns the database.
    type: str
  encoding:
    description: The encoding of the database, for example V(UTF8).
    type: str
  lc_collate:
    description:
      - The collation locale of the database.
      - The module compares this value with the existing value as text. V(POSIX) and V(C) are equal.
    type: str
  lc_ctype:
    description:
      - The character type locale of the database.
      - The module compares this value with the existing value as text. V(POSIX) and V(C) are equal.
    type: str
  template:
    description:
      - The template of the new database.
      - The module ignores this option when the database exists.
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
- name: Create a database
  suitenumerique.st.postgresql_db:
    name: docs
    owner: docs
  become: true
  become_user: postgres

- name: Create a database with a locale
  suitenumerique.st.postgresql_db:
    name: docs
    encoding: UTF8
    lc_collate: fr_FR.UTF-8
    lc_ctype: fr_FR.UTF-8
    template: template0
  become: true
  become_user: postgres
"""

RETURN = r"""
name:
  description: The name of the database.
  returned: always
  type: str
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.suitenumerique.st.plugins.module_utils import postgresql as pg


def find_database(connection, name):
    rows = pg.query(
        connection,
        "SELECT pg_catalog.pg_get_userbyid(datdba) AS owner, pg_catalog.pg_encoding_to_char(encoding) AS encoding,"
        " datcollate AS lc_collate, datctype AS lc_ctype FROM pg_catalog.pg_database WHERE datname = %s",
        (name,),
    )
    return rows[0] if rows else None


def canonical_encoding(connection, encoding):
    """Return the server name of an encoding, or an empty string when the server does not know it."""
    rows = pg.query(connection, "SELECT pg_catalog.pg_encoding_to_char(pg_catalog.pg_char_to_encoding(%s)) AS encoding", (encoding,))
    return rows[0]["encoding"]


def comparable(value):
    # PostgreSQL stores the locale POSIX as C.
    return "C" if value == "POSIX" else value


def mismatches(wanted, current):
    return [
        f"{key} is {current[key]}, not {wanted[key]}"
        for key in ("encoding", "lc_collate", "lc_ctype")
        if wanted[key] is not None and comparable(wanted[key]) != comparable(current[key])
    ]


def create_statement(params):
    sql = f"CREATE DATABASE {pg.quote_ident(params['name'])}"
    for option, keyword in (("owner", "OWNER"), ("template", "TEMPLATE")):
        if params[option] is not None:
            sql += f" {keyword} {pg.quote_ident(params[option])}"
    literals = [
        (keyword, params[option])
        for option, keyword in (("encoding", "ENCODING"), ("lc_collate", "LC_COLLATE"), ("lc_ctype", "LC_CTYPE"))
        if params[option] is not None
    ]
    if not literals:
        return sql, None
    # The driver reads each "%" as a placeholder when the statement has parameters.
    sql = sql.replace("%", "%%") + "".join(f" {keyword} %s" for keyword, value in literals)
    return sql, tuple(value for keyword, value in literals)


def execute(module, connection, sql, params=None):
    try:
        pg.query(connection, sql, params)
    except Exception as e:
        module.fail_json(msg=f"Cannot change the database {module.params['name']}: {str(e).strip()}")


def main():
    module = AnsibleModule(
        argument_spec=dict(
            pg.connection_argument_spec(),
            name=dict(type="str", required=True),
            owner=dict(type="str"),
            encoding=dict(type="str"),
            lc_collate=dict(type="str"),
            lc_ctype=dict(type="str"),
            template=dict(type="str"),
        ),
        supports_check_mode=True,
    )
    name = module.params["name"]
    owner = module.params["owner"]
    # CREATE DATABASE cannot run in a transaction.
    connection = pg.connect(module, autocommit=True)

    wanted = dict(module.params)
    if wanted["encoding"] is not None:
        wanted["encoding"] = canonical_encoding(connection, module.params["encoding"])
        if not wanted["encoding"]:
            module.fail_json(msg=f"The server does not know the encoding {module.params['encoding']}.")

    current = find_database(connection, name)
    if current is None:
        changed = True
        if not module.check_mode:
            execute(module, connection, *create_statement(module.params))
    else:
        differences = mismatches(wanted, current)
        if differences:
            module.fail_json(msg=f"PostgreSQL cannot change the existing database {name}: {', '.join(differences)}.")
        changed = owner is not None and owner != current["owner"]
        if changed and not module.check_mode:
            execute(module, connection, f"ALTER DATABASE {pg.quote_ident(name)} OWNER TO {pg.quote_ident(owner)}")
    module.exit_json(changed=changed, name=name)


if __name__ == "__main__":
    main()
