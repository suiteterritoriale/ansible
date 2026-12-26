#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: postgresql_ext
short_description: Create a PostgreSQL extension
description:
  - This module creates an extension in the database O(login_db) when the database does not have it.
  - The module does not update or remove an extension.
  - The module installs the extension in the schema that the extension sets, or else in C(public).
  - The module ignores the C(search_path) setting of the database.
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
extends_documentation_fragment: suitenumerique.st.postgresql
options:
  name:
    description: The name of the extension.
    type: str
    required: true
notes:
  - The owner of the database can create objects in C(public), and the extension script runs as O(login_user).
    Install only extensions with scripts that are safe in this case, for example the contrib extensions.
attributes:
  check_mode:
    description: In check mode, the module reports the change and does not change the server.
    support: full
  diff_mode:
    description: The module does not show a diff.
    support: none
"""

EXAMPLES = r"""
- name: Create the unaccent extension
  suitenumerique.st.postgresql_ext:
    name: unaccent
    login_db: docs
  become: true
  become_user: postgres
"""

RETURN = r"""
name:
  description: The name of the extension.
  returned: always
  type: str
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.suitenumerique.st.plugins.module_utils import postgresql as pg


def main():
    module = AnsibleModule(
        argument_spec=dict(pg.connection_argument_spec(), name=dict(type="str", required=True)),
        supports_check_mode=True,
    )
    name = module.params["name"]
    connection = pg.connect(module, autocommit=True)
    changed = not pg.query(connection, "SELECT 1 FROM pg_catalog.pg_extension WHERE extname = %s", (name,))
    if changed and not module.check_mode:
        try:
            # The database owner controls the default search_path, so it must not select the schema of the script.
            pg.query(connection, "SET search_path TO public")
            pg.query(connection, f"CREATE EXTENSION {pg.quote_ident(name)}")
        except Exception as e:
            module.fail_json(msg=f"Cannot create the extension {name}: {str(e).strip()}")
    module.exit_json(changed=changed, name=name)


if __name__ == "__main__":
    main()
