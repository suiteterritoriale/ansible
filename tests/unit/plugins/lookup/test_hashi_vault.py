# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import io
import json
import netrc
from http.client import InvalidURL
from urllib.error import HTTPError, URLError

import pytest
from ansible.errors import AnsibleError
from ansible.plugins.loader import lookup_loader

from ansible_collections.suitenumerique.st.plugins.lookup import hashi_vault

TOKEN = "s.token-value-never-shown"
SECRET = "secret-value-never-shown"
URL = "https://bao.example.org:8200"
KV2 = {"data": {"data": {"password": SECRET, "user": "app"}, "metadata": {"version": 3}}}


class FakeServer:
    def __init__(self, body=None, error=None):
        self.body = body
        self.error = error
        self.calls = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error is not None:
            raise self.error
        raw = self.body if isinstance(self.body, bytes) else json.dumps(self.body).encode()
        return io.BytesIO(raw)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    for name in ("TOKEN", "ADDR", "NAMESPACE", "CACERT"):
        monkeypatch.delenv(f"VAULT_{name}", raising=False)
        monkeypatch.delenv(f"ANSIBLE_HASHI_VAULT_{name}", raising=False)
    for name in ("TOKEN_PATH", "TOKEN_FILE", "CA_CERT"):
        monkeypatch.delenv(f"ANSIBLE_HASHI_VAULT_{name}", raising=False)
    return tmp_path


@pytest.fixture
def server(monkeypatch):
    def install(**kwargs):
        fake = FakeServer(**kwargs)
        monkeypatch.setattr(hashi_vault, "open_url", fake)
        return fake

    return install


def run(terms, variables=None, **kwargs):
    lookup = lookup_loader.get("suitenumerique.st.hashi_vault")
    variables = {"ansible_hashi_vault_url": URL} if variables is None else variables
    return lookup.run(terms, variables=variables, **kwargs)


def assert_no_leak(exc):
    assert TOKEN not in str(exc.value)
    assert SECRET not in str(exc.value)


def test_token_from_the_variable_and_kv2_field(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    assert run(["kv/data/app:password"]) == [SECRET]

    url, kwargs = fake.calls[0]
    assert url == f"{URL}/v1/kv/data/app"
    assert kwargs["method"] == "GET"
    assert kwargs["headers"] == {"X-Vault-Token": TOKEN}
    assert kwargs["validate_certs"] is True


def test_token_from_the_file(home, server):
    (home / ".vault-token").write_text(TOKEN + "\n")
    fake = server(body=KV2)

    assert run(["kv/data/app:user"]) == ["app"]
    assert fake.calls[0][1]["headers"] == {"X-Vault-Token": TOKEN}


def test_the_variable_wins_over_the_file(home, server, monkeypatch):
    (home / ".vault-token").write_text("file-token")
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    run(["kv/data/app:user"])
    assert fake.calls[0][1]["headers"] == {"X-Vault-Token": TOKEN}


def test_kv2_without_a_field_returns_the_dict(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body=KV2)

    assert run(["kv/data/app"]) == [{"password": SECRET, "user": "app"}]


def test_the_term_splits_on_the_last_colon(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body={"data": {"data": {"k": "v"}, "metadata": {}}})

    assert run(["kv/data/a:b/c:k"]) == ["v"]
    assert fake.calls[0][0] == f"{URL}/v1/kv/data/a:b/c"


def test_a_kv1_response_returns_the_data(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body={"data": {"password": SECRET}})

    assert run(["secret/app:password"]) == [SECRET]


def test_validate_certs_and_url_come_from_the_variables(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)
    variables = {
        "ansible_hashi_vault_url": "https://other:8200/",
        "ansible_hashi_vault_validate_certs": False,
        "ansible_hashi_vault_auth_method": "token",
    }

    run(["kv/data/app:user"], variables=variables)

    assert fake.calls[0][0] == "https://other:8200/v1/kv/data/app"
    assert fake.calls[0][1]["validate_certs"] is False


def test_no_token(home, server):
    server(body=KV2)
    with pytest.raises(AnsibleError, match="no token"):
        run(["kv/data/app:password"])


def test_an_empty_token_file_is_no_token(home, server):
    (home / ".vault-token").write_text("\n")
    server(body=KV2)
    with pytest.raises(AnsibleError, match="no token"):
        run(["kv/data/app:password"])


def test_no_url(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body=KV2)
    with pytest.raises(AnsibleError, match="no server URL"):
        run(["kv/data/app:password"], variables={})


def test_another_auth_method(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body=KV2)
    variables = {"ansible_hashi_vault_url": URL, "ansible_hashi_vault_auth_method": "approle"}
    with pytest.raises(AnsibleError, match="'approle' is not supported"):
        run(["kv/data/app:password"], variables=variables)


@pytest.mark.parametrize("code", [401, 403])
def test_access_denied(home, server, monkeypatch, code):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    body = io.BytesIO(json.dumps({"errors": ["permission denied"]}).encode())
    server(error=HTTPError(URL, code, "denied", {}, body))
    with pytest.raises(AnsibleError, match="access denied") as exc:
        run(["kv/data/app:password"])
    assert_no_leak(exc)


def test_secret_not_found(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(error=HTTPError(URL, 404, "not found", {}, io.BytesIO(b"{}")))
    with pytest.raises(AnsibleError, match="'kv/data/app' is not found"):
        run(["kv/data/app:password"])


def test_a_deleted_kv2_version_is_not_found(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body={"data": {"data": None, "metadata": {"deletion_time": "x"}}})
    with pytest.raises(AnsibleError, match="not found or has no data"):
        run(["kv/data/app:password"])


def test_field_not_found(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body=KV2)
    with pytest.raises(AnsibleError, match="field 'missing' is not found") as exc:
        run(["kv/data/app:missing"])
    assert_no_leak(exc)


def test_an_empty_field_fails(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body={"data": {"data": {"password": ""}, "metadata": {}}})
    with pytest.raises(AnsibleError, match="is empty"):
        run(["kv/data/app:password"])


def test_another_http_error(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(error=HTTPError(URL, 503, "sealed", {}, io.BytesIO(b"{}")))
    with pytest.raises(AnsibleError, match="HTTP 503") as exc:
        run(["kv/data/app:password"])
    assert_no_leak(exc)


def test_a_connection_error(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(error=URLError("connection refused"))
    with pytest.raises(AnsibleError, match="cannot connect to https://bao.example.org:8200") as exc:
        run(["kv/data/app:password"])
    assert_no_leak(exc)


def test_a_response_that_is_not_json(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body=b"<html>")
    with pytest.raises(AnsibleError, match="not JSON"):
        run(["kv/data/app:password"])


@pytest.mark.parametrize("source", ["variable", "env"])
def test_token_from_the_aliases_of_the_old_lookup(home, server, monkeypatch, source):
    (home / ".vault-token").write_text("file-token")
    variables = {"ansible_hashi_vault_url": URL}
    if source == "variable":
        variables["ansible_hashi_vault_token"] = TOKEN
    else:
        monkeypatch.setenv("ANSIBLE_HASHI_VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    assert run(["kv/data/app:password"], variables) == [SECRET]
    assert fake.calls[0][1]["headers"] == {"X-Vault-Token": TOKEN}


@pytest.mark.parametrize("source", ["variable", "env"])
def test_namespace_goes_in_the_header(home, server, monkeypatch, source):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    variables = {"ansible_hashi_vault_url": URL}
    if source == "variable":
        variables["ansible_hashi_vault_namespace"] = "team"
    else:
        monkeypatch.setenv("VAULT_NAMESPACE", "team")
    fake = server(body=KV2)

    run(["kv/data/app:password"], variables)

    assert fake.calls[0][1]["headers"] == {"X-Vault-Token": TOKEN, "X-Vault-Namespace": "team"}


@pytest.mark.parametrize(
    "term",
    [f"token={TOKEN} secret=kv/data/app:password", f"secret=kv/data/app:password token={TOKEN}"],
)
def test_an_inline_option_is_refused_before_the_request(home, server, monkeypatch, term):
    monkeypatch.setenv("VAULT_TOKEN", "ambient-token")
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="must be") as exc:
        run([term])

    assert fake.calls == []
    assert_no_leak(exc)


@pytest.mark.parametrize("field, expected", [("password", [SECRET]), (None, [KV2["data"]["data"]])])
def test_the_secret_prefix_of_the_old_lookup_is_removed(home, server, monkeypatch, field, expected):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)
    # The term that 'secret=kv/data/' + st_env + '/app:password' gives.
    term = "secret=kv/data/" + "prod" + "/app" + (f":{field}" if field else "")

    assert run([term]) == expected
    assert fake.calls[0][0] == f"{URL}/v1/kv/data/prod/app"


def test_only_one_secret_prefix_is_removed(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="must be"):
        run(["secret=secret=kv/data/app:password"])

    assert fake.calls == []


class RedirectingServer:
    """Answer with the redirects first, then with the body."""

    def __init__(self, locations, body=None, code=307):
        self.locations = list(locations)
        self.body = KV2 if body is None else body
        self.code = code
        self.calls = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.locations:
            raise HTTPError(url, self.code, "Redirect", {"Location": self.locations.pop(0)}, None)
        return io.BytesIO(json.dumps(self.body).encode())


@pytest.fixture
def redirecting(monkeypatch):
    def install(locations, code=307):
        fake = RedirectingServer(locations, code=code)
        monkeypatch.setattr(hashi_vault, "open_url", fake)
        return fake

    return install


def test_a_redirect_from_https_to_https_is_followed_with_the_token(home, redirecting, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    active = "https://bao-active.example.org:8200/v1/kv/data/app"
    fake = redirecting([active])

    assert run(["kv/data/app:password"]) == [SECRET]

    assert [c[0] for c in fake.calls] == [f"{URL}/v1/kv/data/app", active]
    assert fake.calls[1][1]["headers"] == {"X-Vault-Token": TOKEN}


def test_a_relative_redirect_is_resolved_against_the_server(home, redirecting, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = redirecting(["/v1/kv/data/app?x=1"])

    run(["kv/data/app:password"])

    assert fake.calls[1][0] == f"{URL}/v1/kv/data/app?x=1"


@pytest.mark.parametrize(
    ("url", "location"),
    [
        (URL, "http://bao-active.example.org:8200/v1/kv/data/app"),
        ("http://bao.example.org:8200", "http://bao-active.example.org:8200/v1/kv/data/app"),
    ],
)
def test_a_redirect_over_plain_http_is_refused(home, redirecting, monkeypatch, url, location):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = redirecting([location])

    with pytest.raises(AnsibleError, match="only from HTTPS to HTTPS") as exc:
        run(["kv/data/app:password"], {"ansible_hashi_vault_url": url})

    assert len(fake.calls) == 1
    assert_no_leak(exc)


def test_a_redirect_loop_ends(home, redirecting, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = redirecting([f"{URL}/v1/kv/data/app"] * 10)

    with pytest.raises(AnsibleError, match="more than 3 redirects"):
        run(["kv/data/app:password"])

    assert len(fake.calls) == 4


@pytest.mark.parametrize("code", [301, 302, 303, 307, 308])
def test_each_redirect_code_is_followed_with_the_namespace(home, redirecting, monkeypatch, code):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    monkeypatch.setenv("VAULT_NAMESPACE", "team")
    fake = redirecting(["https://bao-active.example.org:8200/v1/kv/data/app"], code=code)

    assert run(["kv/data/app:password"]) == [SECRET]
    assert fake.calls[1][1]["headers"] == {"X-Vault-Token": TOKEN, "X-Vault-Namespace": "team"}


@pytest.mark.parametrize(
    "location",
    ["https://login.example.org/sso?next=/v1/kv/data/app", "/v1/kv/data/other"],
)
def test_a_redirect_to_another_path_is_refused(home, redirecting, monkeypatch, location):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = redirecting([location])

    with pytest.raises(AnsibleError, match="same path") as exc:
        run(["kv/data/app:password"])

    assert len(fake.calls) == 1
    assert_no_leak(exc)


@pytest.mark.parametrize(
    ("variables", "env"),
    [
        ({"ansible_hashi_vault_addr": URL}, {}),
        ({}, {"ANSIBLE_HASHI_VAULT_ADDR": URL}),
        ({}, {"VAULT_ADDR": URL}),
    ],
)
def test_the_url_aliases_of_the_old_lookup(home, server, monkeypatch, variables, env):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    fake = server(body=KV2)

    run(["kv/data/app:password"], variables)

    assert fake.calls[0][0] == f"{URL}/v1/kv/data/app"


def test_the_namespace_alias_of_the_old_lookup(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    monkeypatch.setenv("ANSIBLE_HASHI_VAULT_NAMESPACE", "team")
    fake = server(body=KV2)

    run(["kv/data/app:password"])

    assert fake.calls[0][1]["headers"]["X-Vault-Namespace"] == "team"


@pytest.mark.parametrize("source", ["variable", "env"])
def test_the_token_file_in_the_token_directory(home, server, monkeypatch, source):
    token_dir = home / "tokens"
    token_dir.mkdir()
    (token_dir / "bao-token").write_text(TOKEN + "\n")
    (home / ".vault-token").write_text("default-file-token")
    variables = {"ansible_hashi_vault_url": URL}
    if source == "variable":
        variables["ansible_hashi_vault_token_path"] = str(token_dir)
        variables["ansible_hashi_vault_token_file"] = "bao-token"
    else:
        monkeypatch.setenv("ANSIBLE_HASHI_VAULT_TOKEN_PATH", str(token_dir))
        monkeypatch.setenv("ANSIBLE_HASHI_VAULT_TOKEN_FILE", "bao-token")
    fake = server(body=KV2)

    run(["kv/data/app:password"], variables)

    assert fake.calls[0][1]["headers"] == {"X-Vault-Token": TOKEN}


@pytest.mark.parametrize("source", ["variable", "VAULT_CACERT", "ANSIBLE_HASHI_VAULT_CA_CERT"])
def test_the_ca_bundle_goes_to_each_request(home, redirecting, monkeypatch, source, tmp_path):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    bundle = str(tmp_path / "ca.pem")
    variables = {"ansible_hashi_vault_url": URL}
    if source == "variable":
        variables["ansible_hashi_vault_ca_cert"] = bundle
    else:
        monkeypatch.setenv(source, bundle)
    fake = redirecting(["https://bao-active.example.org:8200/v1/kv/data/app"])

    run(["kv/data/app:password"], variables)

    assert [c[1]["ca_path"] for c in fake.calls] == [bundle, bundle]
    assert all(c[1]["validate_certs"] is True for c in fake.calls)


def test_no_ca_bundle_by_default(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    run(["kv/data/app:password"])

    assert fake.calls[0][1]["ca_path"] is None


@pytest.mark.parametrize(
    ("option", "name", "alias"),
    [
        ("url", "VAULT_ADDR", "ANSIBLE_HASHI_VAULT_ADDR"),
        ("namespace", "VAULT_NAMESPACE", "ANSIBLE_HASHI_VAULT_NAMESPACE"),
        ("token", "VAULT_TOKEN", "ANSIBLE_HASHI_VAULT_TOKEN"),
        ("ca_cert", "VAULT_CACERT", "ANSIBLE_HASHI_VAULT_CA_CERT"),
    ],
)
def test_the_ansible_env_name_wins_over_the_vault_name(home, monkeypatch, option, name, alias):
    monkeypatch.setenv(name, "/from-vault")
    monkeypatch.setenv(alias, "/from-ansible")
    lookup = lookup_loader.get("suitenumerique.st.hashi_vault")

    lookup.set_options()

    assert lookup.get_option(option) == "/from-ansible"


BAD_VALUES = [
    "first\nsecond",
    "first\r\nsecond",
    "first second",
    "first\tsecond",
    "first\x00second",
    "first\x7fsecond",
    "firsté",
    "first\u2603",
]


def assert_hidden(exc):
    error = exc.value
    while error is not None:
        assert "first" not in str(error)
        assert "second" not in str(error)
        error = error.__cause__ or (None if error.__suppress_context__ else error.__context__)


@pytest.mark.parametrize("value", BAD_VALUES)
@pytest.mark.parametrize("source", ["keyword", "variable", "file"])
def test_a_token_that_is_not_a_header_value_is_refused(home, server, source, value):
    variables = {"ansible_hashi_vault_url": URL}
    kwargs = {}
    if source == "keyword":
        kwargs["token"] = value
    elif source == "variable":
        variables["ansible_hashi_vault_token"] = value
    else:
        (home / ".vault-token").write_bytes(value.encode())
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="the token has") as exc:
        run(["kv/data/app:password"], variables, **kwargs)

    assert fake.calls == []
    assert_hidden(exc)


@pytest.mark.parametrize("name", ["VAULT_TOKEN", "ANSIBLE_HASHI_VAULT_TOKEN"])
def test_a_token_with_a_line_break_from_the_env_is_refused(home, server, monkeypatch, name):
    monkeypatch.setenv(name, "first\nsecond")
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="the token has") as exc:
        run(["kv/data/app:password"])

    assert fake.calls == []
    assert_hidden(exc)


def test_a_token_file_that_is_not_utf8_is_refused(home, server):
    (home / ".vault-token").write_bytes(b"first\xffsecond")
    server(body=KV2)

    with pytest.raises(AnsibleError, match="not UTF-8") as exc:
        run(["kv/data/app:password"])

    assert_hidden(exc)


@pytest.mark.parametrize("value", BAD_VALUES)
def test_a_namespace_that_is_not_a_header_value_is_refused(home, server, monkeypatch, value):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="the namespace has") as exc:
        run(["kv/data/app:password"], namespace=value)

    assert fake.calls == []
    assert_hidden(exc)


@pytest.mark.parametrize("keyword", ["return_format", "cacert", "proxies", "retries", "_terms"])
def test_an_unknown_keyword_is_refused(home, server, monkeypatch, keyword):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match=f"unknown lookup keyword.*{keyword}") as exc:
        run(["kv/data/app:password"], **{keyword: SECRET})

    assert fake.calls == []
    assert_no_leak(exc)


def test_wantlist_from_a_with_loop_is_accepted(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(body=KV2)

    assert run(["kv/data/app:user"], wantlist=True) == ["app"]


def test_all_the_documented_keywords_are_accepted(home, server):
    fake = server(body=KV2)

    assert run(
        ["kv/data/app:user"],
        {},
        url=URL,
        namespace="team",
        validate_certs=False,
        auth_method="token",
        token=TOKEN,
        token_path=str(home),
        token_file="bao-token",
        ca_cert="/ca.pem",
        timeout=5,
    ) == ["app"]
    assert fake.calls[0][1]["timeout"] == 5


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("https://user:first@bao.example.org:8200", "https://bao.example.org:8200"),
        ("https://user:first@[2001:db8::1]:8200", "https://[2001:db8::1]:8200"),
        ("https://[2001:db8::1]", "https://[2001:db8::1]"),
    ],
)
@pytest.mark.parametrize("error", [URLError("refused"), InvalidURL("nonnumeric port: 'first'"), ValueError("first")])
def test_a_connection_error_does_not_show_the_password(home, server, monkeypatch, url, shown, error):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(error=error)

    with pytest.raises(AnsibleError) as exc:
        run(["kv/data/app:password"], url=url)

    assert shown in str(exc.value)
    assert_hidden(exc)


@pytest.mark.parametrize(
    "url",
    [
        "https://user:first",
        "https://user:12/second@bao.example.org",
        "https://user:first?second@bao.example.org",
        "https://user:first#second@bao.example.org",
        "https://user:12?second@bao.example.org",
        "https://user:12#second@bao.example.org",
        "https://user:fi@rst@bao.example.org",
        "https://bao.example.org:first",
        "https://bao.example.org:99999",
        "https://[first]:8200",
        "https://[first",
        "user:first@bao.example.org",
        "ftp://user:first@bao.example.org",
    ],
)
def test_a_url_that_is_not_valid_is_refused_and_not_shown(home, server, monkeypatch, url):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="URL is not valid") as exc:
        run(["kv/data/app:password"], url=url)

    assert fake.calls == []
    assert_hidden(exc)


@pytest.mark.parametrize(
    "location",
    [
        "/v1/kv/data/other",
        "http://user:first@other/v1/kv/data/app",
        "https://[first]/v1/kv/data/app",
        "https://user:12/first@other/v1/kv/data/app",
    ],
)
def test_a_refused_redirect_does_not_show_the_password(home, redirecting, monkeypatch, location):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    redirecting([location])

    with pytest.raises(AnsibleError, match="redirect") as exc:
        run(["kv/data/app:password"], url="https://user:first@bao.example.org:8200")

    assert_hidden(exc)


@pytest.mark.parametrize("kwargs", [{"token": [TOKEN]}, {"namespace": {"a": TOKEN}}, {"url": [TOKEN]}])
def test_an_option_of_the_wrong_type_does_not_show_the_value(home, server, kwargs):
    fake = server(body=KV2)

    with pytest.raises(AnsibleError, match="wrong type") as exc:
        run(["kv/data/app:password"], **kwargs)

    assert fake.calls == []
    assert_no_leak(exc)
    assert exc.value.__suppress_context__


def test_a_netrc_file_that_is_not_valid_is_not_shown(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    server(error=netrc.NetrcParseError(f"bad follower token {SECRET}"))

    with pytest.raises(AnsibleError, match="netrc") as exc:
        run(["kv/data/app:password"])

    assert_no_leak(exc)
    assert exc.value.__suppress_context__


def test_a_line_break_around_the_url_is_removed(home, server, monkeypatch):
    monkeypatch.setenv("VAULT_TOKEN", TOKEN)
    fake = server(body=KV2)

    run(["kv/data/app:password"], url=f"{URL}/\n")

    assert fake.calls[0][0] == f"{URL}/v1/kv/data/app"
