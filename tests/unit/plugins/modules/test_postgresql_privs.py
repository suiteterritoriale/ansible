# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from contextlib import contextmanager

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import postgresql_privs

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


TABLE_PRIVILEGES = ["SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"]


class Server:
    def __init__(self):
        self.version = 170000
        self.roles = {"reader": 10, "docs": 11}
        self.schemas = {"public": 20}
        self.missing_on_tables = False
        self.default_privs = []
        self.grant_ignored = False
        self.checks = 0
        self.writes = []

    def query(self, connection, sql, params=None):
        if "FROM pg_catalog.pg_roles" in sql:
            return [{"oid": self.roles[params[0]]}] if params[0] in self.roles else []
        if "FROM pg_catalog.pg_namespace" in sql:
            return [{"oid": self.schemas[params[0]]}] if params[0] in self.schemas else []
        if "pg_catalog.pg_class" in sql:
            self.checks += 1
            return [{"missing": self.missing_on_tables}]
        if "pg_catalog.pg_default_acl" in sql:
            self.checks += 1
            return [{"privilege_type": priv} for priv in self.default_privs]
        self.writes.append(sql)
        if not self.grant_ignored:
            self.missing_on_tables = False
            self.default_privs = TABLE_PRIVILEGES
        return []


@pytest.fixture
def server(monkeypatch):
    fake = Server()
    monkeypatch.setattr(postgresql_privs.pg, "connect", lambda module, autocommit=False: object())
    monkeypatch.setattr(postgresql_privs.pg, "query", fake.query)
    monkeypatch.setattr(postgresql_privs.pg, "server_version", lambda connection: fake.version)
    return fake


@pytest.fixture
def run(server, capsys):
    def run(check_mode=False, **params):
        args = dict({"role": "reader", "privs": "SELECT", "type": "table"}, **params)
        with patch_module_args(dict(args, _ansible_check_mode=check_mode)), pytest.raises(SystemExit):
            postgresql_privs.main()
        return json.loads(capsys.readouterr().out)

    return run


@pytest.mark.parametrize(
    "privs,version,expected",
    [
        (["select"], 170000, ["SELECT"]),
        (["INSERT", " select", "SELECT"], 170000, ["SELECT", "INSERT"]),
        (["ALL"], 160004, TABLE_PRIVILEGES),
        (["all", "SELECT"], 170000, TABLE_PRIVILEGES + ["MAINTAIN"]),
        (["MAINTAIN"], 170000, ["MAINTAIN"]),
    ],
)
def test_expand_privileges(privs, version, expected):
    assert postgresql_privs.expand_privileges(privs, version) == expected


@pytest.mark.parametrize(
    "privs,version",
    [([], 170000), ([""], 170000), (["USAGE"], 170000), (["SELECT; DROP TABLE t"], 170000), (["ALL", "nope"], 170000), (["MAINTAIN"], 160004)],
)
def test_invalid_privileges(privs, version):
    with pytest.raises(ValueError):
        postgresql_privs.expand_privileges(privs, version)


def test_invalid_privilege_writes_nothing(run, server):
    server.missing_on_tables = True

    assert run(privs="SELECT,EXECUTE")["failed"] is True
    assert server.writes == []


def test_comma_string_with_spaces(run, server):
    assert run(privs="SELECT, insert")["privs"] == ["SELECT", "INSERT"]


def test_table_grant(run, server):
    server.missing_on_tables = True

    assert run(privs="SELECT,INSERT")["changed"] is True
    assert server.writes == ['GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA "public" TO "reader"']


def test_table_no_change(run, server):
    assert run()["changed"] is False
    assert server.writes == []


def test_default_privs_grant(run, server):
    server.default_privs = ["SELECT"]

    assert run(type="default_privs", target_role="docs", privs="SELECT,INSERT")["changed"] is True
    assert server.writes == ['ALTER DEFAULT PRIVILEGES FOR ROLE "docs" IN SCHEMA "public" GRANT SELECT, INSERT ON TABLES TO "reader"']


def test_default_privs_no_change(run, server):
    server.default_privs = ["INSERT", "SELECT", "UPDATE"]

    assert run(type="default_privs", target_role="docs", privs="SELECT,INSERT")["changed"] is False
    assert server.writes == []


@pytest.mark.parametrize("params", [{"type": "table"}, {"type": "default_privs", "target_role": "docs"}])
def test_check_mode(run, server, params):
    server.missing_on_tables = True

    assert run(check_mode=True, **params)["changed"] is True
    assert server.writes == []
    assert server.checks == 1


@pytest.mark.parametrize("params", [{"type": "table"}, {"type": "default_privs", "target_role": "docs"}])
def test_ignored_grant_fails(run, server, params):
    server.missing_on_tables = True
    server.grant_ignored = True

    result = run(**params)

    assert result["failed"] is True
    assert "PostgreSQL did not grant all the privileges" in result["msg"]
    assert len(server.writes) == 1
    assert server.checks == 2


def test_default_privs_needs_target_role(run):
    assert "target_role" in run(type="default_privs")["msg"]


@pytest.mark.parametrize(
    "params,message",
    [
        ({"role": "nobody"}, "The role nobody does not exist."),
        ({"type": "default_privs", "target_role": "nobody"}, "The role nobody does not exist."),
        ({"schema": "nope"}, "The schema nope does not exist."),
    ],
)
def test_missing_object(run, server, params, message):
    assert run(**params)["msg"] == message
    assert server.writes == []
