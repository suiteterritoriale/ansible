# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import json
import os
import stat
import sys
from contextlib import contextmanager

import pytest
from ansible.module_utils import basic

from ansible_collections.suitenumerique.st.plugins.modules import podman_login

try:
    from ansible.module_utils.testing import patch_module_args
except ImportError:  # ansible-core 2.18

    @contextmanager
    def patch_module_args(args):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": args}).encode())
            yield


REGISTRY = "registry.example.org"
PASSWORD = "password-value-never-shown"

FAKE_PODMAN = """
import json, os, sys

args = sys.argv[1:]
authfile = args[args.index("--authfile") + 1]
password = sys.stdin.read() if "--password-stdin" in args else args[args.index("--secret") + 1]
with open(__file__ + ".calls", "a") as f:
    f.write(json.dumps({"argv": args, "stdin": password if "--password-stdin" in args else None}) + "\\n")
if password.rstrip("\\n") == "wrong":
    sys.exit("invalid username/password")
auths = {}
if os.path.exists(authfile):
    with open(authfile) as f:
        auths = json.load(f)["auths"]
auths[args[-1]] = {"auth": args[args.index("--username") + 1] + ":" + password}
with open(authfile, "w") as f:
    json.dump({"auths": auths}, f)
"""


@pytest.fixture
def podman(tmp_path):
    path = tmp_path / "podman"
    path.write_text(f"#!{sys.executable}\n{FAKE_PODMAN}")
    path.chmod(0o755)
    return path


@pytest.fixture
def authfile(tmp_path):
    return tmp_path / "containers" / "auth.json"


@pytest.fixture
def login(podman, authfile, capsys):
    def run(check_mode=False, **params):
        args = {"registry": REGISTRY, "username": "deploy", "authfile": str(authfile), "executable": str(podman)}
        if "secret" not in params:
            args["password"] = PASSWORD
        args.update(params, _ansible_check_mode=check_mode)
        with patch_module_args(args), pytest.raises(SystemExit):
            podman_login.main()
        return json.loads(capsys.readouterr().out)

    return run


def calls(podman):
    return [json.loads(line) for line in (podman.parent / "podman.calls").read_text().splitlines()]


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def test_first_login(login, authfile):
    result = login()

    assert result["changed"] is True
    assert result["authfile"] == str(authfile)
    assert PASSWORD in authfile.read_text()
    assert mode(authfile) == 0o600
    assert mode(authfile.parent) == 0o700
    assert list(authfile.parent.iterdir()) == [authfile]


def test_no_change(login, authfile):
    login()
    before = authfile.stat()

    assert login()["changed"] is False
    assert authfile.stat().st_ino == before.st_ino
    assert authfile.stat().st_mtime_ns == before.st_mtime_ns


def test_changed_credentials(login, authfile):
    login()

    assert login(password="new-password")["changed"] is True
    assert "new-password" in authfile.read_text()
    assert mode(authfile) == 0o600


def test_wrong_password_keeps_the_file(login, authfile):
    login()
    authfile.chmod(0o644)
    before = authfile.read_bytes()

    result = login(password="wrong")

    assert result["msg"] == f"podman login to {REGISTRY} failed."
    assert result["rc"] == 1
    assert authfile.read_bytes() == before
    assert mode(authfile) == 0o644
    assert list(authfile.parent.iterdir()) == [authfile]


def test_check_mode_does_not_write(login, authfile):
    assert login(check_mode=True)["changed"] is True
    assert not authfile.parent.exists()

    login()
    before = authfile.read_bytes()

    assert login(check_mode=True, password="new-password")["changed"] is True
    assert login(check_mode=True)["changed"] is False
    assert authfile.read_bytes() == before
    assert list(authfile.parent.iterdir()) == [authfile]


def test_password_on_stdin_and_not_in_argv(login, podman):
    login()

    (call,) = calls(podman)
    assert "--password-stdin" in call["argv"]
    assert PASSWORD not in " ".join(call["argv"])
    assert call["stdin"] == f"{PASSWORD}\n"


def test_secret(login, podman, authfile):
    assert login(secret="registry-token")["changed"] is True

    (call,) = calls(podman)
    assert call["argv"][call["argv"].index("--secret") + 1] == "registry-token"
    assert "--password-stdin" not in call["argv"]
    assert call["stdin"] is None
    assert mode(authfile) == 0o600


@pytest.mark.parametrize("loose", [0o644, 0o640, 0o660, 0o700])
def test_loose_mode(login, authfile, loose):
    login()
    authfile.chmod(loose)
    before = authfile.stat()

    assert login()["changed"] is True
    assert mode(authfile) == 0o600
    assert authfile.stat().st_ino == before.st_ino
    assert login()["changed"] is False


def test_stricter_mode_stays(login, authfile):
    login()
    authfile.chmod(0o400)

    assert login()["changed"] is False
    assert mode(authfile) == 0o400


def test_loose_mode_in_check_mode(login, authfile):
    login()
    authfile.chmod(0o644)

    assert login(check_mode=True)["changed"] is True
    assert mode(authfile) == 0o644


def test_loose_mode_behind_a_symlink(login, authfile, tmp_path):
    login()
    target = tmp_path / "target.json"
    authfile.rename(target)
    authfile.symlink_to(target)
    target.chmod(0o644)

    assert login()["changed"] is True
    assert authfile.is_symlink()
    assert mode(target) == 0o600


def test_no_auth_file_after_the_login(login, podman, authfile):
    # A credential helper keeps the credentials out of the auth file.
    podman.write_text(f"#!{sys.executable}\n")

    assert login()["changed"] is False
    assert not authfile.exists()


def test_loose_file_of_another_user_is_replaced(login, authfile, monkeypatch):
    login()
    authfile.chmod(0o644)
    before = authfile.stat()
    chmod = os.chmod

    def refuse_the_auth_file(path, mode, **kwargs):
        if str(path) == str(authfile):
            raise PermissionError
        chmod(path, mode, **kwargs)

    monkeypatch.setattr(os, "chmod", refuse_the_auth_file)

    assert login()["changed"] is True
    assert mode(authfile) == 0o600
    assert authfile.stat().st_ino != before.st_ino
    assert list(authfile.parent.iterdir()) == [authfile]
