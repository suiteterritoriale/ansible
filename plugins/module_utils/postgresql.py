# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import traceback

from ansible.module_utils.basic import missing_required_lib

try:
    import psycopg2
except ImportError:
    psycopg2 = None
    PSYCOPG2_IMPORT_ERROR = traceback.format_exc()
else:
    PSYCOPG2_IMPORT_ERROR = None


def connection_argument_spec():
    return dict(
        login_db=dict(type="str", default="postgres"),
        login_user=dict(type="str", default="postgres"),
        login_unix_socket=dict(type="str", default="/var/run/postgresql"),
        login_port=dict(type="int", default=5432),
    )


def connect(module, autocommit=False):
    if psycopg2 is None:
        module.fail_json(msg=missing_required_lib("psycopg2"), exception=PSYCOPG2_IMPORT_ERROR)
    params = module.params
    try:
        connection = psycopg2.connect(
            host=params["login_unix_socket"],
            port=params["login_port"],
            dbname=params["login_db"],
            user=params["login_user"],
            # An SQL_ASCII database would otherwise reject non-ASCII values.
            client_encoding="UTF8",
        )
    except psycopg2.Error as err:
        module.fail_json(
            msg=f"Cannot connect to the database {params['login_db']} as {params['login_user']}"
            f" on {params['login_unix_socket']}, port {params['login_port']}: {str(err).strip()}"
        )
    connection.autocommit = True
    # A database owner must not shadow pg_catalog objects. A committed session SET survives a rollback, and RESET can undo it.
    query(connection, "SET search_path TO pg_catalog")
    connection.autocommit = autocommit
    return connection


def quote_ident(name):
    """Quote an SQL identifier. In a statement with parameters, the caller must also double each C(%)."""
    if "\0" in name:
        raise ValueError("An SQL identifier cannot contain a NUL character.")
    return '"' + name.replace('"', '""') + '"'


def query(connection, sql, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        if cursor.description is None:
            return []
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def server_version(connection):
    return connection.server_version
