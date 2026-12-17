"""Connection and native MySQL CLI wrappers. Secrets are never printed."""

import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pymysql


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    user: str
    password: str
    client: str
    dump: str

    @classmethod
    def from_env(cls):
        return cls(
            os.getenv("MYSQL_HOST", "127.0.0.1"),
            int(os.getenv("MYSQL_PORT", "3306")),
            os.getenv("MYSQL_USER", "root"),
            os.getenv("MYSQL_PASSWORD", ""),
            os.getenv("MYSQL_CLIENT", "mysql"),
            os.getenv("MYSQLDUMP", "mysqldump"),
        )


def identifier(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", value):
        raise ValueError("Invalid SQL identifier")
    return "`" + value + "`"


def connection(config, database=None, **overrides):
    options = dict(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        database=database,
        autocommit=True,
        charset="utf8mb4",
        connect_timeout=5,
        read_timeout=30,
        write_timeout=30,
    )
    options.update(overrides)
    return pymysql.connect(**options)


def query(conn, statement, params=None):
    with conn.cursor() as cursor:
        cursor.execute(statement, params)
        return cursor.fetchall()


def scalar(conn, statement, params=None):
    return query(conn, statement, params)[0][0]


def execute(conn, statement, params=None):
    with conn.cursor() as cursor:
        cursor.execute(statement, params)


def place_order(conn, customer, sku, quantity, key):
    with conn.cursor() as cursor:
        cursor.execute(
            "CALL sp_place_order(%s,%s,%s,%s,@partsops_order_id)", (customer, sku, quantity, key)
        )
        while cursor.nextset():
            pass
        cursor.execute("SELECT @partsops_order_id")
        return cursor.fetchone()[0]


def _cnf_value(value):
    value = str(value)
    if any(c in value for c in "\n\r\x00"):
        raise ValueError("Invalid connection option")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


@contextmanager
def client_options(config):
    # MySQL option file is private, ephemeral and not archived.
    with tempfile.TemporaryDirectory(prefix="partsops-cli-") as temp:
        path = Path(temp, "client.cnf")
        with path.open("x", encoding="utf-8") as f:
            os.chmod(path, 0o600)
            f.write("[client]\n")
            for key, val in [
                ("host", config.host),
                ("port", config.port),
                ("user", config.user),
                ("password", config.password),
                ("protocol", "TCP"),
                ("default-character-set", "utf8mb4"),
            ]:
                f.write(f"{key}={_cnf_value(val)}\n")
        yield f"--defaults-extra-file={path}"


def apply_sql(config, database, path):
    identifier(database)
    with client_options(config) as opt, Path(path).open("rb") as source:
        subprocess.run(
            [config.client, opt, "--database", database],
            stdin=source,
            check=True,
            timeout=90,
            capture_output=True,
        )


def dump_schema(config, database, path):
    identifier(database)
    with client_options(config) as opt, Path(path).open("wb") as output:
        subprocess.run(
            [
                config.dump,
                opt,
                "--single-transaction",
                "--routines",
                "--triggers",
                "--no-tablespaces",
                "--set-gtid-purged=OFF",
                "--column-statistics=0",
                database,
            ],
            stdout=output,
            stderr=subprocess.PIPE,
            check=True,
            timeout=90,
        )
