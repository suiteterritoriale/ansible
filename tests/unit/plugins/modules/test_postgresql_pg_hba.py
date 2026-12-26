# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import os
import stat
from contextlib import contextmanager

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import postgresql_pg_hba as pg_hba

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


SECRET = "secret-value-never-shown"

# The pg_hba.conf of a new Debian cluster.
STOCK = """\
# DO NOT DISABLE!
# If you change this first entry you will need to make sure that the
# database superuser can access the database using some other method.

# Database administrative login by Unix domain socket
local   all             postgres                                peer

# TYPE  DATABASE        USER            ADDRESS                 METHOD

# "local" is for Unix domain socket connections only
local   all             all                                     peer
# IPv4 local connections:
host    all             all             127.0.0.1/32            scram-sha-256
# IPv6 local connections:
host    all             all             ::1/128                 scram-sha-256
# Allow replication connections from localhost, by a user with the
# replication privilege.
local   replication     all                                     peer
host    replication     all             127.0.0.1/32            scram-sha-256
host    replication     all             ::1/128                 scram-sha-256
"""


@pytest.fixture
def dest(tmp_path):
    path = tmp_path / "pg_hba.conf"
    path.write_text(STOCK)
    path.chmod(0o640)
    return path


@pytest.fixture
def run(dest, capsys):
    def run(check_mode=False, diff=False, **params):
        args = {"dest": str(dest), "contype": "host", "address": "10.0.0.0/24", "method": "scram-sha-256"}
        args.update(params, _ansible_check_mode=check_mode, _ansible_diff=diff)
        args = {key: value for key, value in args.items() if value is not None}
        with patch_module_args(args), pytest.raises(SystemExit):
            pg_hba.main()
        return json.loads(capsys.readouterr().out)

    return run


def rule(contype="host", databases="all", users="all", address="10.0.0.0/24", method="md5", options=None):
    return pg_hba.build_line(dict(contype=contype, databases=databases, users=users, address=address, method=method, options=options))


def above_catch_all(line, content=STOCK):
    anchor = "local   all             all "
    return content.replace(anchor, f"{line}\n{anchor}")


def plain(line):
    return [[value for value, _quoted in field] for field in pg_hba.tokenise(line)]


@pytest.mark.parametrize(
    "line, fields",
    [
        ("", []),
        ("   \t  ", []),
        ("# host all all", []),
        ("host all all 10.0.0.0/8 md5", [["host"], ["all"], ["all"], ["10.0.0.0/8"], ["md5"]]),
        ("host\tdb\t\tuser  ::1/128\tmd5\r", [["host"], ["db"], ["user"], ["::1/128"], ["md5"]]),
        ("local all all peer # comment", [["local"], ["all"], ["all"], ["peer"]]),
        ("local all all peer#comment", [["local"], ["all"], ["all"], ["peer"]]),
        ("local a,b c, d peer", [["local"], ["a", "b"], ["c", "d"], ["peer"]]),
        ('local "my db" "a#b" peer', [["local"], ["my db"], ["a#b"], ["peer"]]),
        ('local "a,b" "say ""hi""" peer', [["local"], ["a,b"], ['say "hi"'], ["peer"]]),
        ('ldap ldapbasedn="dc=a, dc=b"', [["ldap"], ["ldapbasedn=dc=a, dc=b"]]),
        ('""', [[""]]),
        ('"open quote # kept', [["open quote # kept"]]),
        ("a,#comment", [["a"]]),
    ],
)
def test_tokenise(line, fields):
    assert plain(line) == fields


def test_tokenise_marks_initial_quote_only():
    assert pg_hba.tokenise('"all" a"b"') == [[("all", True)], [("ab", False)]]


@pytest.mark.parametrize(
    "line",
    [
        "",
        "# comment",
        "include other.conf",
        "include_dir conf.d",
        "host all all",
        "local all all",
        "host all all 10.0.0.1 md5",
        "host,local all all 10.0.0.0/8 md5",
    ],
)
def test_parse_rule_ignores_other_lines(line):
    assert pg_hba.parse_rule(line) is None


@pytest.mark.parametrize(
    "first, second",
    [
        ("local all all peer", "local  all\tall  md5"),
        ("host a,b u host.example md5", "host a, b u host.example trust"),
        ('host "db" "u" 10.0.0.0/8 md5', "host db u 10.0.0.0/8 md5"),
    ],
)
def test_same_key(first, second):
    assert pg_hba.parse_rule(first).key == pg_hba.parse_rule(second).key


@pytest.mark.parametrize(
    "first, second",
    [
        ("host all all 10.0.0.0/8 md5", "hostssl all all 10.0.0.0/8 md5"),
        ("host all all all md5", 'host "all" all all md5'),
        ("host all all all md5", 'host all "all" all md5'),
        ("host all all all md5", 'host all all "all" md5'),
        ("host all +admins all md5", 'host all "+admins" all md5'),
        ("host @dbs all all md5", 'host "@dbs" all all md5'),
        ("host all @admins all md5", 'host all "@admins" all md5'),
        ("host sameuser all all md5", 'host "sameuser" all all md5'),
        ("host samerole all all md5", 'host "samerole" all all md5'),
        ("host samegroup all all md5", 'host "samegroup" all all md5'),
        ("host replication all all md5", 'host "replication" all all md5'),
        ("host a,b all all md5", 'host "a,b" all all md5'),
        ("host all all 10.0.0.0/8 md5", "host all all 10.0.0.0 255.0.0.0 md5"),
        ("host all all 10.0.0.0 255.0.0.0 md5", "host all all 10.0.0.0 255.255.0.0 md5"),
    ],
)
def test_different_key(first, second):
    assert pg_hba.parse_rule(first).key != pg_hba.parse_rule(second).key


@pytest.mark.parametrize(
    "address",
    ["10.0.0.0/24", "192.0.2.1/32", "::1/128", "fd00::/8", "db.example.org", ".example.org", "all", "samehost", "samenet"],
)
def test_addresses(address):
    after = pg_hba.add_rule(STOCK.replace("::1/128", "::2/128"), rule(address=address))
    assert pg_hba.add_rule(after, rule(address=address)) == after


@pytest.mark.parametrize(
    "params, message",
    [
        (dict(address=None), "address is required"),
        (dict(contype="local"), "address is not permitted"),
        (dict(address="10.0.0.1"), "prefix length"),
        (dict(address="::1"), "prefix length"),
        (dict(address="10.0.0.0/33"), "CIDR"),
        (dict(address="10.0.0.0/255.0.0.0"), "CIDR"),
        (dict(address="db.example.org/24"), "CIDR"),
        (dict(address="10.0.0.0/8,10.1.0.0/16"), "only one address"),
        (dict(databases=""), "empty name"),
        (dict(users="a,,b"), "empty name"),
        (dict(users='a"b'), "quote"),
        (dict(users='"a" "b"'), "incorrect quotes"),
        (dict(method="md5 extra"), "one word"),
        (dict(address="10.0.0.0 255.0.0.0"), "space or a tab"),
        (dict(address="db.example.org\tx"), "space or a tab"),
        (dict(address='"10.0.0.1"'), "prefix length"),
        (dict(users="+my group"), "after the +"),
        (dict(users="@my file"), "after the +"),
        (dict(databases="/^db #1"), "after the +"),
        (dict(users="app,+a#b"), "after the +"),
        (dict(method=""), "one word"),
        (dict(databases="a\nb"), "newline"),
        (dict(users="a\rb"), "newline"),
        (dict(address="a\nb"), "newline"),
        (dict(method="md5\n"), "newline"),
        (dict(options=f"radiussecrets={SECRET}\nlocal all all trust"), "newline"),
        (dict(options=f'radiussecrets="{SECRET}'), "quote"),
        (dict(options=f"radiussecrets={SECRET}\\"), "backslash"),
        (dict(options=f"radiussecrets={SECRET}#x"), "outside double quotes"),
        (dict(options=f'map="a" radiussecrets={SECRET} # "note"'), "outside double quotes"),
    ],
)
def test_incorrect_values(run, dest, params, message):
    result = run(**params)
    assert result["failed"]
    assert message in result["msg"]
    assert SECRET not in result["msg"]
    assert dest.read_text() == STOCK


@pytest.mark.parametrize(
    "value, written",
    [
        ("app", "app"),
        ("a,b", "a,b"),
        ("a, b", "a,b"),
        ("my db", '"my db"'),
        ("a#b,c", '"a#b",c'),
        ('"my db","a,b"', '"my db","a,b"'),
        ('"all"', '"all"'),
        ("+admins,@file", "+admins,@file"),
        ('+"my group",@"my file"', '+"my group",@"my file"'),
    ],
)
def test_quote_names(value, written):
    assert pg_hba.quote_names("databases", value) == written


def test_insert_above_the_first_catch_all_rule(run, dest):
    assert run(databases="app", users="app")["changed"]
    assert dest.read_text() == above_catch_all("host app app 10.0.0.0/24 scram-sha-256")


def test_specific_rule_lands_below_the_postgres_rule(run, dest):
    assert run(contype="local", users="monitoring", address=None)["changed"]
    text = dest.read_text()
    assert text == above_catch_all("local all monitoring scram-sha-256")
    assert next(line for line in text.splitlines() if pg_hba.parse_rule(line)).split()[2] == "postgres"


def add_rules(*lines, content=STOCK):
    for line in lines:
        content = pg_hba.add_rule(content, line)
    return content


@pytest.mark.parametrize(
    "lines",
    [
        [rule(databases=name, users=name) for name in ("a", "b", "c")],
        [rule(users="app", address="10.0.0.5/32", method="reject"), rule(users="app", address="10.0.0.0/8")],
        [rule(databases="app", address="10.0.0.5/32", method="reject"), rule(databases="app", address="10.0.0.0/8")],
    ],
)
def test_new_specific_rules_keep_their_order(lines):
    content = add_rules(*lines)
    assert content == above_catch_all("\n".join(lines))
    assert add_rules(*lines, content=content) == content


def test_new_catch_all_rule_is_appended():
    allow = rule(users="monitoring", address="10.0.0.5/32")
    reject = rule(address="0.0.0.0/0", method="reject")
    expected = above_catch_all(allow) + reject + "\n"
    assert add_rules(allow, reject) == expected
    assert add_rules(reject, allow) == expected


@pytest.mark.parametrize(
    "anchor",
    [
        "local all all peer",
        "hostssl all all 10.0.0.0/8 md5",
        "host all all 10.0.0.0 255.0.0.0 reject",
        "host \\\n  all all \\\n  all md5",
    ],
)
@pytest.mark.parametrize("ending", ["", "\n"])
def test_anchor(anchor, ending):
    head = "local db u peer\n# comment\n"
    line = rule(databases="app", users="app")
    after = pg_hba.add_rule(head + anchor + ending, line)
    assert after == f"{head}{line}\n{anchor}{ending}"
    assert pg_hba.add_rule(after, line) == after


def test_anchor_line_ending():
    line = rule(databases="app")
    assert pg_hba.add_rule("local all all peer\r\n", line) == f"{line}\r\nlocal all all peer\r\n"


@pytest.mark.parametrize(
    "content",
    [
        "local all u peer\n",
        "local db all peer\n",
        'local "all" all peer\n',
        'local all "all" peer\n',
        "local all,db all peer\n",
        "local all u,all peer\n",
        "# local all all peer\ninclude all\nhost all all\n",
    ],
)
def test_no_anchor(content):
    line = rule(databases="app", users="app")
    assert pg_hba.add_rule(content, line) == f"{content}{line}\n"


def test_quoted_hash_in_options(run, dest):
    assert run(method="radius", options='radiussecrets="a#b"')["changed"]
    assert not run(method="radius", options='radiussecrets="a#b"')["changed"]


@pytest.mark.parametrize(
    "content, prefix",
    [
        ("", ""),
        ("# end", "# end\n"),
        ("# end \\", "# end \\\n\n"),
        ("# end \\\n", "# end \\\n\n"),
        ("# end \\\r\n", "# end \\\r\n\n"),
    ],
)
def test_append_at_end(content, prefix):
    line = rule()
    after = pg_hba.add_rule(content, line)
    assert after == f"{prefix}{line}\n"
    assert pg_hba.add_rule(after, line) == after


@pytest.mark.parametrize("address", ["127.0.0.1/32", "::1/128"])
def test_stock_rule_is_present(run, dest, address):
    before = os.stat(dest)
    assert not run(address=address)["changed"]
    assert dest.read_text() == STOCK
    assert os.stat(dest).st_ino == before.st_ino


def test_replace_in_place(run, dest):
    assert run(address="127.0.0.1/32", method="trust")["changed"]
    expected = STOCK.replace("host    all             all             127.0.0.1/32            scram-sha-256", "host all all 127.0.0.1/32 trust")
    assert dest.read_text() == expected
    assert not run(address="127.0.0.1/32", method="trust")["changed"]


@pytest.mark.parametrize(
    "options, changed",
    [
        ('map=a ldapbasedn="dc=a, dc=b"', False),
        ('map=a   "ldapbasedn=dc=a, dc=b"', False),
        ('map=a,ldapbasedn="dc=a, dc=b"', False),
        ('map=b ldapbasedn="dc=a, dc=b"', True),
        (None, True),
    ],
)
def test_options(options, changed):
    content = 'host all all 10.0.0.0/24 md5 map=a ldapbasedn="dc=a, dc=b" # note\n'
    after = pg_hba.add_rule(content, rule(options=options))
    assert (after != content) is changed


def test_options_written_as_given(run, dest):
    options = f'radiusservers="a,b" radiussecrets={SECRET}'
    assert run(method="radius", options=options)["changed"]
    assert dest.read_text() == STOCK + f"host all all 10.0.0.0/24 radius {options}\n"
    assert not run(method="radius", options=options)["changed"]


def test_duplicates(run, dest):
    dest.write_text("host all all 10.0.0.0/24 md5\n# keep\nlocal all all peer\nhost  all all 10.0.0.0/24 trust\n")
    assert run()["changed"]
    assert dest.read_text() == "host all all 10.0.0.0/24 scram-sha-256\n# keep\nlocal all all peer\n"


def test_duplicates_after_a_correct_rule(run, dest):
    first = "host\tall all 10.0.0.0/24 scram-sha-256 # first\n"
    dest.write_text(first + "host all all 10.0.0.0/24 trust\n")
    assert run()["changed"]
    assert dest.read_text() == first
    assert not run()["changed"]


def test_duplicates_between_other_lines():
    copy = "host all all 10.0.0.0/24 md5\n"
    content = f"{copy}# one\n{copy}# two\n{copy}# three\n"
    assert pg_hba.add_rule(content, rule()) == f"{copy}# one\n# two\n# three\n"


@pytest.mark.parametrize("ending", ["", "\n"])
def test_insertion_keeps_a_last_continued_comment(ending):
    content = "local all all peer\n# end \\" + ending
    line = rule(databases="app")
    assert pg_hba.add_rule(content, line) == f"{line}\n{content}"


def test_quoted_address(run, dest):
    assert run(address='"10.0.0.0/24"')["changed"]
    assert not run()["changed"]


def test_failed_write_removes_the_temporary_file(dest):
    class Module:
        def atomic_move(self, src, dest):
            raise OSError("no space left")

    with pytest.raises(OSError):
        pg_hba.write_file(Module(), str(dest), "new content")
    assert os.listdir(dest.parent) == [dest.name]
    assert dest.read_text() == STOCK


def test_line_continuation():
    content = "# before\nhost all \\\n  all 10.0.0.0/24 \\\n  md5\n# after\n"
    assert pg_hba.add_rule(content, rule()) == content
    assert pg_hba.add_rule(content, rule(method="trust")) == f"# before\n{rule(method='trust')}\n# after\n"


def test_continued_comment_hides_the_next_line():
    content = "# comment \\\nhost all all 10.0.0.0/24 md5\n"
    assert pg_hba.add_rule(content, rule()) == content + rule() + "\n"


def test_netmask_lines_stay():
    content = "host all all 10.0.0.0 255.255.255.0 md5\nhost all all ::1 ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff md5\n"
    assert pg_hba.add_rule(content, rule(method="trust")) == content + rule(method="trust") + "\n"


@pytest.mark.parametrize("ending", ["", "\n", "\r\n"])
def test_replace_keeps_the_line_ending(ending):
    assert pg_hba.add_rule("host all all 10.0.0.0/24 md5" + ending, rule(method="trust")) == rule(method="trust") + ending


def test_other_bytes_stay(run, dest):
    content = b"# latin1 \xe9\x0c\r\ninclude other.conf\r\n\n\nlocal all all peer"
    dest.write_bytes(content)
    assert run()["changed"]
    assert dest.read_bytes() == content + b"\nhost all all 10.0.0.0/24 scram-sha-256\n"


def test_check_mode_and_diff(run, dest):
    result = run(check_mode=True, diff=True)
    assert result["changed"]
    assert result["diff"]["before"] == STOCK
    assert result["diff"]["after"] == STOCK + "host all all 10.0.0.0/24 scram-sha-256\n"
    assert dest.read_text() == STOCK


def test_no_diff_without_diff_mode(run):
    assert "diff" not in run()


def test_keeps_attributes_and_leaves_no_temporary_file(run, dest):
    if os.geteuid() == 0:
        os.chown(dest, 65534, 65534)
    before = os.stat(dest)
    assert run()["changed"]
    after = os.stat(dest)
    assert stat.S_IMODE(after.st_mode) == 0o640
    assert (after.st_uid, after.st_gid) == (before.st_uid, before.st_gid)
    assert os.listdir(dest.parent) == [dest.name]


def test_symbolic_link_stays(run, dest):
    link = dest.parent / "link.conf"
    link.symlink_to(dest)
    assert run(dest=str(link))["changed"]
    assert link.is_symlink()
    assert "10.0.0.0/24" in dest.read_text()


def test_missing_file(run, dest):
    dest.unlink()
    result = run()
    assert result["failed"]
    assert "Cannot read" in result["msg"]
    assert not dest.exists()
