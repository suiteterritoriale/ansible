"""Find and replace the `community.hashi_vault` lookup in the committed tree.

st-cli 0.9.0 replaced it with the lookup of the collection, and no longer
installs `community.hashi_vault` from Galaxy, so a deploy with the old name
fails. `st-cli upgrade` replaces the name; `deploy` and `reset` refuse a tree
that still contains it.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path

from . import appmeta, paths
from .errors import StCliError
from .secretbackend import LOOKUP_NAME

# A plugin name must follow the dot, so a sentence that ends with the name passes.
# `.git` ends the URL of the source repository of the collection.
_OLD_PLUGIN = re.compile(r"community\.hashi_vault\.(?!git\b)[a-z_]")
# Only the name changes, so the replacement also covers a term built with an
# expression, such as 'kv/data/' + st_env + '/app:key'.
_OLD_LOOKUP = re.compile(r"(?:\b|(?<=with_))community\.hashi_vault\.hashi_vault\b")
_SHORT_LOOP = re.compile(r"\bwith_hashi_vault(?=[ \t]*:)")
# ansible-core redirects the short name to community.hashi_vault.hashi_vault.
# A quote can be escaped: \" in YAML or JSON, '' in a single-quoted YAML scalar.
_CALL = r"""(\b(?:lookup|query|q)\s*\(\s*)(\\["']|''|['"])"""
_SHORT_LOOKUP = re.compile(_CALL + r"hashi_vault\2")
_ANY_LOOKUP = re.compile(
    _CALL + r"(?:community\.hashi_vault\.|suitenumerique\.st\.)?hashi_vault\2"
)

_SKIPPED_DIRS = frozenset(
    {
        ".env",
        ".git",
        ".hg",
        ".svn",
        ".st-cli",
        ".venv",
        ".idea",
        ".vscode",
        "__pycache__",
    }
    | {".mypy_cache", ".pytest_cache", ".ruff_cache"}
)
# Documentation and editor backups: Ansible does not load them.
_SKIPPED_SUFFIXES = (".md", ".markdown", ".rst", ".adoc", "~", ".bak", ".orig")
_SKIPPED_SUFFIXES += (".rej", ".swp", ".swo", ".txt", ".log")

# The options of plugins/lookup/hashi_vault.py, then those of every lookup.
_KEYWORDS = frozenset(
    {"url", "namespace", "validate_certs", "auth_method", "token", "token_path"}
    | {"token_file", "ca_cert", "timeout", "wantlist", "errors", "allow_unsafe"}
)
_AUTH_METHOD_VAR = re.compile(
    r"""\bansible_hashi_vault_auth_method["']?[ \t]*[:=](?!=)[ \t]*["']?([^\s"'#,}]+)"""
)
# The same pattern as INLINE_OPTION in the lookup plugin.
_INLINE_OPTION = re.compile(r"(?:^|\s)([A-Za-z_]+)=")
# Only these names go in a reason: another name can be a part of a secret.
_OLD_OPTIONS = _KEYWORDS | frozenset(
    {"role_id", "secret_id", "username", "password", "mount_point", "jwt", "role"}
    | {"proxies", "retries", "retry_action", "return_format", "token_validate"}
)
# A string literal, also with the quotes that YAML or JSON escape.
_STRING = re.compile(r"""\\?(''|['"])(.*?)\\?\1""")
_GROUP = re.compile(r"\([^()]*\)|\[[^][]*\]|\{[^{}]*\}")
_KEYWORD = re.compile(r"(?:^|,)\s*([A-Za-z_]\w*)\s*=(?!=)")


def _uses_old(text: str) -> bool:
    if any(p.search(text) for p in (_OLD_LOOKUP, _SHORT_LOOKUP, _SHORT_LOOP)):
        return True
    # A comment about another plugin gives the operator nothing to change.
    return bool(_OLD_PLUGIN.search(_without_comments(text)))


def _without_comments(text: str) -> str:
    text = re.sub(r"\{#.*?#\}", "", text, flags=re.DOTALL)
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith(("#", ";"))
    )


def _rename(text: str) -> str:
    text = _OLD_LOOKUP.sub(LOOKUP_NAME, text)
    text = _SHORT_LOOP.sub(f"with_{LOOKUP_NAME}", text)
    return _SHORT_LOOKUP.sub(lambda m: f"{m[1]}{m[2]}{LOOKUP_NAME}{m[2]}", text)


def manifest_pairs(m) -> set[tuple[str, str]]:
    """Every (app, env) that `.st-cli.yml` knows."""
    return {(u.app, u.env) for u in m.units} | {(s.app, s.env) for s in m.secrets}


def files_with_old_name(
    pairs: Iterable[tuple[str, str]], strict: bool = True
) -> list[Path]:
    """The text files of `pairs` that use the old lookup.

    `strict=False` skips a directory that cannot be read.
    """
    return [p for p in _env_files(pairs, strict) if _uses_old(_text(p))]


def _env_files(pairs: Iterable[tuple[str, str]], strict: bool) -> list[Path]:
    found: list[Path] = []
    for app, env in sorted(set(pairs)):
        env_dir = paths.repo_root() / app / env
        try:
            if env_dir.is_dir():
                found.extend(_ansible_files(app, env_dir, strict))
        except OSError as e:
            if strict:
                raise _cannot("read", e.filename or env_dir, e) from None
    return found


def _cannot(action: str, path: Path | str, e: OSError) -> StCliError:
    return StCliError(f"Cannot {action} {path}: {e.strerror}.")


def _raise(e: OSError) -> None:
    raise e


def _is_skipped(name: str) -> bool:
    return (
        name == ".env"
        or name.startswith((".env.", ".#"))
        or (name.startswith("#") and name.endswith("#"))
        or name.endswith(_SKIPPED_SUFFIXES)
    )


def _component_keys(app: str) -> set[str]:
    try:
        return {c.key for c in appmeta.load_app(app).components}
    except StCliError:
        return set()


def _ansible_files(app: str, env_dir: Path, strict: bool) -> list[Path]:
    # Ansible also loads files without an extension, JSON files and templates.
    files: list[Path] = []
    for root, dirs, names in os.walk(env_dir, onerror=_raise if strict else None):
        dirs[:] = [
            d for d in dirs if d not in _SKIPPED_DIRS and not d.startswith(".env.")
        ]
        files.extend(Path(root) / name for name in names)
    # os.walk does not enter a linked component directory, but generate reads
    # these two files through it. Another link must not widen the scan.
    keys = _component_keys(app)
    for component in env_dir.iterdir():
        if component.name in keys and component.is_symlink() and component.is_dir():
            files.extend(
                component / name
                for name in ("vars.yml", "vault.yml")
                if (component / name).is_file()
            )
    # When two paths reach one file, keep the direct path: migrate can write it.
    by_target: dict[Path, Path] = {}
    for p in sorted(files, key=lambda p: (_is_linked(p), str(p))):
        try:
            target = p.resolve()
            if p.is_file() and not (_is_skipped(p.name) or _is_skipped(target.name)):
                by_target.setdefault(target, p)
        except OSError:
            # A directory without the search permission lists its files.
            if strict:
                raise
    return sorted(by_target.values())


def _bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as e:
        raise _cannot("read", path, e) from None


def _text(path: Path) -> str:
    """The content of a text file, or an empty string for a binary file."""
    data = _bytes(path)
    return "" if b"\0" in data else data.decode("utf-8", errors="replace")


def _is_linked(path: Path) -> bool:
    """True when the file or one of its parents is a symbolic link."""
    root = paths.repo_root()
    return path.resolve() != root.resolve() / path.relative_to(root)


def migrate(pairs: Iterable[tuple[str, str]]) -> tuple[list[Path], list[Path]]:
    """Replace the old lookup name in place.

    Returns the changed files, and the files that still use the old name, which
    the operator must change by hand: a file reached through a symbolic link,
    which can point out of the repository, a file that is not UTF-8, or a file
    that refers to another `community.hashi_vault` plugin.
    """
    pairs = set(pairs)
    changed: list[Path] = []
    try:
        for path in files_with_old_name(pairs):
            if _is_linked(path):
                continue
            try:
                text = _bytes(path).decode("utf-8")
            except UnicodeDecodeError:
                continue
            new_text = _rename(text)
            if new_text != text:
                try:
                    path.write_bytes(new_text.encode("utf-8"))
                except OSError as e:
                    raise _cannot("write", path, e) from None
                changed.append(path)
        # Scan again: a link to a file that changed is now correct.
        remaining = files_with_old_name(pairs)
    except StCliError as e:
        raise StCliError(
            f"{e} The migration is not complete. Correct the problem, then run "
            "`st-cli upgrade` again to continue it."
        ) from None
    return changed, remaining


def unsupported_options(pairs: Iterable[tuple[str, str]]) -> list[tuple[Path, str]]:
    """The settings that the new lookup can refuse, as (file, reason).

    This is a best effort on the text of the files. A reason never contains a
    value, because the value can be a secret.
    """
    return [
        (path, reason)
        for path in _env_files(pairs, strict=False)
        for reason in sorted(_refused(_text(path)))
    ]


def _refused(text: str) -> set[str]:
    text = _without_comments(text)
    reasons = {
        "ansible_hashi_vault_auth_method is not token"
        for m in _AUTH_METHOD_VAR.finditer(text)
        if m[1].lower() not in ("token", "null", "~")
        # An expression, a tag, a block scalar or an alias: the value is unknown.
        and not m[1].startswith(("{", "!", ">", "|", "&", "*"))
    }
    for call in _ANY_LOOKUP.finditer(text):
        rest = text[call.end() : call.end() + 500]
        term = _STRING.search(rest)
        if term:
            for name in _INLINE_OPTION.findall(term[2].removeprefix("secret=")):
                if name in _OLD_OPTIONS:
                    reasons.add(
                        f"the inline option {name}= in a lookup term is not supported"
                    )
        code, found = _STRING.sub("_", rest), 1
        while found:
            code, found = _GROUP.subn("_", code)
        # A quote that stays opens a string without an end: it can hold a secret.
        code = re.split(r"""[)'"]""", code)[0]
        reasons.update(
            f"the lookup keyword {name} is not supported"
            for name in _KEYWORD.findall(code)
            if name not in _KEYWORDS
        )
    return reasons


def require_migrated(app: str, env: str) -> None:
    """Raise when the tree of (app, env) still refers to `community.hashi_vault`."""
    files = files_with_old_name([(app, env)], strict=False)
    if not files:
        return
    listed = "\n".join(f"  - {p.relative_to(paths.repo_root())}" for p in files)
    raise StCliError(
        f"These files use the community.hashi_vault lookup, which st-cli no "
        f"longer installs:\n{listed}\n"
        f"Run `st-cli upgrade` to replace it with {LOOKUP_NAME}, then commit "
        "the changes. Change by hand a file that upgrade reports as manual."
    )
