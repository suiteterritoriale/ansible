# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
name: hashi_vault
short_description: Read a secret from OpenBao or HashiCorp Vault with a token
description:
  - This lookup reads one secret from an OpenBao or HashiCorp Vault server, with one HTTP GET.
  - Each term is C(path[:field]). The lookup splits the term on the last C(:).
  - The lookup removes one C(secret=) prefix from a term, as the C(community.hashi_vault) lookup accepted it. It refuses the other inline options.
  - The path includes the KV v2 C(data/) segment, for example C(kv/data/app:password).
  - For a KV v2 secret, the lookup returns the C(data.data) dict, or the value of the field in it.
  - For another secret engine, the lookup returns the C(data) dict, or the value of the field in it.
  - The lookup follows at most 3 redirects of a standby node to the active node, only from HTTPS to HTTPS and to the same path.
  - The lookup fails when the token, the URL, the secret or the field is missing, or when the server refuses the access.
  - It never returns an empty value, and it never writes the token or a secret value in a message.
  - The lookup fails when a keyword is not one of its options.
  - The lookup verifies the certificate of the server with the CA store of the operating system, not with C(certifi), unless O(ca_cert) is set.
  - A host that runs Ansible from a C(pipx) install must thus have up-to-date CA certificates.
  - In the URL, write C(@), C(/), C(?) and C(#) of a password as C(%40), C(%2F), C(%3F) and C(%23).
  - The lookup also refuses C(@) in the path of the URL.
  - The lookup does not support C(VAULT_SKIP_VERIFY). Use the C(ansible_hashi_vault_validate_certs) variable.
  - The lookup does not support C(REQUESTS_CA_BUNDLE). Use the C(ansible_hashi_vault_ca_cert) variable or C(VAULT_CACERT).
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
options:
  _terms:
    description: The secret references, as C(path[:field]).
    required: true
    type: list
    elements: str
  url:
    description: The URL of the server, without the C(/v1) suffix.
    type: str
    env:
      - name: VAULT_ADDR
      - name: ANSIBLE_HASHI_VAULT_ADDR
    vars:
      - name: ansible_hashi_vault_url
      - name: ansible_hashi_vault_addr
  namespace:
    description:
      - The namespace of the secret. The lookup sends it in the C(X-Vault-Namespace) header.
    type: str
    env:
      - name: VAULT_NAMESPACE
      - name: ANSIBLE_HASHI_VAULT_NAMESPACE
    vars:
      - name: ansible_hashi_vault_namespace
  validate_certs:
    description: Verify the TLS certificate of the server.
    type: bool
    default: true
    vars:
      - name: ansible_hashi_vault_validate_certs
  auth_method:
    description:
      - The authentication method. The lookup supports only C(token).
    type: str
    default: token
    vars:
      - name: ansible_hashi_vault_auth_method
  token:
    description:
      - The token. When it is not set, the lookup reads O(token_file) in O(token_path).
    type: str
    env:
      - name: VAULT_TOKEN
      - name: ANSIBLE_HASHI_VAULT_TOKEN
    vars:
      - name: ansible_hashi_vault_token
  token_path:
    description: The directory of the token file, as in the C(community.hashi_vault) lookup.
    type: path
    default: "~"
    env:
      - name: ANSIBLE_HASHI_VAULT_TOKEN_PATH
    vars:
      - name: ansible_hashi_vault_token_path
  token_file:
    description: The name of the file that C(bao login) or C(vault login) writes.
    type: str
    default: .vault-token
    env:
      - name: ANSIBLE_HASHI_VAULT_TOKEN_FILE
    vars:
      - name: ansible_hashi_vault_token_file
  ca_cert:
    description: The CA bundle that verifies the certificate of the server.
    type: path
    env:
      - name: VAULT_CACERT
      - name: ANSIBLE_HASHI_VAULT_CA_CERT
    vars:
      - name: ansible_hashi_vault_ca_cert
  timeout:
    description: The timeout of the HTTP request, in seconds.
    type: int
    default: 30
"""

EXAMPLES = r"""
- name: Read one field of a KV v2 secret
  ansible.builtin.debug:
    msg: "{{ lookup('suitenumerique.st.hashi_vault', 'kv/data/meet:django_secret_key') }}"

- name: Read all the fields of a KV v2 secret
  ansible.builtin.debug:
    msg: "{{ lookup('suitenumerique.st.hashi_vault', 'kv/data/meet') }}"
"""

RETURN = r"""
_raw:
  description: The value of the field, or the dict of the secret when the term has no field.
  type: list
  elements: raw
"""

import json
import netrc
import os
import re
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlsplit

from ansible.errors import AnsibleError, AnsibleOptionsError
from ansible.module_utils.urls import open_url
from ansible.plugins.lookup import LookupBase

# The old lookup accepted options such as token=... in the term.
INLINE_OPTION = re.compile(r"(^|\s)[A-Za-z_]+=")
SECRET_PREFIX = "secret="
REDIRECT_CODES = (301, 302, 303, 307, 308)
MAX_REDIRECTS = 3
# http.client shows a header value that it refuses, so the lookup checks it first.
HEADER_VALUE = re.compile(r"[!-~]+")


def base_url(url):
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc.rpartition('@')[2]}"


def check_url(url):
    try:
        parts = urlsplit(url)
        parts.port
    except ValueError:
        parts = None
    # An unencoded "/", "?" or "#" in a password moves the "@" out of the netloc.
    if (
        parts is None
        or parts.scheme not in ("http", "https")
        or not parts.hostname
        or parts.netloc.count("@") > 1
        or "@" in parts.path + parts.query + parts.fragment
    ):
        raise AnsibleError(
            "hashi_vault: the server URL is not valid. Set it to http(s)://host[:port]. "
            "In a password, write @, /, ? and # as %40, %2F, %3F and %23."
        )


def check_header_value(name, value):
    if not HEADER_VALUE.fullmatch(value):
        raise AnsibleError(
            f"hashi_vault: the {name} has a space, a line break, or a control or non-ASCII character."
        )


def split_term(term):
    path, sep, field = term.rpartition(":")
    if not sep:
        return term, None
    return path, field


def kv_payload(body):
    data = body.get("data") if isinstance(body, dict) else None
    if isinstance(data, dict) and "metadata" in data and "data" in data:
        return data["data"]
    return data


class LookupModule(LookupBase):

    def run(self, terms, variables=None, **kwargs):
        # A with_ loop on ansible-core 2.18 passes wantlist=True, and run() always returns a list.
        kwargs.pop("wantlist", None)
        unknown = sorted(set(kwargs) - (set(self.option_definitions) - {"_terms"}))
        if unknown:
            raise AnsibleError(f"hashi_vault: unknown lookup keyword(s): {', '.join(unknown)}.")
        try:
            self.set_options(var_options=variables, direct=kwargs)
        except AnsibleOptionsError:
            # The message of Ansible shows the value, which can be the token.
            raise AnsibleError(
                "hashi_vault: an option has a value of the wrong type. "
                "Check the lookup keywords and the ansible_hashi_vault_* variables."
            ) from None
        auth_method = self.get_option("auth_method")
        if auth_method != "token":
            raise AnsibleError(
                f"hashi_vault: the auth method '{auth_method}' is not supported. Set ansible_hashi_vault_auth_method to 'token'."
            )
        url = (self.get_option("url") or "").strip().rstrip("/")
        if not url:
            raise AnsibleError("hashi_vault: no server URL. Set ansible_hashi_vault_url or VAULT_ADDR.")
        check_url(url)
        token = self._token()
        check_header_value("token", token)
        return [self._read(url, token, term) for term in terms]

    def _token(self):
        token = (self.get_option("token") or "").strip()
        if token:
            return token
        token_path = os.path.join(self.get_option("token_path"), self.get_option("token_file"))
        try:
            with open(os.path.expanduser(token_path), encoding="utf-8") as f:
                token = f.read().strip()
        except FileNotFoundError:
            token = ""
        except UnicodeDecodeError:
            raise AnsibleError(f"hashi_vault: the token file {token_path} is not UTF-8 text.") from None
        except OSError as e:
            raise AnsibleError(f"hashi_vault: cannot read the token file {token_path}: {e.strerror}.") from None
        if not token:
            raise AnsibleError(
                f"hashi_vault: no token. Set VAULT_TOKEN, or run `bao login` to write {token_path}."
            )
        return token

    def _read(self, url, token, term):
        term = term.strip()
        # The old lookup accepted secret=path[:field], and deployments use it.
        if term.startswith(SECRET_PREFIX):
            term = term[len(SECRET_PREFIX):]
        if INLINE_OPTION.search(term):
            raise AnsibleError(
                "hashi_vault: a term must be [secret=]path[:field]. Set the other options as lookup keywords or variables, not in the term."
            )
        path, field = split_term(term)
        path = path.strip("/")
        if not path:
            raise AnsibleError(f"hashi_vault: the term '{term}' has no secret path.")
        body = self._get(f"{url}/v1/{quote(path, safe='/:@')}", token, path)
        secret = kv_payload(body)
        if not isinstance(secret, dict) or not secret:
            raise AnsibleError(f"hashi_vault: the secret '{path}' is not found or has no data.")
        if field is None:
            return secret
        if field not in secret:
            raise AnsibleError(f"hashi_vault: the field '{field}' is not found in the secret '{path}'.")
        value = secret[field]
        if value is None or value == "":
            raise AnsibleError(f"hashi_vault: the field '{field}' of the secret '{path}' is empty.")
        return value

    def _get(self, url, token, path):
        headers = {"X-Vault-Token": token}
        namespace = (self.get_option("namespace") or "").strip()
        if namespace:
            check_header_value("namespace", namespace)
            headers["X-Vault-Namespace"] = namespace
        for dummy in range(MAX_REDIRECTS + 1):
            try:
                response = open_url(
                    url,
                    method="GET",
                    headers=headers,
                    validate_certs=self.get_option("validate_certs"),
                    ca_path=self.get_option("ca_cert"),
                    timeout=self.get_option("timeout"),
                    follow_redirects="none",
                )
                raw = response.read()
                break
            except HTTPError as e:
                location = e.headers.get("Location") if e.headers else None
                if e.code not in REDIRECT_CODES or not location:
                    raise self._http_error(e.code, path) from None
                url = self._redirect_target(url, location, path)
            except netrc.NetrcParseError:
                raise AnsibleError("hashi_vault: cannot parse the netrc file.") from None
            except (URLError, OSError) as e:
                reason = getattr(e, "reason", None) or e
                raise AnsibleError(f"hashi_vault: cannot connect to {base_url(url)}: {reason}.") from None
            except (HTTPException, ValueError) as e:
                # The message of these errors can contain a part of a URL with a password.
                raise AnsibleError(
                    f"hashi_vault: the request to {base_url(url)} failed ({type(e).__name__})."
                ) from None
        else:
            raise AnsibleError(f"hashi_vault: more than {MAX_REDIRECTS} redirects for the secret '{path}'.")
        try:
            return json.loads(raw)
        except ValueError:
            raise AnsibleError(f"hashi_vault: the server returned a response that is not JSON for the secret '{path}'.") from None

    @staticmethod
    def _redirect_target(url, location, path):
        # A standby node redirects to the same path on the active node. The
        # token goes with the request, so the lookup follows nothing else.
        try:
            target = urljoin(url, location)
            source, dest = urlsplit(url), urlsplit(target)
        except ValueError:
            raise AnsibleError(
                f"hashi_vault: {base_url(url)} sent a redirect that is not valid for the secret '{path}'."
            ) from None
        if source.scheme != "https" or dest.scheme != "https" or source.path != dest.path:
            # An "@" after the netloc shows that the netloc can be a part of a password.
            shown = "another URL" if "@" in dest.path + dest.query + dest.fragment else base_url(target)
            raise AnsibleError(
                f"hashi_vault: {base_url(url)} redirected the request for the secret '{path}' to {shown}. "
                "The lookup follows a redirect only from HTTPS to HTTPS, to the same path. "
                "Set ansible_hashi_vault_url to the active node."
            )
        return target

    @staticmethod
    def _http_error(code, path):
        if code in (401, 403):
            return AnsibleError(
                f"hashi_vault: access denied to the secret '{path}' (HTTP {code}). Check the token and its policy."
            )
        if code == 404:
            return AnsibleError(f"hashi_vault: the secret '{path}' is not found (HTTP 404).")
        return AnsibleError(f"hashi_vault: the server returned HTTP {code} for the secret '{path}'.")
