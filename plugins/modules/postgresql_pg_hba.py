#!/usr/bin/python
# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: postgresql_pg_hba
short_description: Make a rule present in a pg_hba.conf file
description:
  - This module makes one rule present in a C(pg_hba.conf) file.
  - The values of O(contype), O(databases), O(users), and O(address) identify a rule.
  - If a rule with these values has the same method and options, the module keeps its line.
  - If a rule with these values has another method or other options, the module replaces its line at the same position.
  - If several rules have these values, the module keeps only the position of the first one and removes the others.
  - A catch-all rule has V(all) as O(databases) and as O(users).
  - If no rule has these values, the module inserts the new rule above the first catch-all rule of the file.
  - The module appends the new rule at the end if it is a catch-all rule, or if the file has no catch-all rule.
  - The module does not sort or format the file, and does not change the other lines.
  - The order of the rules is important, because PostgreSQL uses the first rule that matches a connection.
    As a result, an earlier and broader rule can hide a new rule.
  - The module does not connect to PostgreSQL and does not reload it.
  - The module does not read the files of C(include) directives.
  - The module does not move existing rules, so a rule from a later run goes below the earlier rules of its group.
version_added: "0.9.0"
author: Suite Territoriale (@suitenumerique)
options:
  dest:
    description: The path of the C(pg_hba.conf) file. The file must exist.
    type: path
    required: true
  contype:
    description: The connection type of the rule.
    type: str
    required: true
    choices: [local, host, hostssl, hostnossl, hostgssenc, hostnogssenc]
  databases:
    description:
      - The database name, or a list of names with commas between them.
      - The module adds double quotes to a name that contains a space or C(#).
      - If such a name starts with C(+), C(@), or C(/), write the quotes after this character, for example C(+"my group").
    type: str
    default: all
  users:
    description:
      - The user name, or a list of names with commas between them.
      - The module adds double quotes to a name that contains a space or C(#).
      - If such a name starts with C(+), C(@), or C(/), write the quotes after this character, for example C(+"my group").
    type: str
    default: all
  address:
    description:
      - A CIDR address, a host name, V(all), V(samehost), or V(samenet).
      - It is required if O(contype) is not V(local), and the module rejects it if O(contype) is V(local).
      - The module does not accept an IP address with a separate netmask.
        It keeps such lines of the file, and they never identify the same rule as O(address).
      - The module compares addresses as text, so two forms of one address are different.
    type: str
  method:
    description: The authentication method, for example C(scram-sha-256).
    type: str
    required: true
  options:
    description:
      - The authentication options. The module writes them after the method, without changes.
      - A C(#) must be inside double quotes, because it starts a comment in other positions.
      - This value can contain a secret.
    type: str
attributes:
  check_mode:
    description: The module does not write the file.
    support: full
  diff_mode:
    description: The diff contains the full file, which can contain secrets.
    support: full
notes:
  - Set C(no_log) on the task if O(options) or a line of the file contains a secret.
  - A replaced line does not keep its comment.
"""

EXAMPLES = r"""
- name: Let the application connect from its network
  suitenumerique.st.postgresql_pg_hba:
    dest: /etc/postgresql/17/main/pg_hba.conf
    contype: host
    databases: app
    users: app
    address: 10.0.0.0/24
    method: scram-sha-256

- name: Let the postgres user connect on the Unix socket
  suitenumerique.st.postgresql_pg_hba:
    dest: /etc/postgresql/17/main/pg_hba.conf
    contype: local
    users: postgres
    method: peer
"""

RETURN = r""" # """

import ipaddress
import os
import re
import socket
import tempfile
from collections import namedtuple

from ansible.module_utils.basic import AnsibleModule

CONTYPES = ("local", "host", "hostssl", "hostnossl", "hostgssenc", "hostnogssenc")
ADDRESS_KEYWORDS = ("all", "samehost", "samenet")
DATABASE_KEYWORDS = ("all", "sameuser", "samerole", "samegroup", "replication")
BLANKS = " \t\r"
NAME = re.compile(r'(?:[^ \t\r,#"]|"(?:[^"]|"")*")+')
UNQUOTED_COMMA = re.compile(r',(?=(?:[^"]*"[^"]*")*[^"]*$)')

CATCH_ALL = ((("all", False),),) * 2
Rule = namedtuple("Rule", ["key", "auth"])


def tokenise(line):
    """Split a logical line into fields. A field is a list of (value, starts_with_quote) tokens."""
    fields = []
    field = []
    i = 0
    while i < len(line):
        if line[i] in BLANKS or line[i] == ",":
            i += 1
            continue
        if line[i] == "#":
            break
        value = ""
        in_quote = was_quote = quoted = comma = False
        while i < len(line) and (in_quote or line[i] not in BLANKS):
            char = line[i]
            if char == "#" and not in_quote:
                i = len(line)
                break
            i += 1
            if char == "," and not in_quote:
                comma = True
                break
            if char != '"' or was_quote:
                value += char
            was_quote = in_quote and char == '"' and not was_quote
            if char == '"':
                in_quote = not in_quote
                quoted = quoted or not value
        field.append((value, quoted))
        if not comma:
            fields.append(field)
            field = []
    if field:
        fields.append(field)
    return fields


def is_numeric_address(address):
    try:
        socket.getaddrinfo(address, None, flags=socket.AI_NUMERICHOST)
    except (OSError, UnicodeError):
        return False
    return True


def canonical(field, keywords=(), prefixes=()):
    # Quotes change the meaning of a keyword or of a prefix only.
    return tuple((value, quoted and (value in keywords or value.startswith(prefixes))) for value, quoted in field)


def parse_rule(line):
    """Return the Rule of a logical line, or None if the line is not a rule."""
    fields = tokenise(line)
    if not fields or len(fields[0]) != 1 or fields[0][0][0] not in CONTYPES:
        return None
    contype = fields[0][0][0]
    size = 3 if contype == "local" else 4
    if len(fields) <= size:
        return None
    address = ()
    if contype != "local":
        address = canonical(fields[3], keywords=ADDRESS_KEYWORDS)
        host = fields[3][0][0]
        # PostgreSQL reads a netmask column after an IP address without a prefix length.
        if "/" not in host and is_numeric_address(host):
            address += canonical(fields[4])
            size = 5
            if len(fields) <= size:
                return None
    key = (
        contype,
        canonical(fields[1], keywords=DATABASE_KEYWORDS, prefixes=("@",)),
        canonical(fields[2], keywords=("all",), prefixes=("@", "+")),
        address,
    )
    auth = tuple(tuple(value for value, _quoted in field) for field in fields[size : size + 1])
    auth += (tuple(value for field in fields[size + 1 :] for value, _quoted in field),)
    return Rule(key, auth)


def quote_names(name, value):
    """Return the comma-separated list with quotes around the names that need them."""
    if value.count('"') % 2:
        raise ValueError(f"{name} contains a quote without its pair.")
    names = []
    for item in UNQUOTED_COMMA.split(value):
        item = item.strip(BLANKS)
        if not NAME.fullmatch(item):
            if not item or item.startswith('"'):
                raise ValueError(f"{name} contains an empty name or incorrect quotes.")
            if item.startswith(("+", "@", "/")):
                # Quotes around the full name would make the prefix a part of a literal name.
                raise ValueError(f'{name} needs quotes after the +, @, or / prefix, for example +"my group".')
            item = '"' + item.replace('"', '""') + '"'
        names.append(item)
    return ",".join(names)


def check_address(address):
    # PostgreSQL would read a quoted "address netmask" value as a host name.
    if " " in address or "\t" in address:
        raise ValueError("address must not contain a space or a tab.")
    if UNQUOTED_COMMA.search(address):
        raise ValueError("address must contain only one address.")
    host, slash, prefix = address.strip('"').partition("/")
    if not slash:
        if is_numeric_address(host):
            raise ValueError("address must have a prefix length, for example /32 or /128.")
        return
    try:
        bits = ipaddress.ip_address(host).max_prefixlen
    except ValueError:
        bits = -1
    if not re.fullmatch("[0-9]+", prefix) or int(prefix) > bits:
        raise ValueError("address is not a correct CIDR address.")


def build_line(params):
    """Return the line of the rule. Raise ValueError if a value is not correct."""
    for name in ("databases", "users", "address", "method", "options"):
        if any(char in (params[name] or "") for char in "\r\n\0"):
            raise ValueError(f"{name} must not contain a newline or a null character.")

    contype = params["contype"]
    address = params["address"]
    columns = [contype, quote_names("databases", params["databases"]), quote_names("users", params["users"])]
    if contype == "local":
        if address is not None:
            raise ValueError("address is not permitted when contype is local.")
    else:
        if not address:
            raise ValueError(f"address is required when contype is {contype}.")
        check_address(address)
        columns.append(quote_names("address", address))

    method = params["method"]
    if not re.fullmatch(r'[^ \t,#"\\]+', method):
        raise ValueError("method must be one word.")
    columns.append(method)

    options = (params["options"] or "").strip(BLANKS)
    if options.count('"') % 2 or options.endswith("\\"):
        raise ValueError("options must not have a quote without its pair or a backslash at the end.")
    if not re.fullmatch(r'(?:[^"#]|"[^"]*")*', options):
        raise ValueError("options must not contain # outside double quotes.")
    if options:
        columns.append(options)
    return " ".join(columns)


def logical_lines(content):
    """Return (raw, text) pairs, where a backslash at the end of a line joins it to the next line."""
    lines = []
    raw = text = ""
    for physical in re.findall(r"[^\n]*\n|[^\n]+\Z", content):
        raw += physical
        stripped = physical.rstrip("\r\n")
        if stripped.endswith("\\"):
            text += stripped[:-1]
            continue
        lines.append((raw, text + stripped))
        raw = text = ""
    if raw:
        lines.append((raw, text))
    return lines


def add_rule(content, line):
    """Return the content of the file with the rule of the line."""
    rule = parse_rule(line)
    lines = logical_lines(content)
    rules = [parse_rule(text) for _raw, text in lines]
    matches = [i for i, other in enumerate(rules) if other and other.key == rule.key]
    result = [raw for raw, _text in lines]

    if not matches:
        # A catch-all rule would hide a specific rule below it. A new catch-all rule must not hide other rules.
        anchors = [i for i, other in enumerate(rules) if other and other.key[1:3] == CATCH_ALL]
        if anchors and rule.key[1:3] != CATCH_ALL:
            ending = "\r\n" if result[anchors[0]].endswith("\r\n") else "\n"
            result.insert(anchors[0], line + ending)
            return "".join(result)
        if content and not content.endswith("\n"):
            content += "\n"
        # An empty line stops a continuation that would absorb the new rule.
        if content.rstrip("\r\n").endswith("\\"):
            content += "\n"
        return content + line + "\n"

    first = matches[0]
    if rules[first].auth != rule.auth:
        raw = result[first]
        result[first] = line + raw[len(raw.rstrip("\r\n")) :]
    for i in reversed(matches[1:]):
        del result[i]
    return "".join(result)


def write_file(module, path, content):
    fd, temporary = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".pg_hba-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(content)
        # atomic_move copies the owner, the group, and the mode of the current file.
        module.atomic_move(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    module = AnsibleModule(
        argument_spec=dict(
            dest=dict(type="path", required=True),
            contype=dict(type="str", required=True, choices=list(CONTYPES)),
            databases=dict(type="str", default="all"),
            users=dict(type="str", default="all"),
            address=dict(type="str"),
            method=dict(type="str", required=True),
            options=dict(type="str"),
        ),
        supports_check_mode=True,
    )
    dest = module.params["dest"]
    try:
        line = build_line(module.params)
    except ValueError as e:
        module.fail_json(msg=str(e))

    # A rename on a symbolic link would replace the link with a file.
    path = os.path.realpath(dest)
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            before = f.read()
    except OSError as e:
        module.fail_json(msg=f"Cannot read {dest}: {e.strerror}.")

    after = add_rule(before, line)
    changed = after != before
    if changed and not module.check_mode:
        write_file(module, path, after)

    result = dict(changed=changed)
    if module._diff:
        result["diff"] = dict(before=before, after=after, before_header=dest, after_header=dest)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
