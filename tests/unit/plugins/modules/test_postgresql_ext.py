# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from contextlib import contextmanager

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import postgresql_ext

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


class Server:
    def __init__(self):
        self.extensions = set()
        self.statements = []
        self.writes = []
        self.error = None

    def query(self, connection, sql, params=None):
        self.statements.append(sql)
        if sql.startswith("SELECT"):
            return [{"found": 1}] if params[0] in self.extensions else []
        if self.error and sql.startswith("CREATE"):
            raise RuntimeError(self.error)
        self.writes.append(sql)
        return []


@pytest.fixture
def server(monkeypatch):
    fake = Server()
    monkeypatch.setattr(postgresql_ext.pg, "connect", lambda module, autocommit=False: object())
    monkeypatch.setattr(postgresql_ext.pg, "query", fake.query)
    return fake


@pytest.fixture
def run(server, capsys):
    def run(check_mode=False):
        with patch_module_args({"name": "uuid-ossp", "_ansible_check_mode": check_mode}), pytest.raises(SystemExit):
            postgresql_ext.main()
        return json.loads(capsys.readouterr().out)

    return run


def test_create(run, server):
    assert run()["changed"] is True
    assert server.statements == [
        "SELECT 1 FROM pg_catalog.pg_extension WHERE extname = %s",
        "SET search_path TO public",
        'CREATE EXTENSION "uuid-ossp"',
    ]


def test_no_change(run, server):
    server.extensions.add("uuid-ossp")

    assert run()["changed"] is False
    assert server.writes == []


def test_check_mode(run, server):
    assert run(check_mode=True)["changed"] is True
    assert server.writes == []


def test_server_error(run, server):
    server.error = "not available\n"

    assert run()["msg"] == "Cannot create the extension uuid-ossp: not available"
