"""商品：列表 / 详情 / 新增 / 编辑 / 上下架。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from .. import db
from ..auth import require
from ..errors import BusinessError
from ..render import flash, render

router = APIRouter()

BASE_SQL = """
SELECT p.product_id, p.sku, p.name, p.brand, p.spec, p.unit, p.price, p.cost,
       p.status, p.created_at, c.name AS cat_name, c.cat_id,
       COALESCE(s.qty, 0) AS qty, COALESCE(s.safety_stock, 0) AS safety_stock
FROM product p
JOIN category c ON c.cat_id = p.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
"""


@router.get("/products")
def list_products(request: Request, kw: str = "", cat: str = "", status: str = "",
                  low: str = "", user=Depends(require())):
    where, args = [], []
    if kw:
        where.append("(p.name LIKE %s OR p.sku LIKE %s OR p.brand LIKE %s)")
        args += [f"%{kw}%"] * 3
    if cat:
        where.append("p.cat_id = %s")
        args.append(cat)
    if status in ("on", "off"):
        where.append("p.status = %s")
        args.append(status)
    if low == "1":
        where.append("COALESCE(s.qty, 0) <= COALESCE(s.safety_stock, 0)")

    sql = BASE_SQL
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY p.product_id LIMIT 200"

    rows = db.query_all(sql, args)
    cats = db.query_all("SELECT cat_id, name FROM category ORDER BY sort_no, cat_id")
    return render(request, "products.html", rows=rows, cats=cats, kw=kw, cat=cat,
                  status=status, low=low, active="products")


@router.get("/products/new")
def new_form(request: Request, user=Depends(require("admin"))):
    cats = db.query_all("SELECT cat_id, name FROM category ORDER BY sort_no, cat_id")
    return render(request, "product_form.html", product=None, cats=cats, active="products")


@router.post("/products/new")
def create(request: Request, sku: str = Form(""), name: str = Form(""), cat_id: int = Form(0),
           brand: str = Form(""), spec: str = Form(""), unit: str = Form("件"),
           price: str = Form("0"), cost: str = Form("0"), intro: str = Form(""),
           user=Depends(require("admin"))):
    try:
        sku = sku.strip()
        name = name.strip()
        if not sku or not name:
            raise BusinessError("SKU 和商品名称不能为空")
        p = float(price)
        c = float(cost)
        if p <= 0:
            raise BusinessError("售价必须大于 0")
        if c < 0:
            raise BusinessError("成本不能为负数")
        if not cat_id:
            raise BusinessError("请选择分类")

        with db.tx() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO product (sku, name, cat_id, brand, spec, unit, price, cost, intro) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (sku, name, cat_id, brand, spec, unit, p, c, intro),
            )
            pid = cur.lastrowid
            cur.execute("INSERT INTO stock (product_id, qty, safety_stock) VALUES (%s, 0, 5)", (pid,))
    except BusinessError as exc:
        flash(request, "error", str(exc))
        return RedirectResponse("/products/new", status_code=303)
    except Exception as exc:  # noqa: BLE001  唯一键冲突等
        msg = "SKU 已存在" if "Duplicate" in str(exc) or "1062" in str(exc) else f"保存失败：{exc}"
        flash(request, "error", msg)
        return RedirectResponse("/products/new", status_code=303)

    flash(request, "ok", f"已新增商品《{name}》")
    return RedirectResponse("/products", status_code=303)


@router.get("/products/{pid}")
def detail(request: Request, pid: int, user=Depends(require())):
    product = db.query_one(BASE_SQL + " WHERE p.product_id = %s", (pid,))
    if not product:
        return render(request, "error.html", code=404, message="商品不存在", active="products")
    suppliers = db.query_all(
        "SELECT s.name, ps.supply_price, ps.min_qty, ps.lead_days "
        "FROM product_supplier ps JOIN supplier s ON s.supplier_id = ps.supplier_id "
        "WHERE ps.product_id = %s ORDER BY ps.supply_price",
        (pid,),
    )
    recent = db.query_all(
        "SELECT o.order_no, o.type, o.created_at, i.qty, i.price "
        "FROM stock_order_item i JOIN stock_order o ON o.order_id = i.order_id "
        "WHERE i.product_id = %s ORDER BY o.created_at DESC LIMIT 10",
        (pid,),
    )
    return render(request, "product_detail.html", product=product, suppliers=suppliers,
                  recent=recent, active="products")


@router.get("/products/{pid}/edit")
def edit_form(request: Request, pid: int, user=Depends(require("admin"))):
    product = db.query_one("SELECT * FROM product WHERE product_id = %s", (pid,))
    cats = db.query_all("SELECT cat_id, name FROM category ORDER BY sort_no, cat_id")
    if not product:
        return render(request, "error.html", code=404, message="商品不存在", active="products")
    return render(request, "product_form.html", product=product, cats=cats, active="products")


@router.post("/products/{pid}/edit")
def update(request: Request, pid: int, name: str = Form(""), cat_id: int = Form(0),
           brand: str = Form(""), spec: str = Form(""), unit: str = Form("件"),
           price: str = Form("0"), cost: str = Form("0"), intro: str = Form(""),
           user=Depends(require("admin"))):
    try:
        name = name.strip()
        if not name:
            raise BusinessError("商品名称不能为空")
        p, c = float(price), float(cost)
        if p <= 0:
            raise BusinessError("售价必须大于 0")
        if c < 0:
            raise BusinessError("成本不能为负数")
        db.execute(
            "UPDATE product SET name=%s, cat_id=%s, brand=%s, spec=%s, unit=%s, "
            "price=%s, cost=%s, intro=%s WHERE product_id=%s",
            (name, cat_id, brand, spec, unit, p, c, intro, pid),
        )
    except BusinessError as exc:
        flash(request, "error", str(exc))
        return RedirectResponse(f"/products/{pid}/edit", status_code=303)
    except Exception as exc:  # noqa: BLE001
        flash(request, "error", f"保存失败：{exc}")
        return RedirectResponse(f"/products/{pid}/edit", status_code=303)

    flash(request, "ok", "已保存")
    return RedirectResponse(f"/products/{pid}", status_code=303)


@router.post("/products/{pid}/toggle")
def toggle(request: Request, pid: int, user=Depends(require("admin"))):
    row = db.query_one("SELECT status, name FROM product WHERE product_id = %s", (pid,))
    if not row:
        flash(request, "error", "商品不存在")
        return RedirectResponse("/products", status_code=303)
    new_status = "off" if row["status"] == "on" else "on"
    db.execute("UPDATE product SET status = %s WHERE product_id = %s", (new_status, pid))
    flash(request, "ok", f"《{row['name']}》已{'下架' if new_status == 'off' else '上架'}")
    return RedirectResponse(f"/products/{pid}", status_code=303)
