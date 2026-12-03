"""实验 0-1：环境自检。

跑通这个脚本，说明 Python、pyseekdb、seekdb 引擎三者已经就位。

    python 00_env_check.py
"""

import platform
import sys

import common


def section(title):
    print(f"\n===== {title} =====")


section("Python")
print("版本:", platform.python_version())
print("实现:", platform.python_implementation())
print("系统:", platform.system(), platform.machine())
print("解释器:", sys.executable)

section("SDK 版本")
import pyseekdb  # noqa: E402

print("pyseekdb:", getattr(pyseekdb, "__version__", "unknown"))
try:
    import pylibseekdb

    print("pylibseekdb:", pylibseekdb.__version__, "（嵌入式引擎随包安装）")
except Exception as exc:  # noqa: BLE001
    print("pylibseekdb: 未安装 ->", exc)
    print("  嵌入式模式不可用，只能连服务器模式（python -m pip install pylibseekdb）")

section("连接 seekdb")
try:
    conn = common.connect("test")
except Exception as exc:  # noqa: BLE001
    print("\n[失败] 两种模式都没连上：", type(exc).__name__, exc)
    print("提示：")
    print("  1) 嵌入式失败多半是 pylibseekdb 没装或数据目录无权限；")
    print("  2) 服务器模式请先执行 start_seekdb_server.ps1 或 docker run -d -p 2881:2881 oceanbase/seekdb")
    raise SystemExit(1)

cur = conn.cursor()
cur.execute("SELECT VERSION(), NOW(), @@port")
version, now, port = cur.fetchone()
print("引擎版本:", version)
print("服务器时间:", now)
print("端口:", port)
print("当前模式:", conn.backend)

section("建库 + 建表 + 插入 + 查询")
cur.execute("CREATE DATABASE IF NOT EXISTS lab0_demo")
cur.execute("USE lab0_demo")
cur.execute("DROP TABLE IF EXISTS hello")
cur.execute(
    "CREATE TABLE hello (id INT PRIMARY KEY, msg VARCHAR(100), embedding VECTOR(3), "
    "VECTOR INDEX idx_hello_vec (embedding) WITH (distance=l2, type=hnsw, lib=vsag))"
)
cur.execute(
    "INSERT INTO hello VALUES (1, '苹果', '[1.2,0.7,1.1]'), (2, '香蕉', '[0.6,1.2,0.8]'), "
    "(3, '橙子', '[1.1,1.1,0.9]'), (4, '胡萝卜', '[5.3,4.8,5.4]'), (5, '菠菜', '[4.9,5.3,4.8]')"
)
conn.commit()
cur.execute("SELECT COUNT(*) FROM hello")
print("hello 表行数:", cur.fetchone()[0])

section("第一次向量检索：找和 [0.9, 1.0, 0.9] 最接近的 3 条（应该是水果）")
cur.execute(
    "SELECT id, msg, l2_distance(embedding, '[0.9, 1.0, 0.9]') AS dist "
    "FROM hello ORDER BY dist APPROXIMATE LIMIT 3"
)
for row in cur.fetchall():
    print("   ", row)

conn.close()
print("\n[通过] 环境自检完成，可以开始实验 0 的正式内容。")
