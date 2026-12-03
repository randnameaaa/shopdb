"""数据库连接与事务工具。

约定：
- 所有写操作都在 `tx()` 里完成，异常自动回滚；
- 查询用 `conn()`，只读，不用管提交。
"""

from __future__ import annotations

from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from . import config


def connect() -> pymysql.Connection:
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=f"{config.DB_USER}@{config.DB_TENANT}",
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=10,
    )


@contextmanager
def conn():
    c = connect()
    try:
        yield c
    finally:
        c.close()


@contextmanager
def tx():
    c = connect()
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def query_all(sql: str, args=None):
    with conn() as c, c.cursor() as cur:
        cur.execute(sql, args or ())
        return cur.fetchall()


def query_one(sql: str, args=None):
    with conn() as c, c.cursor() as cur:
        cur.execute(sql, args or ())
        return cur.fetchone()


def execute(sql: str, args=None) -> int:
    with tx() as c, c.cursor() as cur:
        cur.execute(sql, args or ())
        return cur.rowcount
