"""商品：列表 / 详情 / 新增 / 编辑 / 上下架。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from .. import db
from ..auth import require
from ..errors import BusinessError
from ..render import flash, render
from ..services.product_vector_service import embed_product_fields
from ..services.search_service import similar_products

router = APIRouter()


def base_sql(user: dict) -> str:
    """商品列表/详情公共查询。viewer 不查询成本字段。"""
    cost_expr = "p.cost" if user.get("role") in ("admin", "operator") else "NULL AS cost"
    return f"""
SELECT p.product_id, p.sku, p.name, p.brand, p.spec, p.unit, p.price,
       {cost_expr}, p.status, p.created_at, c.name AS cat_name, c.cat_id,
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
    if user.get("role") != "admin":
        # 普通查询用户不能看到已下架商品；管理员仍可按状态筛选。
        where.append("p.status = 'on'")
    elif status in ("on", "off"):
        where.append("p.status = %s")
        args.append(status)
    if low == "1":
        where.append("COALESCE(s.qty, 0) <= COALESCE(s.safety_stock, 0)")

    sql = base_sql(user)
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

        category = db.query_one("SELECT name FROM category WHERE cat_id = %s", (cat_id,))
        if not category:
            raise BusinessError("所选分类不存在")

        # 向量生成失败不阻断商品入库：商品先保存，embedding_status=failed，
        # 之后可用 scripts/sync_product_embeddings.py 补同步。
        embedding, emb_status, emb_error = embed_product_fields(
            name=name,
            brand=brand,
            spec=spec,
            category_name=category["name"],
            intro=intro,
            sku=sku,
        )

        with db.tx() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO product
                    (sku, name, cat_id, brand, spec, unit, price, cost, intro,
                     embedding, embedding_status, embedding_error, embedding_updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                """,
                (sku, name, cat_id, brand, spec, unit, p, c, intro,
                 embedding, emb_status, emb_error),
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
    product = db.query_one(base_sql(user) + " WHERE p.product_id = %s", (pid,))
    if not product:
        return render(request, "error.html", code=404, message="商品不存在", active="products")
    if user.get("role") != "admin" and product.get("status") != "on":
        return render(request, "error.html", code=404, message="商品不存在或已下架", active="products")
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
    # 相似商品：用本商品的向量找近邻，向量不可用时静默跳过，不影响详情页。
    similar = similar_products(pid, user=user, limit=4)
    return render(request, "product_detail.html", product=product, suppliers=suppliers,
                  recent=recent, similar=similar, active="products")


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

        existing = db.query_one("SELECT sku FROM product WHERE product_id = %s", (pid,))
        if not existing:
            raise BusinessError("商品不存在")

        category = db.query_one("SELECT name FROM category WHERE cat_id = %s", (cat_id,))
        if not category:
            raise BusinessError("所选分类不存在")

        embedding, emb_status, emb_error = embed_product_fields(
            name=name,
            brand=brand,
            spec=spec,
            category_name=category["name"],
            intro=intro,
            sku=existing["sku"],
        )

        db.execute(
            """
            UPDATE product
            SET name=%s, cat_id=%s, brand=%s, spec=%s, unit=%s,
                price=%s, cost=%s, intro=%s,
                embedding=%s, embedding_status=%s, embedding_error=%s,
                embedding_updated_at=NOW()
            WHERE product_id=%s
            """,
            (name, cat_id, brand, spec, unit, p, c, intro,
             embedding, emb_status, emb_error, pid),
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


@router.post("/products/{pid}/delete")
def delete(request: Request, pid: int, user=Depends(require("admin"))):
    """物理删除仅允许没有出入库明细的商品；有单据时应下架保留审计痕迹。"""
    row = db.query_one("SELECT name FROM product WHERE product_id = %s", (pid,))
    if not row:
        flash(request, "error", "商品不存在")
        return RedirectResponse("/products", status_code=303)

    try:
        used = db.query_one(
            "SELECT COUNT(*) AS c FROM stock_order_item WHERE product_id = %s",
            (pid,),
        )
        if used["c"] > 0:
            raise BusinessError("该商品已有出入库明细，不能物理删除；请改为下架")

        with db.tx() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM product_supplier WHERE product_id = %s", (pid,))
            cur.execute("DELETE FROM stock WHERE product_id = %s", (pid,))
            cur.execute("DELETE FROM product WHERE product_id = %s", (pid,))
    except BusinessError as exc:
        flash(request, "error", str(exc))
        return RedirectResponse(f"/products/{pid}", status_code=303)
    except Exception as exc:  # noqa: BLE001
        flash(request, "error", f"删除失败：{exc}")
        return RedirectResponse(f"/products/{pid}", status_code=303)

    flash(request, "ok", f"已删除商品《{row['name']}》")
    return RedirectResponse("/products", status_code=303)
