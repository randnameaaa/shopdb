"""远程 SeekDB 的 SQL 控制台（不用装 MySQL 客户端）。

用法：
    python 远程SQL控制台.py                      # 读环境变量 SEEKDB_HOST/PORT/PASSWORD
    python 远程SQL控制台.py 1.2.3.4 2881 密码
    python 远程SQL控制台.py -e "SELECT VERSION();"        # 执行一条
    python 远程SQL控制台.py -f init.sql                   # 执行 SQL 文件

交互命令：
    \\l            列出数据库
    \\u db         切换数据库
    \\t            列出当前库的表
    \\d table      看表结构
    \\q            退出
    \\h            帮助

SQL 以 ; 结尾执行；多行会自动拼接。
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

import sys
import unicodedata

import pymysql

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def width(text: str) -> int:
    """中文字符占 2 列，算表格宽度用。"""
    total = 0
    for ch in text:
        total += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return total


def pad(text: str, target: int) -> str:
    return text + " " * max(0, target - width(text))


def show_table(columns, rows, max_width: int = 40):
    if not columns:
        return
    cells = [[("NULL" if v is None else str(v)) for v in row] for row in rows]
    cells = [[c if width(c) <= max_width else c[: max_width - 3] + "..." for c in row] for row in cells]
    widths = [width(c) for c in columns]
    for row in cells:
        for i, c in enumerate(row):
            widths[i] = max(widths[i], width(c))

    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    print(line)
    print("| " + " | ".join(pad(str(c), widths[i]) for i, c in enumerate(columns)) + " |")
    print(line)
    for row in cells:
        print("| " + " | ".join(pad(c, widths[i]) for i, c in enumerate(row)) + " |")
    print(line)
    print(f"{len(rows)} 行")


def connect(host, port, password, user="root", tenant="sys", database=None):
    return pymysql.connect(
        host=host, port=port, user=f"{user}@{tenant}", password=password,
        database=database, charset="utf8mb4", autocommit=True, connect_timeout=10,
    )


def split_statements(text: str):
    """按 ; 切分，忽略字符串里的分号（够用版）。"""
    out, buf, quote = [], [], None
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
        elif ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def main() -> int:
    argv = sys.argv[1:]
    one_shot = None
    sql_file = None
    positional = []
    i = 0
    while i < len(argv):
        if argv[i] == "-e":
            one_shot = argv[i + 1]; i += 2
        elif argv[i] == "-f":
            sql_file = argv[i + 1]; i += 2
        else:
            positional.append(argv[i]); i += 1

    host = positional[0] if len(positional) > 0 else os.environ.get("SEEKDB_HOST", "127.0.0.1")
    port = int(positional[1] if len(positional) > 1 else os.environ.get("SEEKDB_PORT", "2881"))
    password = positional[2] if len(positional) > 2 else os.environ.get("SEEKDB_PASSWORD", "")
    database = os.environ.get("SEEKDB_DATABASE") or None

    try:
        conn = connect(host, port, password, database=database)
    except Exception as exc:  # noqa: BLE001
        print(f"[连接失败] {host}:{port} -> {exc}")
        print("检查：密码、安全组、用户是否写成 root@sys")
        return 1

    cur = conn.cursor()
    cur.execute("SELECT VERSION(), DATABASE()")
    ver, db = cur.fetchone()
    print(f"已连接 {host}:{port}  引擎 {ver}  当前库 {db or '(未选择)'}")

    def run(sql: str):
        try:
            cur.execute(sql)
            if cur.description:
                cols = [d[0] for d in cur.description]
                show_table(cols, cur.fetchall())
            else:
                print(f"OK，影响 {cur.rowcount} 行")
        except Exception as exc:  # noqa: BLE001
            print(f"[SQL 错误] {exc}")

    if sql_file:
        with open(sql_file, encoding="utf-8") as f:
            for stmt in split_statements(f.read()):
                print(f"\nSQL> {' '.join(stmt.split())[:100]}")
                run(stmt)
        conn.close()
        return 0

    if one_shot:
        for stmt in split_statements(one_shot):
            print()
            run(stmt)
        conn.close()
        return 0

    print("输入 SQL（; 结尾）或 \\h 看帮助，\\q 退出")
    buffer = []
    while True:
        try:
            prompt = "... " if buffer else "seekdb> "
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            break

        stripped = line.strip()
        if not buffer and stripped.startswith("\\"):
            cmd, _, arg = stripped.partition(" ")
            arg = arg.strip()
            if cmd in ("\\q", "\\quit", "\\exit"):
                break
            elif cmd in ("\\h", "\\?"):
                print(__doc__)
            elif cmd == "\\l":
                cur.execute("SHOW DATABASES")
                show_table(["Database"], cur.fetchall())
            elif cmd == "\\u":
                if not arg:
                    print("用法：\\u 数据库名")
                else:
                    try:
                        cur.execute(f"USE `{arg}`")
                        print(f"已切换到 {arg}")
                    except Exception as exc:  # noqa: BLE001
                        print(f"[错误] {exc}")
            elif cmd == "\\t":
                cur.execute("SHOW TABLES")
                show_table(["Tables"], cur.fetchall())
            elif cmd in ("\\d", "\\desc"):
                if not arg:
                    print("用法：\\d 表名")
                else:
                    try:
                        cur.execute(f"SHOW CREATE TABLE `{arg}`")
                        print(cur.fetchone()[1])
                    except Exception as exc:  # noqa: BLE001
                        print(f"[错误] {exc}")
            else:
                print(f"未知命令 {cmd}，\\h 看帮助")
            continue

        buffer.append(line)
        if ";" in line:
            text = "\n".join(buffer)
            buffer = []
            for stmt in split_statements(text):
                print()
                run(stmt)

    conn.close()
    print("再见")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
