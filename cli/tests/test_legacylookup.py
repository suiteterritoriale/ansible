"""Tests for st_cli.core.legacylookup — the community.hashi_vault migration."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from st_cli.core import legacylookup, manifest
from st_cli.core.errors import StCliError
from st_cli.core.models import SecretConfig, StCliManifest, UnitState

OLD = "community.hashi_vault.hashi_vault"
NEW = "suitenumerique.st.hashi_vault"

# A term built with an expression: a pattern for one literal term misses it.
EXPR_VARS = (
    "# Secrets are referenced as {{ lookup('" + OLD + "', ...) }}.\n"
    "st_meet_backend_env: |\n"
    "  DJANGO_SECRET_KEY={{ lookup('" + OLD + "', 'kv/data/meet:django') }}\n"
    '  DB_PASSWORD={{ lookup("' + OLD + "\", 'kv/data/' + st_env + '/meet:db') }}\r\n"
    "st_meet_plain: ünïcode\n"
)


def _write(repo, rel: str, text: str):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))
    return p


def _manifest():
    return StCliManifest(
        "0.8.2",
        "0.8.2",
        [UnitState("meet", "prod", "meet", "managed")],
        secrets=[SecretConfig("drive", "staging", "hashi_vault")],
    )


def test_manifest_pairs_cover_units_and_secrets():
    assert legacylookup.manifest_pairs(_manifest()) == {
        ("meet", "prod"),
        ("drive", "staging"),
    }


def test_migrate_replaces_only_the_name_and_keeps_the_bytes(repo):
    vars_file = _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS)
    common = _write(
        repo, "drive/staging/common.yml", "ansible_hashi_vault_url: https://bao\n"
    )

    changed, remaining = legacylookup.migrate({("meet", "prod"), ("drive", "staging")})

    assert changed == [vars_file]
    assert remaining == []
    assert vars_file.read_bytes().decode("utf-8") == EXPR_VARS.replace(OLD, NEW)
    assert common.read_text() == "ansible_hashi_vault_url: https://bao\n"


def test_migrate_ignores_a_directory_outside_the_pairs(repo):
    other = _write(
        repo, "other/prod/x/vars.yml", f"a: \"{{{{ lookup('{OLD}', 'p') }}}}\"\n"
    )

    changed, _ = legacylookup.migrate({("meet", "prod")})

    assert changed == []
    assert OLD in other.read_text()


def test_migrate_reports_another_community_hashi_vault_plugin(repo):
    text = (
        f"a: \"{{{{ lookup('{OLD}', 'p') }}}}\"\n"
        "b: \"{{ lookup('community.hashi_vault.vault_kv2_get', 'p') }}\"\n"
    )
    p = _write(repo, "meet/prod/meet/vars.yml", text)

    changed, remaining = legacylookup.migrate({("meet", "prod")})

    assert changed == [p]
    assert remaining == [p]
    assert NEW in p.read_text()
    assert "community.hashi_vault.vault_kv2_get" in p.read_text()


def test_migrate_never_writes_through_a_symbolic_link(repo, tmp_path):
    outside = tmp_path / "outside.yml"
    outside.write_text(f"a: \"{{{{ lookup('{OLD}', 'p') }}}}\"\n")
    link = repo / "meet/prod/meet/vars.yml"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)

    changed, remaining = legacylookup.migrate({("meet", "prod")})

    assert changed == []
    assert remaining == [link]
    assert OLD in outside.read_text()


@pytest.mark.parametrize("linked", ["meet/prod/meet", "meet/prod"])
def test_a_linked_directory_is_found_but_never_written(repo, tmp_path_factory, linked):
    """generate reads through a linked directory, so the gate must see it."""
    outside = tmp_path_factory.mktemp("outside")
    target = (
        outside / "vars.yml"
        if linked == "meet/prod/meet"
        else outside / "meet/vars.yml"
    )
    _write(outside, str(target.relative_to(outside)), EXPR_VARS)
    link = repo / linked
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside, target_is_directory=True)
    vars_file = repo / "meet/prod/meet/vars.yml"

    with pytest.raises(StCliError, match="meet/prod/meet/vars.yml"):
        legacylookup.require_migrated("meet", "prod")
    changed, remaining = legacylookup.migrate({("meet", "prod")})

    assert changed == []
    assert remaining == [vars_file]
    assert target.read_bytes() == EXPR_VARS.encode("utf-8")


def test_a_directory_link_loop_ends(repo):
    _write(repo, "meet/prod/meet/vars.yml", "a: 1\n")
    (repo / "meet/prod/meet/loop").symlink_to(
        repo / "meet/prod", target_is_directory=True
    )

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


def test_migrate_twice_changes_nothing(repo):
    _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS)
    legacylookup.migrate({("meet", "prod")})

    assert legacylookup.migrate({("meet", "prod")}) == ([], [])


def test_require_migrated_names_the_files_and_the_command(repo):
    _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS)

    with pytest.raises(StCliError) as exc_info:
        legacylookup.require_migrated("meet", "prod")

    msg = str(exc_info.value)
    assert "meet/prod/meet/vars.yml" in msg
    assert "st-cli upgrade" in msg


def test_require_migrated_passes_on_a_migrated_tree(repo):
    _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS.replace(OLD, NEW))
    manifest.save_manifest(_manifest())

    legacylookup.require_migrated("meet", "prod")


def test_a_link_to_a_large_tree_reads_only_the_component_files(repo):
    """A file that generate never reads must not block the deploy."""
    _write(repo, "meet/staging/meet/vars.yml", EXPR_VARS)
    _write(repo, "meet/prod/meet/vars.yml", "a: 1\n")
    (repo / "meet/prod/shared").symlink_to(repo, target_is_directory=True)

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


def test_an_alias_of_a_component_keeps_the_direct_path(repo):
    """'current' sorts before 'meet': the real file must still be migrated."""
    vars_file = _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS)
    (repo / "meet/prod/current").symlink_to(
        repo / "meet/prod/meet", target_is_directory=True
    )

    changed, remaining = legacylookup.migrate({("meet", "prod")})

    assert changed == [vars_file]
    assert remaining == []
    assert OLD not in vars_file.read_text()


def test_an_unreadable_file_gives_a_clear_error(repo, monkeypatch):
    p = _write(repo, "meet/prod/meet/vars.yml", "a: 1\n")
    real_read = type(p).read_bytes

    def refuse(self):
        if self == p:
            raise PermissionError(13, "Permission denied")
        return real_read(self)

    monkeypatch.setattr(type(p), "read_bytes", refuse)

    with pytest.raises(StCliError, match="Cannot read .*vars.yml: Permission denied"):
        legacylookup.require_migrated("meet", "prod")


def test_a_link_that_is_not_a_component_is_not_read(repo):
    """generate reads only the component directories of the app."""
    _write(repo, "other/staging/meet/vars.yml", EXPR_VARS)
    _write(repo, "meet/prod/meet/vars.yml", "a: 1\n")
    (repo / "meet/prod/shared").symlink_to(
        repo / "other/staging/meet", target_is_directory=True
    )

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


@pytest.mark.parametrize(
    "rel", ["meet/prod/meet/group_vars/all.yaml", "meet/prod/meet/hosts"]
)
def test_the_gate_sees_yaml_and_inventory_files(repo, rel):
    """Ansible loads these files too, so a deploy would fail in the play."""
    _write(repo, rel, f"a=\"{{{{ lookup('{OLD}', 'p') }}}}\"\n")

    with pytest.raises(StCliError, match=rel):
        legacylookup.require_migrated("meet", "prod")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            "{{ lookup('hashi_vault', 'kv/data/a:b') }}",
            f"{{{{ lookup('{NEW}', 'kv/data/a:b') }}}}",
        ),
        ('{{ query("hashi_vault", t) }}', f'{{{{ query("{NEW}", t) }}}}'),
        ("{{ q( 'hashi_vault', t) }}", f"{{{{ q( '{NEW}', t) }}}}"),
    ],
)
def test_the_short_name_is_found_and_migrated(repo, before, after):
    """ansible-core redirects the short name to the community lookup."""
    p = _write(repo, "meet/prod/meet/vars.yml", f'a: "{before}"\n')

    assert legacylookup.files_with_old_name({("meet", "prod")}) == [p]
    assert legacylookup.migrate({("meet", "prod")}) == ([p], [])
    assert p.read_text() == f'a: "{after}"\n'


def test_a_name_that_only_ends_with_the_short_name_is_kept(repo):
    _write(
        repo,
        "meet/prod/meet/vars.yml",
        "a: \"{{ seq('hashi_vault') }}\"\nb: hashi_vault\n",
    )

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


def test_a_file_that_is_not_utf8_is_reported_as_manual(repo):
    p = repo / "meet/prod/meet/vars.yml"
    p.parent.mkdir(parents=True)
    raw = f"# caf\xe9\na: \"{{{{ lookup('{OLD}', 'p') }}}}\"\n".encode("latin-1")
    p.write_bytes(raw)

    assert legacylookup.migrate({("meet", "prod")}) == ([], [p])
    assert p.read_bytes() == raw


@pytest.mark.parametrize(
    "rel",
    [
        "meet/prod/meet/group_vars/all",
        "meet/prod/meet/host_vars/web.example.org",
        "meet/prod/meet/group_vars/all.json",
        "meet/prod/meet/templates/app.conf.j2",
    ],
)
def test_every_text_file_that_ansible_can_load_is_migrated(repo, rel):
    p = _write(repo, rel, f"a: \"{{{{ lookup('{OLD}', 'p') }}}}\"\n")

    assert legacylookup.migrate({("meet", "prod")}) == ([p], [])


@pytest.mark.parametrize(
    "rel",
    [
        ".env",
        ".env.local",
        "README.md",
        "vars.yml~",
        "vars.yml.bak",
        "#vars.yml#",
        "notes.txt",
        "ansible.log",
        ".git/COMMIT_EDITMSG",
    ],
)
def test_the_scan_skips_env_files_documentation_and_backups(repo, rel):
    _write(repo, f"meet/prod/meet/{rel}", f"lookup('{OLD}', 'p', token='x')\n")

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []
    assert legacylookup.unsupported_options({("meet", "prod")}) == []


def test_a_link_to_an_env_file_is_not_read(repo):
    env_file = _write(repo, ".env", f"A={OLD}\n")
    link = repo / "meet/prod/meet/extra"
    link.parent.mkdir(parents=True)
    link.symlink_to(env_file)

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


def test_a_binary_file_and_a_broken_link_are_skipped(repo):
    _write(repo, "meet/prod/meet/blob", f"\0{OLD}")
    (repo / "meet/prod/meet/gone").symlink_to(repo / "nothing")

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


@pytest.mark.parametrize(
    ("before", "quote"),
    [
        ('a: "{{ lookup(\\"hashi_vault\\", \\"p\\") }}"', '\\"'),
        ('{"a": "{{ query(\\"hashi_vault\\", \\"p\\") }}"}', '\\"'),
        ("a: '{{ lookup(''hashi_vault'', ''p'') }}'", "''"),
        ("a: '{{ lookup(''" + OLD + "'', ''p'') }}'", "''"),
        ('a: "{{ lookup(\\"' + OLD + '\\", \\"p\\") }}"', '\\"'),
    ],
)
def test_an_escaped_quote_is_migrated_and_kept(repo, before, quote):
    p = _write(repo, "meet/prod/meet/vars.yml", before + "\n")

    assert legacylookup.migrate({("meet", "prod")}) == ([p], [])
    assert f"{quote}{NEW}{quote}" in p.read_text()
    assert YAML(typ="safe").load(p.read_text())["a"].count(NEW) == 1


def test_prose_that_ends_with_the_collection_name_does_not_block(repo):
    _write(repo, "meet/prod/common.yml", "# We removed community.hashi_vault.\n")

    legacylookup.require_migrated("meet", "prod")


def test_a_link_to_a_file_of_another_migrated_env_is_not_manual(repo):
    target = _write(repo, "meet/staging/common.yml", EXPR_VARS)
    link = repo / "meet/prod/common.yml"
    link.parent.mkdir(parents=True)
    link.symlink_to("../staging/common.yml")

    changed, remaining = legacylookup.migrate(
        iter([("meet", "prod"), ("meet", "staging")])
    )

    assert changed == [target]
    assert remaining == []


@pytest.mark.parametrize(
    ("owner", "method", "action"),
    [(Path, "read_bytes", "read"), (Path, "write_bytes", "write")],
)
def test_a_failed_migration_says_how_to_continue(
    repo, monkeypatch, owner, method, action
):
    p = _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS)

    def refuse(*args):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(owner, method, refuse)

    with pytest.raises(StCliError) as exc_info:
        legacylookup.migrate({("meet", "prod")})

    msg = str(exc_info.value)
    assert f"Cannot {action} {p}: Permission denied." in msg
    assert "not complete" in msg
    assert "`st-cli upgrade` again" in msg
    monkeypatch.undo()
    assert p.read_bytes() == EXPR_VARS.encode("utf-8")


def test_a_directory_that_cannot_be_listed_is_an_error(repo, monkeypatch):
    _write(repo, "meet/prod/meet/vars.yml", "a: 1\n")

    def refuse(top, onerror=None, **kwargs):
        onerror(PermissionError(13, "Permission denied", str(top)))
        return iter(())

    monkeypatch.setattr(legacylookup.os, "walk", refuse)

    with pytest.raises(StCliError, match="Cannot read .*prod: Permission denied"):
        legacylookup.migrate({("meet", "prod")})


def test_the_gate_skips_a_directory_that_cannot_be_listed(repo, monkeypatch):
    _write(repo, "meet/prod/meet/data/blob", "a: 1\n")
    closed = str(repo / "meet/prod/meet/data")
    real = os.scandir

    def refuse(path):
        if str(path) == closed:
            raise PermissionError(13, "Permission denied", closed)
        return real(path)

    monkeypatch.setattr(os, "scandir", refuse)

    legacylookup.require_migrated("meet", "prod")
    assert legacylookup.unsupported_options({("meet", "prod")}) == []
    with pytest.raises(StCliError, match="Cannot read .*data: Permission denied"):
        legacylookup.migrate({("meet", "prod")})


def test_the_gate_skips_a_directory_that_cannot_be_searched(repo, monkeypatch):
    """Before Python 3.14, is_file raises in a directory without that permission."""
    closed = _write(repo, "meet/prod/meet/data/blob", "a: 1\n")
    real = Path.is_file

    def refuse(self):
        if self == closed:
            raise PermissionError(13, "Permission denied", str(self))
        return real(self)

    monkeypatch.setattr(Path, "is_file", refuse)

    legacylookup.require_migrated("meet", "prod")
    with pytest.raises(StCliError, match="Cannot read .*blob: Permission denied"):
        legacylookup.migrate({("meet", "prod")})


def _reasons(repo, text: str, name: str = "vars.yml") -> list[str]:
    p = _write(repo, f"meet/prod/meet/{name}", text)
    found = legacylookup.unsupported_options({("meet", "prod")})
    assert all(path == p for path, _ in found)
    return [reason for _, reason in found]


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("ansible_hashi_vault_auth_method: approle\n", "vars.yml"),
        ('{"ansible_hashi_vault_auth_method": "approle"}\n', "all.json"),
        ("web ansible_hashi_vault_auth_method=approle\n", "hosts"),
    ],
)
def test_another_auth_method_variable_is_reported(repo, text, name):
    assert _reasons(repo, text, name) == [
        "ansible_hashi_vault_auth_method is not token"
    ]


@pytest.mark.parametrize("name", [OLD, NEW, "hashi_vault"])
@pytest.mark.parametrize(
    ("arguments", "option"),
    [
        ("'kv/data/a:b token=s3cr3t'", "the inline option token="),
        ("'secret=kv/data/a:b url=https://s3cr3t'", "the inline option url="),
        ("'p', return_format='s3cr3t'", "keyword return_format"),
        ("'p', cacert=my_ca, url=u", "keyword cacert"),
        ("t | default('x)'), retries=3", "keyword retries"),
    ],
)
def test_a_refused_option_of_a_call_is_reported(repo, name, arguments, option):
    reasons = _reasons(repo, f"a: \"{{{{ lookup('{name}', {arguments}) }}}}\"\n")

    assert len(reasons) == 1
    assert option in reasons[0]
    assert "s3cr3t" not in reasons[0]


@pytest.mark.parametrize(
    "text",
    [
        'a: "{{ lookup(\\"hashi_vault\\", \\"p\\", proxies=x) }}"\n',
        "a: '{{ lookup(''hashi_vault'', ''p'', proxies=x) }}'\n",
    ],
)
def test_a_refused_keyword_is_found_with_escaped_quotes(repo, text):
    assert _reasons(repo, text) == ["the lookup keyword proxies is not supported"]


@pytest.mark.parametrize(
    "text",
    [
        (
            "a: \"{{ lookup('hashi_vault', 'secret=kv/data/a:b', token=t, url=u,"
            " ca_cert=c, wantlist=True, errors='ignore') }}\"\n"
        ),
        "a: \"{{ lookup('hashi_vault', 'p', auth_method='token') }}\"\n",
        "a: \"{{ lookup('env', 'X', default='token=1') }} and retries=3\"\n",
        "a: \"{{ lookup('hashi_vault', 'p') ~ f(retries=3) }}\"\n",
        "# {{ lookup('hashi_vault', 'p token=x') }}\n",
        "# ansible_hashi_vault_auth_method: approle\n",
        "ansible_hashi_vault_auth_method: token\n",
        'ansible_hashi_vault_auth_method: "{{ method }}"\n',
        "a: \"{{ ansible_hashi_vault_auth_method == 'token' }}\"\n",
    ],
)
def test_a_supported_or_unrelated_text_is_not_reported(repo, text):
    assert _reasons(repo, text) == []


def test_the_keywords_match_the_documented_options():
    plugin = Path(__file__).parents[2] / "plugins/lookup/hashi_vault.py"
    doc = re.search(r'DOCUMENTATION = r"""(.*?)"""', plugin.read_text(), re.DOTALL)
    options = set(YAML(typ="safe").load(doc[1])["options"]) - {"_terms"}

    assert options | {"wantlist", "errors", "allow_unsafe"} == legacylookup._KEYWORDS


def test_migrate_keeps_the_file_mode(repo):
    p = _write(repo, "meet/prod/meet/vars.yml", EXPR_VARS)
    p.chmod(0o640)

    legacylookup.migrate({("meet", "prod")})

    assert p.stat().st_mode & 0o777 == 0o640


@pytest.mark.parametrize(
    "text",
    [
        "src: https://github.com/ansible-collections/community.hashi_vault.git\n",
        "# replaced community.hashi_vault.vault_kv2_get\n",
        "{# community.hashi_vault.vault_kv2_get #}\n",
    ],
)
def test_a_url_or_a_comment_about_the_collection_does_not_block(repo, text):
    _write(repo, "meet/prod/meet/requirements.yml", text)

    legacylookup.require_migrated("meet", "prod")


def test_an_env_directory_is_not_read(repo):
    _write(repo, "meet/prod/meet/.env/vars.yml", EXPR_VARS)

    assert legacylookup.files_with_old_name({("meet", "prod")}) == []


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("a: \"{{ lookup ('hashi_vault', 'p') }}\"", f"lookup ('{NEW}'"),
        ("with_hashi_vault: [p]", f"with_{NEW}: [p]"),
        (f"with_{OLD}: [p]", f"with_{NEW}: [p]"),
    ],
)
def test_other_call_forms_are_migrated(repo, before, after):
    p = _write(repo, "meet/prod/meet/tasks.yml", before + "\n")

    assert legacylookup.migrate({("meet", "prod")}) == ([p], [])
    assert after in p.read_text()


@pytest.mark.parametrize(
    "text",
    [
        "a: \"{{ lookup('hashi_vault', 'secret=a:b' if x else 'secret=c:d') }}\"\n",
        "a: \"{{ lookup('hashi_vault', t | replace('env=', '')) }}\"\n",
        "ansible_hashi_vault_auth_method: Null\n",
        "ansible_hashi_vault_auth_method: # default\n",
        "ansible_hashi_vault_auth_method: !unsafe token\n",
        "ansible_hashi_vault_auth_method: >-\n  token\n",
        "{# lookup('hashi_vault', 'p token=x') #}\n",
        (
            'a: "{{ lookup(\'hashi_vault\', \\"kv/data/a:b\\") }}"\n'
            'env: |\n  O="sslmode=require connect_timeout=3"\n  P="abc s3cr3t="\n'
        ),
    ],
)
def test_more_valid_text_is_not_reported(repo, text):
    assert _reasons(repo, text) == []


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (
            "a: '{{ lookup(\"hashi_vault\", ''a:b token=x'') }}'",
            "the inline option token= in a lookup term is not supported",
        ),
        (
            'a: "{{ lookup(\'hashi_vault\', \\"a:b token=x\\") }}"',
            "the inline option token= in a lookup term is not supported",
        ),
        (
            "a: \"{{ lookup('hashi_vault', {'a': {'b': 'p'}}, retries=3) }}\"",
            "the lookup keyword retries is not supported",
        ),
    ],
)
def test_mixed_quotes_and_nested_arguments_are_parsed(repo, text, reason):
    assert _reasons(repo, text + "\n") == [reason]


def test_a_string_without_an_end_gives_no_keyword(repo):
    assert _reasons(repo, "a: lookup('hashi_vault', 'p', 'x, s3cr3t=\n") == []
