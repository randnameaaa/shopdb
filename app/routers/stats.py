"""统计与预警。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from .. import db
from ..auth import require
from ..render import render

router = APIRouter()


@router.get("/stats")
def stats(request: Request, user=Depends(require())):
    by_cat = db.query_all(
        """
        SELECT c.name AS cat_name, COUNT(p.product_id) AS kinds,
               COALESCE(SUM(s.qty), 0) AS qty,
               ROUND(AVG(p.price), 2) AS avg_price
        FROM category c
        LEFT JOIN product p ON p.cat_id = c.cat_id AND p.status = 'on'
        LEFT JOIN stock s ON s.product_id = p.product_id
        GROUP BY c.cat_id, c.name
        HAVING COUNT(p.product_id) > 0
        ORDER BY qty DESC
        """
    )
    low_stock = db.query_all(
        """
        SELECT p.name, p.sku, s.qty, s.safety_stock
        FROM stock s JOIN product p ON p.product_id = s.product_id
        WHERE s.qty <= s.safety_stock
        ORDER BY (s.qty - s.safety_stock), s.qty
        """
    )
    by_supplier = db.query_all(
        """
        SELECT s.name, COUNT(ps.product_id) AS kinds, ROUND(AVG(ps.supply_price), 2) AS avg_price
        FROM supplier s LEFT JOIN product_supplier ps ON ps.supplier_id = s.supplier_id
        GROUP BY s.supplier_id, s.name ORDER BY kinds DESC
        """
    )
    recent = db.query_all(
        """
        SELECT type, COUNT(*) AS cnt, COALESCE(SUM(total_qty), 0) AS qty
        FROM stock_order
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        GROUP BY type
        """
    )
    return render(request, "stats.html", by_cat=by_cat, low_stock=low_stock,
                  by_supplier=by_supplier, recent=recent, active="stats")
