"""阶段一公用连接工具。

SeekDB 有两种使用方式，本文件把两者的差异封装掉：

1. embedded（嵌入式）：pylibseekdb 在本地起一个 seekdb 进程，通过本地
   socket / 命名管道 / 回环 TCP 连接。适合个人电脑，数据就是一个目录。
2. server（服务器模式）：先跑一个 seekdb 服务（本机 exe 或 Docker），
   再用 MySQL 协议连接 127.0.0.1:2881。适合作业演示、多人共用。

选择规则：
  - 设置环境变量 SEEKDB_BACKEND=server  → 强制服务器模式
  - 设置环境变量 SEEKDB_BACKEND=embedded → 强制嵌入式模式
  - 不设置（默认 auto）                 → 先试嵌入式，失败再试服务器模式

服务器模式可用环境变量覆盖：
  SEEKDB_HOST（默认 127.0.0.1） SEEKDB_PORT（默认 2881）
  SEEKDB_USER（默认 root）      SEEKDB_PASSWORD（默认空）
  SEEKDB_TENANT（默认 sys，连接时拼成 root@sys）
"""

from __future__ import annotations

import os
import sys

# Windows 控制台默认 GBK，中文输出需要显式切到 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# 可选：自动加载仓库根目录的 .env（没装 python-dotenv 也能正常运行）
try:
    from dotenv import load_dotenv

    _here = os.path.dirname(os.path.abspath(__file__))
    load_dotenv()  # 当前目录
    load_dotenv(os.path.join(_here, "..", ".env"))  # 仓库根目录
except ImportError:
    pass

EMBED_DIR = os.environ.get("SEEKDB_DIR", os.path.join(os.path.dirname(__file__), "data", "seekdb"))
SERVER = {
    "host": os.environ.get("SEEKDB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("SEEKDB_PORT", "2881")),
    "user": os.environ.get("SEEKDB_USER", "root"),
    "password": os.environ.get("SEEKDB_PASSWORD", ""),
    "tenant": os.environ.get("SEEKDB_TENANT", "sys"),
}


class Conn:
    """把 pylibseekdb 的连接和 pymysql 的连接包成同一套调用。"""

    def __init__(self, raw, backend: str, holder=None):
        self.raw = raw
        self.backend = backend
        self._holder = holder  # 嵌入式模式需要保住 instance 引用

    def cursor(self):
        return self.raw.cursor()

    def begin(self):
        if self.backend == "embedded":
            self.raw.begin()
        else:
            self.raw.begin()

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        try:
            self.raw.close()
        except Exception:
            pass
        if self._holder is not None:
            try:
                self._holder.close()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _try_embedded(database: str):
    import pylibseekdb as seekdb

    os.makedirs(EMBED_DIR, exist_ok=True)
    inst = seekdb.open(db_dir=EMBED_DIR)
    conn = inst.connect(database=database, autocommit=False)
    return Conn(conn, "embedded", holder=inst)


def _try_server(database: str):
    import pymysql

    conn = pymysql.connect(
        host=SERVER["host"],
        port=SERVER["port"],
        user=f"{SERVER['user']}@{SERVER['tenant']}",
        password=SERVER["password"],
        database=database,
        charset="utf8mb4",
        autocommit=False,
    )
    return Conn(conn, "server")


def connect(database: str = "test", backend: str | None = None) -> Conn:
    """连接 seekdb，返回统一封装的连接对象。"""
    backend = (backend or os.environ.get("SEEKDB_BACKEND") or "auto").lower()

    if backend in ("embedded", "auto"):
        try:
            conn = _try_embedded(database)
            print(f"[连接] 嵌入式模式，数据目录：{EMBED_DIR}")
            return conn
        except Exception as exc:  # noqa: BLE001
            if backend == "embedded":
                raise
            print(f"[连接] 嵌入式模式不可用（{type(exc).__name__}: {exc}），改用服务器模式")

    conn = _try_server(database)
    print(f"[连接] 服务器模式 {SERVER['host']}:{SERVER['port']}，数据库 {database}")
    return conn


def rows(cursor, sql: str, title: str | None = None):
    """执行查询并打印结果，返回 list[tuple]。"""
    if title:
        print(f"\n--- {title} ---")
    print(f"SQL> {' '.join(sql.split())}")
    cursor.execute(sql)
    result = cursor.fetchall()
    for row in result:
        print("   ", row)
    print(f"    ({len(result)} 行)")
    return result


def run(cursor, sql: str, title: str | None = None):
    """执行非查询语句。"""
    if title:
        print(f"\n--- {title} ---")
    print(f"SQL> {' '.join(sql.split())}")
    cursor.execute(sql)
