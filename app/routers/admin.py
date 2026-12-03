"""供应商与用户（只读）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from .. import db
from ..auth import require
from ..errors import BusinessError
from ..render import flash, render

router = APIRouter()


@router.get("/suppliers")
def suppliers(request: Request, user=Depends(require())):
    rows = db.query_all(
        "SELECT s.*, COUNT(ps.product_id) AS product_cnt "
        "FROM supplier s LEFT JOIN product_supplier ps ON ps.supplier_id = s.supplier_id "
        "GROUP BY s.supplier_id ORDER BY s.supplier_id"
    )
    return render(request, "suppliers.html", rows=rows, active="suppliers")


@router.post("/suppliers/new")
def add_supplier(request: Request, name: str = Form(""), contact: str = Form(""),
                 phone: str = Form(""), address: str = Form(""),
                 user=Depends(require("admin"))):
    try:
        name = name.strip()
        if not name:
            raise BusinessError("供应商名称不能为空")
        db.execute(
            "INSERT INTO supplier (name, contact, phone, address) VALUES (%s, %s, %s, %s)",
            (name, contact, phone, address),
        )
        flash(request, "ok", f"已新增供应商 {name}")
    except BusinessError as exc:
        flash(request, "error", str(exc))
    except Exception as exc:  # noqa: BLE001
        flash(request, "error", "名称已存在" if "1062" in str(exc) or "Duplicate" in str(exc) else str(exc))
    return RedirectResponse("/suppliers", status_code=303)


@router.post("/suppliers/{sid}/toggle")
def toggle_supplier(request: Request, sid: int, user=Depends(require("admin"))):
    row = db.query_one("SELECT status FROM supplier WHERE supplier_id = %s", (sid,))
    if row:
        db.execute(
            "UPDATE supplier SET status = %s WHERE supplier_id = %s",
            ("inactive" if row["status"] == "active" else "active", sid),
        )
        flash(request, "ok", "状态已更新")
    return RedirectResponse("/suppliers", status_code=303)


@router.get("/users")
def users(request: Request, user=Depends(require("admin"))):
    rows = db.query_all("SELECT user_id, username, real_name, role, status, created_at FROM users ORDER BY user_id")
    return render(request, "users.html", rows=rows, active="users")
