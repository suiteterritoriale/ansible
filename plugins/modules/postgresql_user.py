#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: postgresql_user
short_description: Create or update a PostgreSQL role
description:
  - This module creates a role, or changes the role when it differs from the options.
  - The module changes only the properties that the options define. It does not remove a role.
  - A new role has the defaults of C(CREATE USER), so it can log in unless the flags contain V(NOLOGIN).
  - The module computes the SCRAM-SHA-256 verifier on the target. It never sends a plain text password to the server.
  - With O(password), O(login_user) must be a superuser, because the module reads C(pg_authid).
  - Before it writes a password, the module disables the statement logging for its transaction.
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
extends_documentation_fragment:
  - suitenumerique.st.postgresql
options:
  name:
    description: The name of the role.
    type: str
    required: true
  password:
    description:
      - The password in plain text, or a C(SCRAM-SHA-256) or C(md5) verifier.
      - The module keeps a stored C(SCRAM-SHA-256) verifier that matches the plain text password.
      - The module replaces a stored C(md5) verifier with a C(SCRAM-SHA-256) verifier of the plain text password.
      - The module compares a verifier in this option with the stored verifier as text.
      - The value must not be empty, and must not contain a NUL character.
    type: str
  role_attr_flags:
    description:
      - A comma-separated list of role attributes.
      - The attributes are V(SUPERUSER), V(CREATEDB), V(CREATEROLE), V(INHERIT), V(LOGIN), V(REPLICATION)
        and V(BYPASSRLS). The prefix V(NO) removes an attribute, for example V(NOLOGIN).
    type: str
    default: ""
  conn_limit:
    description: The maximum number of connections of the role. V(-1) removes the limit.
    type: int
  expires:
    description: The time when the password expires, as a timestamp that PostgreSQL accepts, or V(infinity).
    type: str
attributes:
  check_mode:
    description: In check mode, the module reads the role and writes nothing.
    support: full
  diff_mode:
    description: The module does not show a diff.
    support: none
"""

EXAMPLES = r"""
- name: Create a role that can log in
  suitenumerique.st.postgresql_user:
    name: app
    password: "{{ app_password }}"
    role_attr_flags: LOGIN
    conn_limit: 20
  become: true
  become_user: postgres
  no_log: true

- name: Remove the right to log in
  suitenumerique.st.postgresql_user:
    name: former
    role_attr_flags: NOLOGIN
  become: true
  become_user: postgres
"""

RETURN = r"""
name:
  description: The name of the role.
  returned: success
  type: str
"""

import base64
import hashlib
import hmac
import re
import stringprep
import unicodedata

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.suitenumerique.st.plugins.module_utils.postgresql import (
    connect,
    connection_argument_spec,
    query,
    quote_ident,
)

ROLE_ATTRIBUTES = {
    "SUPERUSER": "rolsuper",
    "CREATEDB": "rolcreatedb",
    "CREATEROLE": "rolcreaterole",
    "INHERIT": "rolinherit",
    "LOGIN": "rolcanlogin",
    "REPLICATION": "rolreplication",
    "BYPASSRLS": "rolbypassrls",
}

SCRAM_VERIFIER = re.compile(
    r"SCRAM-SHA-256\$([1-9][0-9]{0,8})"
    r":((?=[A-Za-z0-9+/])(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?)"
    r"\$([A-Za-z0-9+/]{43}=):([A-Za-z0-9+/]{43}=)"
)
MD5_VERIFIER = re.compile(r"md5[0-9a-f]{32}")

SASLPREP_PROHIBITED = (
    stringprep.in_table_a1,
    stringprep.in_table_c12,
    stringprep.in_table_c21_c22,
    stringprep.in_table_c3,
    stringprep.in_table_c4,
    stringprep.in_table_c5,
    stringprep.in_table_c6,
    stringprep.in_table_c7,
    stringprep.in_table_c8,
    stringprep.in_table_c9,
)


def parse_role_attr_flags(flags):
    attributes = {}
    for flag in (item.strip().upper() for item in flags.split(",")):
        if not flag:
            continue
        enabled = not (flag.startswith("NO") and flag[2:] in ROLE_ATTRIBUTES)
        attribute = flag if enabled else flag[2:]
        if attribute not in ROLE_ATTRIBUTES:
            raise ValueError(f"Unknown role attribute flag: {flag}.")
        if attributes.setdefault(attribute, enabled) != enabled:
            raise ValueError(f"The role attribute flags contain both {attribute} and NO{attribute}.")
    return attributes


def saslprep(password):
    """Prepare a password as PostgreSQL does: RFC 4013, or the unchanged password when RFC 4013 rejects it."""
    if password.isascii():
        return password
    mapped = "".join(
        " " if stringprep.in_table_c12(char) else char
        for char in password
        if stringprep.in_table_c12(char) or not stringprep.in_table_b1(char)
    )
    # Unlike RFC 4013, PostgreSQL checks the tables against the string before the normalization.
    if not mapped or any(table(char) for char in mapped for table in SASLPREP_PROHIBITED):
        return password
    if any(stringprep.in_table_d1(char) for char in mapped):
        if any(stringprep.in_table_d2(char) for char in mapped):
            return password
        if not (stringprep.in_table_d1(mapped[0]) and stringprep.in_table_d1(mapped[-1])):
            return password
    return unicodedata.normalize("NFKC", mapped)


def is_verifier(password):
    return bool(SCRAM_VERIFIER.fullmatch(password) or MD5_VERIFIER.fullmatch(password))


def scram_matches(password, verifier):
    match = SCRAM_VERIFIER.fullmatch(verifier)
    if not match:
        return False
    iterations = int(match.group(1))
    salt, stored_key, server_key = (base64.b64decode(match.group(i)) for i in (2, 3, 4))
    secret = saslprep(password).encode("utf-8", "surrogateescape")
    salted = hashlib.pbkdf2_hmac("sha256", secret, salt, iterations)
    client_key = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    stored_matches = hmac.compare_digest(hashlib.sha256(client_key).digest(), stored_key)
    server_matches = hmac.compare_digest(hmac.new(salted, b"Server Key", hashlib.sha256).digest(), server_key)
    return stored_matches and server_matches


def password_matches(password, stored):
    if stored is None:
        return False
    if is_verifier(password):
        return hmac.compare_digest(password.encode(), stored.encode())
    # An md5 verifier never matches a plain text password, so the module replaces it with a SCRAM verifier.
    return scram_matches(password, stored)


def encrypt(connection, password, name):
    from psycopg2.extensions import encrypt_password

    return encrypt_password(password, name, scope=connection, algorithm="scram-sha-256")


def find_changes(connection, params, attributes):
    """Return whether the role exists, and the clauses and parameters that CREATE USER or ALTER ROLE needs."""
    name = params["name"]
    rows = query(connection, "SELECT * FROM pg_catalog.pg_roles WHERE rolname = %s", (name,))
    role = rows[0] if rows else None
    clauses = []
    values = []

    for attribute, enabled in attributes.items():
        if role is None or role[ROLE_ATTRIBUTES[attribute]] != enabled:
            clauses.append(attribute if enabled else f"NO{attribute}")

    if params["conn_limit"] is not None and (role is None or role["rolconnlimit"] != params["conn_limit"]):
        clauses.append("CONNECTION LIMIT %s")
        values.append(params["conn_limit"])

    password = params["password"]
    if password is not None:
        stored = None
        if role is not None:
            sql = "SELECT rolpassword FROM pg_catalog.pg_authid WHERE rolname = %s"
            stored = query(connection, sql, (name,))[0]["rolpassword"]
        if not password_matches(password, stored):
            clauses.append("PASSWORD %s")
            values.append(password if is_verifier(password) else encrypt(connection, password, name))

    expires = params["expires"]
    if expires is not None:
        same = False
        if role is None:
            # An invalid value must fail before the write, also in check mode.
            query(connection, "SELECT %s::timestamptz", (expires,))
        else:
            # The server casts the value, so different spellings of one time compare as equal.
            sql = (
                "SELECT rolvaliduntil IS NOT DISTINCT FROM %s::timestamptz AS same"
                " FROM pg_catalog.pg_roles WHERE rolname = %s"
            )
            same = query(connection, sql, (expires, name))[0]["same"]
        if not same:
            clauses.append("VALID UNTIL %s")
            values.append(expires)

    return role is not None, clauses, values


def role_statement(exists, name, clauses, values):
    identifier = quote_ident(name)
    # psycopg2 reads a percent sign as a placeholder only when the statement has parameters.
    if values:
        identifier = identifier.replace("%", "%%")
    statement = f"{'ALTER ROLE' if exists else 'CREATE USER'} {identifier}"
    return " ".join([statement, *clauses])


def disable_statement_log(connection):
    # The statement contains the verifier, and the server log must not keep it.
    connection.commit()
    # The server selects a transaction for log_transaction_sample_rate at its start, so SET LOCAL is too late.
    query(connection, "SET log_transaction_sample_rate = 0")
    connection.commit()
    for setting in (
        "log_statement = 'none'",
        "log_min_error_statement = 'panic'",
        "log_min_duration_statement = -1",
        "log_min_duration_sample = -1",
    ):
        query(connection, f"SET LOCAL {setting}")


def error_message(err):
    # The full text of a server error can quote the statement, which contains the verifier.
    diag = getattr(err, "diag", None)
    return getattr(diag, "message_primary", None) or type(err).__name__


def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            password=dict(type="str", no_log=True),
            role_attr_flags=dict(type="str", default=""),
            conn_limit=dict(type="int"),
            expires=dict(type="str"),
            **connection_argument_spec(),
        ),
        supports_check_mode=True,
    )
    name = module.params["name"]
    password = module.params["password"]
    if password is not None:
        if not password:
            module.fail_json(msg="The password must not be empty.")
        if "\0" in password:
            module.fail_json(msg="The password must not contain a NUL character.")
        if password.startswith("SCRAM-SHA-256$") and not SCRAM_VERIFIER.fullmatch(password):
            module.fail_json(msg="The password starts as a SCRAM-SHA-256 verifier, but it is not a valid verifier.")
    conn_limit = module.params["conn_limit"]
    if conn_limit is not None and not -1 <= conn_limit <= 2**31 - 1:
        module.fail_json(msg="conn_limit must be between -1 and 2147483647.")
    try:
        attributes = parse_role_attr_flags(module.params["role_attr_flags"])
        quote_ident(name)
    except ValueError as err:
        module.fail_json(msg=str(err))

    connection = connect(module)
    try:
        exists, clauses, values = find_changes(connection, module.params, attributes)
        changed = not exists or bool(clauses)
        if changed and not module.check_mode:
            if "PASSWORD %s" in clauses:
                disable_statement_log(connection)
            query(connection, role_statement(exists, name, clauses, values), values or None)
            connection.commit()
    except Exception as err:
        module.fail_json(msg=f"Cannot create or update the role {name}: {error_message(err)}")
    finally:
        connection.close()
    module.exit_json(changed=changed, name=name)


if __name__ == "__main__":
    main()
