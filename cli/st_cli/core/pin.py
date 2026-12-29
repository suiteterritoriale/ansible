"""Check the `.st-cli.yml` pins.

`.st-cli.yml` records the CLI version last used to bootstrap the repo, in
`versions.cli`. `compare` tells a caller whether the installed `st_cli`
build matches that pin.
"""

from __future__ import annotations

import os
import re
from enum import Enum
from pathlib import Path

import st_cli

from . import paths, upgrades
from .errors import StCliError
from .models import StCliManifest

SOURCE_ENV = "ST_CLI_COLLECTION_SOURCE"

_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
# Older releases declare Galaxy dependencies, which `--no-deps` does not install.
_FIRST_STANDALONE = "0.9.0"


class PinState(str, Enum):
    """How the installed CLI version relates to the `.st-cli.yml` pin."""

    ALIGNED = "aligned"
    CLI_OLDER = "cli_older"
    CLI_NEWER = "cli_newer"
    UNKNOWN = "unknown"


def compare(m: StCliManifest) -> PinState:
    """Compare the installed CLI version against `m.cli_version`.

    Return UNKNOWN when the pin is empty or when either version does not
    match the `X.Y.Z` shape.
    """
    if not m.cli_version:
        return PinState.UNKNOWN
    if not _VERSION_RE.match(m.cli_version) or not _VERSION_RE.match(
        st_cli.__version__
    ):
        return PinState.UNKNOWN
    installed = upgrades.parse_version(st_cli.__version__)
    pinned = upgrades.parse_version(m.cli_version)
    if installed == pinned:
        return PinState.ALIGNED
    if installed < pinned:
        return PinState.CLI_OLDER
    return PinState.CLI_NEWER


def require_not_older(m: StCliManifest, retry_hint: str) -> None:
    """Raise StCliError when the installed CLI is older than the pin.

    `retry_hint` ends the message sentence, so a caller can name its own
    next step, for example "then retry." or "then re-run `st-cli upgrade`."
    """
    if compare(m) is not PinState.CLI_OLDER:
        return
    from . import upstream  # local import: upstream.py imports this module

    raise StCliError(
        f"st-cli {st_cli.__version__} is older than the .st-cli.yml pin "
        f"{m.cli_version}. Run `{upstream.install_hint()}`, {retry_hint}"
    )


def source_path() -> Path | None:
    """Return the local collection of `ST_CLI_COLLECTION_SOURCE`, or None.

    Raise StCliError when the path does not exist.
    """
    source = os.environ.get(SOURCE_ENV)
    if not source:
        return None
    resolved = Path(source).expanduser()
    if not resolved.is_absolute():
        resolved = paths.repo_root() / resolved
    if not resolved.exists():
        raise StCliError(
            f"collection_source path not found: {resolved} (set via {SOURCE_ENV})."
        )
    return resolved


def require_installable(m: StCliManifest) -> None:
    """Raise StCliError when st-cli cannot install the pinned collection.

    A branch name and a commit SHA pass. A local source replaces the pin.
    """
    if source_path() is not None:
        return
    version = m.collection_version
    if not _VERSION_RE.match(version):
        return
    if upgrades.parse_version(version) < upgrades.parse_version(_FIRST_STANDALONE):
        next_step = "Run `st-cli upgrade`, then commit the changes."
        installed = st_cli.__version__
        # `upgrade` pins the installed version, which is also too old.
        if _VERSION_RE.match(installed) and upgrades.parse_version(
            installed
        ) < upgrades.parse_version(_FIRST_STANDALONE):
            next_step = (
                f"st-cli {installed} is also older, so `st-cli upgrade` cannot "
                "help. Name a branch in versions.collection, or set "
                f"{SOURCE_ENV}."
            )
        raise StCliError(
            f".st-cli.yml pins collection {version}. st-cli can install only "
            f"{_FIRST_STANDALONE} or later. {next_step}"
        )
