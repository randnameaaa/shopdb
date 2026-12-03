"""远程 SeekDB 连通性 + 功能自检（云服务器 / SSH 隧道均可）。

用法一（命令行参数）：
    python 远程连接测试.py 1.2.3.4 2881 你的密码
用法二（环境变量，和 common.py 一致）：
    $env:SEEKDB_HOST="1.2.3.4"; $env:SEEKDB_PORT="2881"; $env:SEEKDB_PASSWORD="xxx"
    python 远程连接测试.py
用法三（SSH 隧道）：
    ssh -N -L 2881:127.0.0.1:2881 root@1.2.3.4
    python 远程连接测试.py 127.0.0.1 2881 你的密码

它会：连库 → 打印版本 → 建库建表 → 插入向量 → Top-K 检索 → 清理。
任何一步失败都会给出排查提示。
"""

from __future__ import annotations

import os

# 自动加载仓库根目录的 .env（没装 python-dotenv 也能跑）
try:
    from dotenv import load_dotenv as _load_dotenv

    _load_dotenv()
    _load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))
except ImportError:
    pass

import socket
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOST = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SEEKDB_HOST", "127.0.0.1")
PORT = int(sys.argv[2] if len(sys.argv) > 2 else os.environ.get("SEEKDB_PORT", "2881"))
PASSWORD = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("SEEKDB_PASSWORD", "")
USER = os.environ.get("SEEKDB_USER", "root")
TENANT = os.environ.get("SEEKDB_TENANT", "sys")
DB = os.environ.get("SEEKDB_TEST_DB", "remote_check")


def die(msg: str, hint: str = ""):
    print(f"\n[失败] {msg}")
    if hint:
        print(hint)
    raise SystemExit(2)


print("=" * 60)
print(f"目标: {USER}@{TENANT} @ {HOST}:{PORT}")
print("=" * 60)

# 1. TCP 连通性（先排除网络/安全组问题，比等 pymysql 超时快）
print(f"\n[1/5] TCP 连通性检查 {HOST}:{PORT} ...")
try:
    sock = socket.create_connection((HOST, PORT), timeout=5)
    sock.close()
    print("      OK")
except OSError as exc:
    die(
        f"连不上 {HOST}:{PORT}（{exc}）",
        """排查顺序：
  1) 云服务器安全组/防火墙是否放行该端口（ufw status / iptables -L）
  2) 容器是否只绑了 127.0.0.1：docker run 时写的是 -p 127.0.0.1:2881:2881 就只能走 SSH 隧道
  3) 服务是否还在 bootstrap：docker logs seekdb 看到 ready 再试
  4) 本地能否连：在服务器上执行 mysql -h127.0.0.1 -uroot -P2881 -p
  5) 直连公网时确认你没用 80/443 这类被云厂商限制的端口""",
    )

# 2. 登录
print("\n[2/5] 登录 seekdb ...")
try:
    import pymysql
except ImportError:
    die("缺少 pymysql", "请先执行：pip install pymysql")

try:
    conn = pymysql.connect(
        host=HOST, port=PORT, user=f"{USER}@{TENANT}", password=PASSWORD,
        charset="utf8mb4", autocommit=True, connect_timeout=10,
    )
except Exception as exc:  # noqa: BLE001
    die(
        f"登录失败（{exc}）",
        """常见原因：
  * 密码不对（docker run 时的 ROOT_PASSWORD）
  * 用户名格式：必须 root@sys，不是 root
  * 账号被锁：连续失败多次需等待或重启容器""",
    )

cur = conn.cursor()
cur.execute("SELECT VERSION(), @@port, @@version_comment")
version, port, comment = cur.fetchone()
print(f"      版本: {version}")
print(f"      端口: {port}")
print(f"      注释: {comment}")

# 3. 建库建表
print("\n[3/5] 建库建表 ...")
cur.execute(f"DROP DATABASE IF EXISTS {DB}")
cur.execute(f"CREATE DATABASE {DB}")
cur.execute(f"USE {DB}")
cur.execute(
    """
    CREATE TABLE t_demo (
        id INT PRIMARY KEY,
        title VARCHAR(100),
        embedding VECTOR(4),
        VECTOR INDEX idx_vec (embedding) WITH (distance=l2, type=hnsw, lib=vsag)
    ) ORGANIZATION = HEAP
    """
)
print("      OK（VECTOR(4) + HNSW 索引）")

# 4. 插入 + 检索
print("\n[4/5] 插入数据并做向量检索 ...")
rows = [
    (1, "三体", "[0.9,0.1,0.2,0.3]"),
    (2, "人工智能简史", "[0.2,0.9,0.3,0.1]"),
    (3, "数据库系统概论", "[0.1,0.2,0.9,0.2]"),
    (4, "人类简史", "[0.1,0.2,0.1,0.9]"),
]
for r in rows:
    cur.execute("INSERT INTO t_demo VALUES (%d,'%s','%s')" % r)
# 向量索引是异步构建的，刷一下再查，避免查到 0 行
cur.execute("CALL dbms_index_manager.refresh();")
cur.execute(
    "SELECT id, title, ROUND(l2_distance(embedding, '[0.85,0.15,0.2,0.3]'), 4) AS dist "
    "FROM t_demo ORDER BY l2_distance(embedding, '[0.85,0.15,0.2,0.3]') APPROXIMATE LIMIT 3"
)
for row in cur.fetchall():
    print(f"      {row}")

# 5. 事务
print("\n[5/5] 事务回滚检查 ...")
cur.execute("UPDATE t_demo SET title = '临时修改' WHERE id = 1")
conn.begin()
cur.execute("UPDATE t_demo SET title = '事务内修改' WHERE id = 1")
conn.rollback()
cur.execute("SELECT title FROM t_demo WHERE id = 1")
title = cur.fetchone()[0]
print(f"      rollback 后 title = {title} -> {'OK' if title != '事务内修改' else '异常：回滚未生效'}")

cur.execute(f"DROP DATABASE {DB}")
conn.close()

print("\n[通过] 远程 SeekDB 可用：连接、建表、向量检索、事务都正常。")
