"""库存查看、出入库单创建与查询。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from .. import db
from ..auth import require
from ..errors import BusinessError
from ..render import flash, render
from ..services import stock_service

router = APIRouter()


@router.get("/stock")
def stock_list(request: Request, kw: str = "", low: str = "", user=Depends(require())):
    where, args = [], []
    if kw:
        where.append("(p.name LIKE %s OR p.sku LIKE %s)")
        args += [f"%{kw}%", f"%{kw}%"]
    if low == "1":
        where.append("s.qty <= s.safety_stock")

    sql = """
    SELECT p.product_id, p.sku, p.name, p.unit, p.status,
           s.qty, s.safety_stock, s.updated_at,
           CASE WHEN s.qty <= s.safety_stock THEN 1 ELSE 0 END AS is_low
    FROM stock s JOIN product p ON p.product_id = s.product_id
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY is_low DESC, s.qty ASC"
    rows = db.query_all(sql, args)

    summary = db.query_one(
        "SELECT COUNT(*) AS kinds, COALESCE(SUM(qty),0) AS total, "
        "SUM(CASE WHEN qty <= safety_stock THEN 1 ELSE 0 END) AS low_cnt FROM stock"
    )
    return render(request, "stock.html", rows=rows, summary=summary, kw=kw, low=low, active="stock")


@router.get("/stock/new")
def order_form(request: Request, type: str = "in", user=Depends(require("admin", "operator"))):
    if type not in stock_service.TYPE_NAMES:
        type = "in"
    products = db.query_all(
        "SELECT p.product_id, p.sku, p.name, p.price, COALESCE(s.qty,0) AS qty "
        "FROM product p LEFT JOIN stock s ON s.product_id = p.product_id "
        "WHERE p.status = 'on' ORDER BY p.product_id"
    )
    suppliers = db.query_all("SELECT supplier_id, name FROM supplier WHERE status='active' ORDER BY supplier_id")
    return render(request, "order_form.html", products=products, suppliers=suppliers,
                  order_type=type, type_names=stock_service.TYPE_NAMES, active="stock")


@router.post("/stock/new")
def create_order(request: Request, type: str = Form("in"), product_id: int = Form(0),
                 qty: str = Form("0"), supplier_id: str = Form(""), remark: str = Form(""),
                 user=Depends(require("admin", "operator"))):
    back = f"/stock/new?type={type if type in stock_service.TYPE_NAMES else 'in'}"
    try:
        n = int(qty)
    except ValueError:
        flash(request, "error", "数量必须是整数")
        return RedirectResponse(back, status_code=303)

    try:
        order_no = stock_service.create_order(
            order_type=type,
            operator_id=user["user_id"],
            items=[(product_id, n)],
            supplier_id=int(supplier_id) if supplier_id else None,
            remark=remark.strip(),
        )
    except BusinessError as exc:
        flash(request, "error", str(exc))
        return RedirectResponse(back, status_code=303)
    except Exception as exc:  # noqa: BLE001
        flash(request, "error", f"操作失败，已回滚：{exc}")
        return RedirectResponse(back, status_code=303)

    flash(request, "ok", f"{stock_service.TYPE_NAMES[type]}成功，单号 {order_no}")
    return RedirectResponse("/orders", status_code=303)


@router.get("/orders")
def orders(request: Request, type: str = "", user=Depends(require())):
    if user["role"] == "viewer":
        raise HTTPException(status_code=403, detail="查询用户无权查看出入库单据")

    where, args = [], []
    if type in stock_service.TYPE_NAMES:
        where.append("o.type = %s")
        args.append(type)
    sql = """
    SELECT o.order_id, o.order_no, o.type, o.total_qty, o.total_amount, o.remark,
           o.created_at, u.real_name AS operator, s.name AS supplier
    FROM stock_order o
    JOIN users u ON u.user_id = o.operator_id
    LEFT JOIN supplier s ON s.supplier_id = o.supplier_id
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY o.created_at DESC, o.order_id DESC LIMIT 100"
    rows = db.query_all(sql, args)
    return render(request, "orders.html", rows=rows, order_type=type,
                  type_names=stock_service.TYPE_NAMES, active="orders")


@router.get("/orders/{oid}")
def order_detail(request: Request, oid: int, user=Depends(require())):
    if user["role"] == "viewer":
        raise HTTPException(status_code=403, detail="查询用户无权查看出入库单据")
    order = db.query_one(
        "SELECT o.*, u.real_name AS operator, s.name AS supplier "
        "FROM stock_order o JOIN users u ON u.user_id = o.operator_id "
        "LEFT JOIN supplier s ON s.supplier_id = o.supplier_id WHERE o.order_id = %s",
        (oid,),
    )
    if not order:
        return render(request, "error.html", code=404, message="单据不存在", active="orders")
    items = db.query_all(
        "SELECT i.*, p.name, p.sku FROM stock_order_item i "
        "JOIN product p ON p.product_id = i.product_id WHERE i.order_id = %s",
        (oid,),
    )
    return render(request, "order_detail.html", order=order, items=items,
                  type_names=stock_service.TYPE_NAMES, active="orders")
