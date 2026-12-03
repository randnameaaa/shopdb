"""库存与出入库业务：事务边界都在这里。

出库流程（关键事务）：
    BEGIN
      SELECT ... FROM product LEFT JOIN stock ... FOR UPDATE   -- 锁行，防并发超卖
      校验 stock.qty >= 出库数量
      UPDATE stock SET qty = qty - ?
      INSERT stock_order / stock_order_item
    COMMIT   （任一步失败整体回滚）
"""

from __future__ import annotations

import datetime as dt
import random

from ..db import tx
from ..errors import BusinessError

TYPE_NAMES = {"in": "入库", "out": "出库", "return": "退货入库"}
TYPE_PREFIX = {"in": "RK", "out": "CK", "return": "TH"}


def _new_order_no(order_type: str) -> str:
    stamp = dt.datetime.now().strftime("%Y%m%d%H%M%S")
    return f"{TYPE_PREFIX.get(order_type, 'OD')}{stamp}{random.randint(1000, 9999)}"


def create_order(order_type: str, operator_id: int, items, supplier_id=None, remark: str = "") -> str:
    """items: [(product_id, qty), ...]，返回单号。"""
    if order_type not in TYPE_NAMES:
        raise BusinessError("单据类型不合法")
    if not items:
        raise BusinessError("至少选择一种商品")

    merged: dict[int, int] = {}
    for pid, qty in items:
        merged[int(pid)] = merged.get(int(pid), 0) + int(qty)

    for qty in merged.values():
        if qty <= 0:
            raise BusinessError("数量必须大于 0")

    order_no = _new_order_no(order_type)
    lines: list[tuple[int, int, float]] = []
    total_qty = 0
    total_amount = 0.0

    with tx() as conn:
        with conn.cursor() as cur:
            for pid, qty in merged.items():
                cur.execute(
                    "SELECT p.name, p.price, p.cost, s.qty AS stock_qty "
                    "FROM product p LEFT JOIN stock s ON s.product_id = p.product_id "
                    "WHERE p.product_id = %s FOR UPDATE",
                    (pid,),
                )
                row = cur.fetchone()
                if not row:
                    raise BusinessError(f"商品不存在（id={pid}）")

                if order_type == "out":
                    if row["stock_qty"] is None:
                        raise BusinessError(f"《{row['name']}》没有库存记录")
                    if row["stock_qty"] < qty:
                        raise BusinessError(
                            f"《{row['name']}》库存不足：现有 {row['stock_qty']}，需要 {qty}"
                        )
                    cur.execute(
                        "UPDATE stock SET qty = qty - %s, updated_at = NOW() WHERE product_id = %s",
                        (qty, pid),
                    )
                    unit_price = float(row["price"])
                else:
                    cur.execute(
                        "UPDATE stock SET qty = qty + %s, updated_at = NOW() WHERE product_id = %s",
                        (qty, pid),
                    )
                    if cur.rowcount == 0:
                        cur.execute(
                            "INSERT INTO stock (product_id, qty, safety_stock) VALUES (%s, %s, 5)",
                            (pid, qty),
                        )
                    unit_price = float(row["cost"])

                lines.append((pid, qty, unit_price))
                total_qty += qty
                total_amount += unit_price * qty

            cur.execute(
                "INSERT INTO stock_order (order_no, type, supplier_id, operator_id, "
                "total_qty, total_amount, remark) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (order_no, order_type, supplier_id, operator_id, total_qty, round(total_amount, 2), remark),
            )
            order_id = cur.lastrowid

            for pid, qty, unit_price in lines:
                cur.execute(
                    "INSERT INTO stock_order_item (order_id, product_id, qty, price) "
                    "VALUES (%s, %s, %s, %s)",
                    (order_id, pid, qty, round(unit_price, 2)),
                )

    return order_no
