# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
from contextlib import contextmanager

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import postgresql_membership

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


class FakeServer:
    def __init__(self, roles, memberships=()):
        self.roles = roles
        self.memberships = set(memberships)
        self.writes = []
        self.commits = 0

    def query(self, connection, sql, params=None):
        if "pg_auth_members" in sql:
            # The group is the granted role and the target is the member, not the reverse.
            assert "g.oid = m.roleid" in sql
            assert "r.oid = m.member" in sql
            assert "g.rolname = %s AND r.rolname = %s" in sql
            return [{"?column?": 1}] if params in self.memberships else []
        if sql.startswith("SELECT"):
            return [{"rolname": name} for name in params[0] if name in self.roles]
        self.writes.append(sql)
        return []

    def commit(self):
        self.commits += 1

    def close(self):
        pass


@pytest.fixture
def run(monkeypatch, capsys):
    def run(server, groups, target_roles, check_mode=False):
        monkeypatch.setattr(postgresql_membership, "connect", lambda module: server)
        monkeypatch.setattr(postgresql_membership, "query", server.query)
        args = {"groups": groups, "target_roles": target_roles, "_ansible_check_mode": check_mode}
        with patch_module_args(args), pytest.raises(SystemExit):
            postgresql_membership.main()
        return json.loads(capsys.readouterr().out)

    return run


def test_grants_only_missing_memberships(run):
    server = FakeServer(["readers", "writers", "app", 'B"ob'], memberships=[("readers", "app")])

    result = run(server, ["readers", "writers", "readers"], ["app", 'B"ob'])

    assert result["changed"] is True
    assert result["granted"] == [
        {"group": "readers", "role": 'B"ob'},
        {"group": "writers", "role": "app"},
        {"group": "writers", "role": 'B"ob'},
    ]
    assert server.writes == ['GRANT "readers" TO "B""ob"', 'GRANT "writers" TO "app"', 'GRANT "writers" TO "B""ob"']
    assert server.commits == 1


def test_no_change(run):
    server = FakeServer(["readers", "app"], memberships=[("readers", "app")])

    result = run(server, ["readers"], ["app"])

    assert result["changed"] is False
    assert result["granted"] == []
    assert server.writes == []
    assert server.commits == 0


def test_check_mode_does_not_write(run):
    server = FakeServer(["readers", "app"])

    result = run(server, ["readers"], ["app"], check_mode=True)

    assert result["changed"] is True
    assert result["granted"] == [{"group": "readers", "role": "app"}]
    assert server.writes == []
    assert server.commits == 0


def test_missing_role(run):
    server = FakeServer(["readers"])

    result = run(server, ["readers", "nobody"], ["app"])

    assert result["failed"] is True
    assert result["msg"] == "These roles do not exist: nobody, app."
    assert server.writes == []


def test_reverse_membership_is_not_a_membership(run):
    server = FakeServer(["readers", "app"], memberships=[("app", "readers")])

    assert run(server, ["readers"], ["app"])["granted"] == [{"group": "readers", "role": "app"}]


def test_missing_role_in_check_mode(run, monkeypatch):
    warnings = []
    monkeypatch.setattr(basic.AnsibleModule, "warn", lambda module, warning: warnings.append(warning))
    server = FakeServer(["readers"])

    result = run(server, ["readers", "nobody"], ["app"], check_mode=True)

    assert result["changed"] is True
    assert result["granted"] == [{"group": "readers", "role": "app"}, {"group": "nobody", "role": "app"}]
    assert warnings == ["These roles do not exist: nobody, app."]
    assert server.writes == []
    assert server.commits == 0
