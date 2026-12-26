# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from contextlib import contextmanager

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import postgresql_db

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


ENCODINGS = {"utf8": "UTF8", "UTF8": "UTF8", "latin1": "LATIN1"}
DATABASE = {"owner": "docs", "encoding": "UTF8", "lc_collate": "C", "lc_ctype": "C"}


class Server:
    def __init__(self):
        self.database = None
        self.writes = []
        self.error = None

    def query(self, connection, sql, params=None):
        if "pg_char_to_encoding" in sql:
            return [{"encoding": ENCODINGS.get(params[0], "")}]
        if sql.startswith("SELECT"):
            return [self.database] if self.database else []
        if self.error:
            raise RuntimeError(self.error)
        self.writes.append((sql, params))
        return []


@pytest.fixture
def server(monkeypatch):
    fake = Server()
    monkeypatch.setattr(postgresql_db.pg, "connect", lambda module, autocommit=False: object())
    monkeypatch.setattr(postgresql_db.pg, "query", fake.query)
    return fake


@pytest.fixture
def run(server, capsys):
    def run(check_mode=False, **params):
        with patch_module_args(dict({"name": "docs"}, **params, _ansible_check_mode=check_mode)), pytest.raises(SystemExit):
            postgresql_db.main()
        return json.loads(capsys.readouterr().out)

    return run


def test_create(run, server):
    assert run()["changed"] is True
    assert server.writes == [('CREATE DATABASE "docs"', None)]


def test_create_with_all_options(run, server):
    run(name="My-%db", owner="docs", template="template0", encoding="utf8", lc_collate="C", lc_ctype="fr_FR.UTF-8")

    assert server.writes == [
        ('CREATE DATABASE "My-%%db" OWNER "docs" TEMPLATE "template0" ENCODING %s LC_COLLATE %s LC_CTYPE %s', ("utf8", "C", "fr_FR.UTF-8"))
    ]


def test_percent_name_without_literals(run, server):
    run(name="a%b")

    assert server.writes == [('CREATE DATABASE "a%b"', None)]


def test_no_change(run, server):
    server.database = DATABASE

    assert run(owner="docs", encoding="utf8", lc_collate="C", lc_ctype="C", template="template0")["changed"] is False
    assert server.writes == []


@pytest.mark.parametrize("stored,wanted", [("C", "POSIX"), ("POSIX", "C")])
def test_posix_equals_c(run, server, stored, wanted):
    server.database = dict(DATABASE, lc_collate=stored, lc_ctype=stored)

    assert run(lc_collate=wanted, lc_ctype=wanted)["changed"] is False


def test_owner_change(run, server):
    server.database = DATABASE

    assert run(owner="other")["changed"] is True
    assert server.writes == [('ALTER DATABASE "docs" OWNER TO "other"', None)]


@pytest.mark.parametrize("option,value", [("encoding", "latin1"), ("lc_collate", "fr_FR.UTF-8"), ("lc_ctype", "fr_FR.UTF-8")])
def test_mismatch_fails_before_the_owner_change(run, server, option, value):
    server.database = DATABASE

    result = run(owner="other", **{option: value})

    assert result["failed"] is True
    assert option in result["msg"]
    assert server.writes == []


def test_unknown_encoding(run, server):
    assert run(encoding="nonsense")["msg"] == "The server does not know the encoding nonsense."
    assert server.writes == []


@pytest.mark.parametrize("database", [None, DATABASE])
def test_check_mode(run, server, database):
    server.database = database

    assert run(check_mode=True, owner="other")["changed"] is True
    assert server.writes == []


def test_server_error(run, server):
    server.error = "permission denied\n"

    assert run()["msg"] == "Cannot change the database docs: permission denied"
