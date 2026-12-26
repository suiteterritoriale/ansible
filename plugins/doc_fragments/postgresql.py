# Copyright (c) 2026 Agence nationale de la cohésion des territoires
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations


class ModuleDocFragment:
    DOCUMENTATION = r"""
options:
  login_db:
    description: The database for the connection.
    type: str
    default: postgres
  login_user:
    description: The database user for the connection.
    type: str
    default: postgres
  login_unix_socket:
    description: The directory of the Unix socket of the PostgreSQL server.
    type: str
    default: /var/run/postgresql
  login_port:
    description: The port of the PostgreSQL server.
    type: int
    default: 5432
requirements:
  - The C(psycopg2) Python library on the target host.
notes:
  - The module connects through the Unix socket and sends no password.
    Run the task as an operating system user that C(pg_hba.conf) accepts, for example C(postgres).
"""
