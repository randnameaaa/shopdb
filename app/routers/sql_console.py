"""管理员 SQL 控制台（仅 admin）。

用途：验收时在浏览器里直接跑 SQL（条件查询 / 多表关联 / 聚合统计 / 事务演示），
不用切到终端。连接与 Web 业务共用同一个 SeekDB。

安全约束：
- 路由级 Depends(require("admin"))，operator / viewer 一律 403；
- 单次最多执行 20000 字符、每条结果最多显示 200 行；
- 禁止 DROP DATABASE / DROP SCHEMA / TRUNCATE / SHUTDOWN。
"""

from __future__ import annotations

import re
import time

import pymysql
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from .. import config
from ..auth import require
from ..render import flash, render

router = APIRouter()

MAX_ROWS = 200
MAX_SQL_LEN = 20000
BLOCKED_RE = re.compile(
    r"^\s*(DROP\s+(DATABASE|SCHEMA)|TRUNCATE\s+TABLE|TRUNCATE\b|SHUTDOWN\b)", re.IGNORECASE
)


def split_statements(text: str) -> list[str]:
    """按分号切分，忽略字符串/反引号里的分号。"""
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


def _connect() -> pymysql.Connection:
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=f"{config.DB_USER}@{config.DB_TENANT}",
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        autocommit=True,
        connect_timeout=10,
        read_timeout=120,
        write_timeout=120,
    )


def run_batch(sql_text: str) -> list[dict]:
    """逐条执行，返回每条的结果；某条失败不影响后面的语句（便于演示 BEGIN/ROLLBACK）。"""
    statements = split_statements(sql_text)
    results: list[dict] = []
    if not statements:
        return results

    conn = _connect()
    try:
        cur = conn.cursor()
        for stmt in statements:
            started = time.perf_counter()
            item: dict = {"statement": stmt}
            if BLOCKED_RE.match(stmt):
                item["type"] = "error"
                item["error"] = "该语句被控制台禁止（DROP DATABASE / TRUNCATE / SHUTDOWN）"
                results.append(item)
                continue
            try:
                cur.execute(stmt)
                item["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
                if cur.description:
                    cols = [d[0] for d in cur.description]
                    rows = cur.fetchmany(MAX_ROWS + 1)
                    item["truncated"] = len(rows) > MAX_ROWS
                    rows = rows[:MAX_ROWS]
                    item["type"] = "rows"
                    item["columns"] = cols
                    item["rows"] = rows
                    item["count"] = len(rows)
                else:
                    item["type"] = "ok"
                    item["affected"] = cur.rowcount
            except Exception as exc:  # noqa: BLE001
                item["type"] = "error"
                item["error"] = str(exc)[:500]
                item["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
            results.append(item)
    finally:
        conn.close()
    return results


@router.get("/admin/sql")
def sql_page(request: Request, user=Depends(require("admin"))):
    return render(request, "sql_console.html", sql="", results=None, active="sql")


@router.post("/admin/sql")
def sql_run(request: Request, sql: str = Form(""), user=Depends(require("admin"))):
    sql = (sql or "").strip()
    if not sql:
        flash(request, "error", "请输入 SQL")
        return RedirectResponse("/admin/sql", status_code=303)
    if len(sql) > MAX_SQL_LEN:
        flash(request, "error", f"SQL 过长（上限 {MAX_SQL_LEN} 字符）")
        return RedirectResponse("/admin/sql", status_code=303)
    try:
        results = run_batch(sql)
    except Exception as exc:  # noqa: BLE001
        flash(request, "error", f"无法连接数据库：{exc}")
        return RedirectResponse("/admin/sql", status_code=303)
    return render(request, "sql_console.html", sql=sql, results=results, active="sql")
