# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from types import SimpleNamespace

import pytest

from ansible_collections.suitenumerique.st.plugins.module_utils import postgresql


class Failure(Exception):
    pass


class FakeModule:
    params = {"login_db": "postgres", "login_user": "postgres", "login_unix_socket": "/run/pg", "login_port": 5432}

    def fail_json(self, **kwargs):
        raise Failure(kwargs["msg"])


class FakeCursor:
    def __init__(self, columns, rows):
        self.description = [(column,) for column in columns] if columns else None
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params):
        self.executed = (sql, params)

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self):
        self.autocommit = False
        self.statements = []

    def cursor(self):
        connection = self

        class Cursor(FakeCursor):
            def execute(self, sql, params):
                connection.statements.append((sql, connection.autocommit))

        return Cursor(None, None)


def fake_driver(connect):
    return SimpleNamespace(connect=connect, Error=RuntimeError)


def test_connection_argument_spec():
    spec = postgresql.connection_argument_spec()

    assert {name: option["default"] for name, option in spec.items()} == {
        "login_db": "postgres",
        "login_user": "postgres",
        "login_unix_socket": "/var/run/postgresql",
        "login_port": 5432,
    }


@pytest.mark.parametrize("autocommit", [False, True])
def test_connect(monkeypatch, autocommit):
    calls = []

    def connect(**kwargs):
        calls.append(kwargs)
        return FakeConnection()

    monkeypatch.setattr(postgresql, "psycopg2", fake_driver(connect))

    assert postgresql.connect(FakeModule(), autocommit=autocommit).autocommit is autocommit
    assert calls == [{"host": "/run/pg", "port": 5432, "dbname": "postgres", "user": "postgres", "client_encoding": "UTF8"}]


@pytest.mark.parametrize("autocommit", [False, True])
def test_connect_sets_the_search_path(monkeypatch, autocommit):
    monkeypatch.setattr(postgresql, "psycopg2", fake_driver(lambda **kwargs: FakeConnection()))

    connection = postgresql.connect(FakeModule(), autocommit=autocommit)

    # The SET runs with autocommit, so a rollback cannot undo it.
    assert connection.statements == [("SET search_path TO pg_catalog", True)]
    assert connection.autocommit is autocommit


def test_connect_failure(monkeypatch):
    def connect(**kwargs):
        raise RuntimeError("no server\n")

    monkeypatch.setattr(postgresql, "psycopg2", fake_driver(connect))

    with pytest.raises(Failure, match="Cannot connect to the database postgres .*: no server"):
        postgresql.connect(FakeModule())


def test_connect_without_psycopg2(monkeypatch):
    monkeypatch.setattr(postgresql, "psycopg2", None)
    monkeypatch.setattr(postgresql, "PSYCOPG2_IMPORT_ERROR", "traceback")

    with pytest.raises(Failure, match="psycopg2"):
        postgresql.connect(FakeModule())


@pytest.mark.parametrize(
    ("name", "quoted"),
    [("app", '"app"'), ("App", '"App"'), ('a"b', '"a""b"'), ('"; DROP ROLE x; --', '"""; DROP ROLE x; --"'), ("é%", '"é%"')],
)
def test_quote_ident(name, quoted):
    assert postgresql.quote_ident(name) == quoted


def test_quote_ident_rejects_nul():
    with pytest.raises(ValueError, match="NUL"):
        postgresql.quote_ident("a\0b")


def test_query_returns_dicts():
    cursor = FakeCursor(["a", "b"], [(1, 2), (3, 4)])
    connection = SimpleNamespace(cursor=lambda: cursor)

    assert postgresql.query(connection, "SELECT %s", (1,)) == [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
    assert cursor.executed == ("SELECT %s", (1,))


def test_query_without_rows():
    connection = SimpleNamespace(cursor=lambda: FakeCursor(None, None))

    assert postgresql.query(connection, "CREATE ROLE x") == []


def test_server_version():
    assert postgresql.server_version(SimpleNamespace(server_version=170002)) == 170002
