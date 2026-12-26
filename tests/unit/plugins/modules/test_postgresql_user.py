# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from types import ModuleType

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import postgresql_user

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


try:
    from ansible.module_utils._internal._secrets import _secret_masker as secret_masker
except ImportError:  # up to ansible-core 2.20
    secret_masker = None


# A PostgreSQL 19 server computed these verifiers.
PENCIL = "pencil-value"
PENCIL_SCRAM = (
    "SCRAM-SHA-256$4096:lB5Mi9/P7b+5RKqOFkk4Mg==$1azUQGXNk71xrtd5mjmoHrMbBkr29xBpWXg9hJOxVOM="
    ":BeCZlGR4/PeyFIbfULtb03h5ceAPwvVN+qpAavqGFlU="
)
ACCENTED = "mot-de-passe-éàç"
ACCENTED_SCRAM = (
    "SCRAM-SHA-256$4096:rLwZAC7DeakfV3TFHDRz9w==$AZBmRUCs4rD7N8cH0bIgZg/ok9uLe3Fc0BZwkx0myzs="
    ":zDh7u+JMfSNyu1bcvJA/tksELcoxFyhnd7nHRWTsdgk="
)
# The password contains a soft hyphen, which SASLprep removes.
HYPHENATED = "I\u00adX"
HYPHENATED_SCRAM = (
    "SCRAM-SHA-256$4096:mPpgWHW5x2ehmO09njVYTA==$XpvXFAsiP1amY+4yguyRxUURQYVcY5MNlZSvqjhYkpA="
    ":HrUZSah7nl8Gfp69Ugb7CG/2zulTddb6P3JFHir7D10="
)
OLD_MD5 = "md5ea761c204e0790d89763811dc5592ac3"
NEW_VERIFIER = f"SCRAM-SHA-256$4096:bmV3${'A' * 43}=:{'B' * 43}="
MASK = "VALUE_SPECIFIED_IN_NO_LOG_PARAMETER"
LOG_SETTINGS = [
    ("SET log_transaction_sample_rate = 0", None),
    ("SET LOCAL log_statement = 'none'", None),
    ("SET LOCAL log_min_error_statement = 'panic'", None),
    ("SET LOCAL log_min_duration_statement = -1", None),
    ("SET LOCAL log_min_duration_sample = -1", None),
]


@pytest.mark.parametrize(
    ("password", "verifier"),
    [(PENCIL, PENCIL_SCRAM), (ACCENTED, ACCENTED_SCRAM), (HYPHENATED, HYPHENATED_SCRAM), ("IX", HYPHENATED_SCRAM)],
)
def test_scram_matches(password, verifier):
    assert postgresql_user.scram_matches(password, verifier)
    assert not postgresql_user.scram_matches(password + "x", verifier)


def test_scram_rejects_other_text():
    assert not postgresql_user.scram_matches(PENCIL, "SCRAM-SHA-256$broken")


@pytest.mark.parametrize(
    ("password", "prepared"),
    [
        ("a\u0007b", "a\u0007b"),
        ("a\u00a0b", "a b"),
        ("a\u200bb", "a b"),
        ("I\u00adX", "IX"),
        ("\u2168", "IX"),
        # RFC 4013 rejects these strings, so PostgreSQL keeps them unchanged.
        ("\u00ad", "\u00ad"),
        ("\u2168\ue000", "\u2168\ue000"),
        ("\u2168\u0340", "\u2168\u0340"),
        ("\u2168\u0221", "\u2168\u0221"),
        ("\u05d01\u00ad", "\u05d01\u00ad"),
        ("\u05d0a\u05d1\u00ad", "\u05d0a\u05d1\u00ad"),
        ("\u05d0\u00ad\u05d1", "\u05d0\u05d1"),
    ],
)
def test_saslprep(password, prepared):
    assert postgresql_user.saslprep(password) == prepared


def test_scram_checks_the_server_key():
    head, server_key = PENCIL_SCRAM.rsplit(":", 1)

    assert not postgresql_user.scram_matches(PENCIL, f"{head}:{'A' * 43}=")
    assert server_key != "A" * 43 + "="


@pytest.mark.parametrize(
    ("password", "stored", "matches"),
    [
        ("old-value", OLD_MD5, False),
        (OLD_MD5, OLD_MD5, True),
        (PENCIL_SCRAM, PENCIL_SCRAM, True),
        (ACCENTED_SCRAM, PENCIL_SCRAM, False),
        (PENCIL, None, False),
    ],
)
def test_password_matches(password, stored, matches):
    assert postgresql_user.password_matches(password, stored) is matches


@pytest.mark.parametrize(
    ("password", "verifier"),
    [
        (PENCIL_SCRAM, True),
        (OLD_MD5, True),
        (OLD_MD5.upper(), False),
        (OLD_MD5 + "0", False),
        (PENCIL_SCRAM[:-1], False),
        (PENCIL_SCRAM + "=", False),
        (PENCIL_SCRAM.replace("4096", "0"), False),
        (PENCIL_SCRAM.replace("==$", "$"), False),
    ],
)
def test_is_verifier(password, verifier):
    assert postgresql_user.is_verifier(password) is verifier


def test_encrypt_uses_scram(monkeypatch):
    calls = []

    def encrypt_password(password, user, scope=None, algorithm=None):
        calls.append((password, user, scope, algorithm))
        return NEW_VERIFIER

    extensions = ModuleType("psycopg2.extensions")
    extensions.encrypt_password = encrypt_password
    monkeypatch.setitem(sys.modules, "psycopg2", ModuleType("psycopg2"))
    monkeypatch.setitem(sys.modules, "psycopg2.extensions", extensions)

    assert postgresql_user.encrypt("connection", PENCIL, "app") == NEW_VERIFIER
    assert calls == [(PENCIL, "app", "connection", "scram-sha-256")]


@pytest.mark.parametrize(
    ("flags", "attributes"),
    [
        ("", {}),
        ("LOGIN", {"LOGIN": True}),
        ("NOLOGIN", {"LOGIN": False}),
        (" superuser , login,", {"SUPERUSER": True, "LOGIN": True}),
        ("NOCREATEDB,NOCREATEROLE,NOINHERIT", {"CREATEDB": False, "CREATEROLE": False, "INHERIT": False}),
        ("REPLICATION,NOBYPASSRLS", {"REPLICATION": True, "BYPASSRLS": False}),
    ],
)
def test_parse_role_attr_flags(flags, attributes):
    assert postgresql_user.parse_role_attr_flags(flags) == attributes


@pytest.mark.parametrize("flags", ["ADMIN", "NO", "NONOLOGIN", "LOGIN SUPERUSER", "LOGIN,NOLOGIN"])
def test_parse_role_attr_flags_fails(flags):
    with pytest.raises(ValueError):
        postgresql_user.parse_role_attr_flags(flags)


class ServerError(Exception):
    class diag:
        message_primary = "permission denied"


class FakeServer:
    """Answer the queries of the module, and record the statements that write."""

    def __init__(self, role=None, password=None, same_expiry=False, error=None):
        self.role = role
        self.password = password
        self.same_expiry = same_expiry
        self.error = error
        self.writes = []
        self.events = []
        self.commits = 0

    def query(self, connection, sql, params=None):
        if sql == "SELECT %s::timestamptz":
            if params == ("not a date",):
                raise ServerError
            return [{}]
        if "rolvaliduntil" in sql:
            return [{"same": self.same_expiry}]
        if "pg_authid" in sql:
            return [{"rolpassword": self.password}]
        if sql.startswith("SELECT"):
            return [self.role] if self.role else []
        if self.error:
            raise self.error
        self.writes.append((sql, params))
        self.events.append(sql)
        return []

    def commit(self):
        self.commits += 1
        self.events.append("COMMIT")

    def close(self):
        pass


def role(**changes):
    attributes = {column: False for column in postgresql_user.ROLE_ATTRIBUTES.values()}
    attributes.update(rolinherit=True, rolcanlogin=True, rolconnlimit=-1)
    attributes.update(changes)
    return attributes


@pytest.fixture
def run(monkeypatch, capsys):
    def run(server, check_mode=False, **params):
        monkeypatch.setattr(postgresql_user, "connect", lambda module: server)
        monkeypatch.setattr(postgresql_user, "query", server.query)
        monkeypatch.setattr(postgresql_user, "encrypt", lambda connection, password, name: NEW_VERIFIER)
        args = {"name": "app", **params, "_ansible_check_mode": check_mode}
        if secret_masker is not None:  # later versions return the invocation only on request
            args["_ansible_inject_invocation"] = True
        with patch_module_args(args), pytest.raises(SystemExit):
            postgresql_user.main()
        output = capsys.readouterr().out
        result = json.loads(output)
        result.pop("_ansible_new_secrets", None)
        password = params.get("password")
        if password:
            module_args = result["invocation"]["module_args"]
            if secret_masker is None:  # the module masks the value
                assert module_args["password"] == MASK
            else:  # the controller masks the values that the module registers
                assert secret_masker.mask_string(password) != password
                del module_args["password"]
        for secret in (PENCIL, ACCENTED, NEW_VERIFIER, PENCIL_SCRAM):
            assert secret not in json.dumps(result)
        return result

    return run


def test_create(run):
    server = FakeServer()

    result = run(server, password=PENCIL, role_attr_flags="LOGIN", conn_limit=5, expires="infinity")

    assert (result["changed"], result["name"]) == (True, "app")
    statement = 'CREATE USER "app" LOGIN CONNECTION LIMIT %s PASSWORD %s VALID UNTIL %s'
    assert server.writes == [*LOG_SETTINGS, (statement, [5, NEW_VERIFIER, "infinity"])]
    assert server.commits == 3


def test_create_without_options(run):
    server = FakeServer()

    assert run(server, name='A"%s')["changed"] is True
    assert server.writes == [('CREATE USER "A""%s"', None)]


def test_percent_in_the_name_with_parameters(run):
    server = FakeServer()

    run(server, name="a%s", conn_limit=1)

    assert server.writes == [('CREATE USER "a%%s" CONNECTION LIMIT %s', [1])]


def test_no_change(run):
    server = FakeServer(role(rolconnlimit=5), password=PENCIL_SCRAM, same_expiry=True)

    result = run(server, password=PENCIL, role_attr_flags="LOGIN,NOSUPERUSER", conn_limit=5, expires="infinity")

    assert result["changed"] is False
    assert server.writes == []
    assert server.commits == 0


def test_change_only_what_differs(run):
    server = FakeServer(role(rolcanlogin=False, rolcreatedb=True), password=PENCIL_SCRAM, same_expiry=True)

    run(server, password=PENCIL, role_attr_flags="LOGIN,CREATEDB", conn_limit=-1, expires="infinity")

    assert server.writes == [('ALTER ROLE "app" LOGIN', None)]


@pytest.mark.parametrize("stored", [None, PENCIL_SCRAM, OLD_MD5])
def test_new_password(run, stored):
    server = FakeServer(role(), password=stored)

    assert run(server, password=ACCENTED)["changed"] is True
    assert server.writes == [*LOG_SETTINGS, ('ALTER ROLE "app" PASSWORD %s', [NEW_VERIFIER])]


def test_verifier_as_password(run):
    server = FakeServer(role(), password=None)

    run(server, password=PENCIL_SCRAM)

    assert server.writes == [*LOG_SETTINGS, ('ALTER ROLE "app" PASSWORD %s', [PENCIL_SCRAM])]


def test_new_expiry(run):
    server = FakeServer(role())

    run(server, expires="2030-01-01")

    assert server.writes == [('ALTER ROLE "app" VALID UNTIL %s', ["2030-01-01"])]


@pytest.mark.parametrize(
    ("flags", "statement"),
    [("CREATEDB", 'CREATE USER "app" CREATEDB'), ("NOLOGIN", 'CREATE USER "app" NOLOGIN')],
)
def test_new_role_login(run, flags, statement):
    server = FakeServer()

    run(server, role_attr_flags=flags)

    assert server.writes == [(statement, None)]


def test_existing_role_keeps_the_login_attribute(run):
    server = FakeServer(role(rolcanlogin=False))

    run(server, role_attr_flags="CREATEDB")

    assert server.writes == [('ALTER ROLE "app" CREATEDB', None)]


@pytest.mark.parametrize(
    ("flag", "column"),
    [
        ("SUPERUSER", "rolsuper"),
        ("CREATEDB", "rolcreatedb"),
        ("CREATEROLE", "rolcreaterole"),
        ("INHERIT", "rolinherit"),
        ("LOGIN", "rolcanlogin"),
        ("REPLICATION", "rolreplication"),
        ("BYPASSRLS", "rolbypassrls"),
    ],
)
def test_flag_column(run, flag, column):
    only_this = {name: name == column for name in postgresql_user.ROLE_ATTRIBUTES.values()}
    all_but_this = {name: name != column for name in postgresql_user.ROLE_ATTRIBUTES.values()}

    for attributes, given, statements in [
        (only_this, flag, []),
        (only_this, f"NO{flag}", [(f'ALTER ROLE "app" NO{flag}', None)]),
        (all_but_this, flag, [(f'ALTER ROLE "app" {flag}', None)]),
        (all_but_this, f"NO{flag}", []),
    ]:
        server = FakeServer(role(**attributes))
        run(server, role_attr_flags=given)
        assert server.writes == statements


@pytest.mark.parametrize("existing", [None, role()])
def test_check_mode_does_not_write(run, existing):
    server = FakeServer(existing)

    assert run(server, check_mode=True, password=PENCIL, role_attr_flags="SUPERUSER")["changed"] is True
    assert server.writes == []
    assert server.commits == 0


def test_server_error_hides_the_statement(run):
    server = FakeServer(error=ServerError(f"LINE 1: PASSWORD '{NEW_VERIFIER}'"))

    result = run(server, password=PENCIL)

    assert result["failed"] is True
    assert result["msg"] == "Cannot create or update the role app: permission denied"


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"password": ""}, "must not be empty"),
        ({"password": "a\0b"}, "NUL"),
        ({"password": "SCRAM-SHA-256$4096:short"}, "not a valid verifier"),
        ({"role_attr_flags": "ADMIN"}, "Unknown role attribute flag"),
        ({"conn_limit": -2}, "conn_limit"),
        ({"conn_limit": 2**31}, "conn_limit"),
    ],
)
def test_bad_arguments(run, params, message):
    assert message in run(FakeServer(), **params)["msg"]


@pytest.mark.parametrize("check_mode", [False, True])
def test_invalid_expiry_of_a_new_role(run, check_mode):
    server = FakeServer()

    result = run(server, check_mode=check_mode, password=PENCIL, expires="not a date")

    assert result["failed"] is True
    assert server.writes == []


def test_statement_order_with_a_password(run):
    server = FakeServer(role())

    run(server, password=ACCENTED)

    # The sample rate applies only to a transaction that starts after the committed SET.
    assert server.events == [
        "COMMIT",
        "SET log_transaction_sample_rate = 0",
        "COMMIT",
        "SET LOCAL log_statement = 'none'",
        "SET LOCAL log_min_error_statement = 'panic'",
        "SET LOCAL log_min_duration_statement = -1",
        "SET LOCAL log_min_duration_sample = -1",
        'ALTER ROLE "app" PASSWORD %s',
        "COMMIT",
    ]
