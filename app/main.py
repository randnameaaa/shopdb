"""商品与库存管理系统 · Web 入口。

启动：
    uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import os

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from . import auth, config, db
from .render import flash, render
from .routers import admin, products, search, sql_console, stats, stock

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(title=config.APP_NAME)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY, session_cookie="shopdb_session",
                   max_age=8 * 3600, same_site="lax")
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

app.include_router(products.router)
app.include_router(search.router)
app.include_router(stock.router)
app.include_router(stats.router)
app.include_router(sql_console.router)
app.include_router(admin.router)


@app.exception_handler(HTTPException)
async def http_exc_handler(request: Request, exc: HTTPException):
    if exc.status_code in (301, 302, 303, 307):
        return RedirectResponse(exc.headers.get("Location", "/login"), status_code=303)
    message = exc.detail if isinstance(exc.detail, str) else "请求出错"
    response = render(request, "error.html", code=exc.status_code, message=message, active="")
    response.status_code = exc.status_code
    return response


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/login")
def login_page(request: Request, next: str = "/"):
    if request.session.get("user"):
        return RedirectResponse(next or "/", status_code=303)
    return render(request, "login.html", next=next)


@app.post("/login")
def login(request: Request, username: str = Form(""), password: str = Form(""), next: str = Form("/")):
    user = auth.authenticate(username.strip(), password)
    if not user:
        flash(request, "error", "用户名或密码错误")
        return RedirectResponse(f"/login?next={next}", status_code=303)
    request.session["user"] = user
    flash(request, "ok", f"欢迎回来，{user['real_name']}")
    return RedirectResponse(next or "/", status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/")
def dashboard(request: Request, user=Depends(auth.require())):
    summary = {
        "products": db.query_one("SELECT COUNT(*) AS c FROM product")["c"],
        "on_sale": db.query_one("SELECT COUNT(*) AS c FROM product WHERE status='on'")["c"],
        "stock_qty": db.query_one("SELECT COALESCE(SUM(qty),0) AS c FROM stock")["c"],
        "low_cnt": db.query_one("SELECT COUNT(*) AS c FROM stock WHERE qty <= safety_stock")["c"],
        "orders_7d": db.query_one(
            "SELECT COUNT(*) AS c FROM stock_order WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)"
        )["c"],
    }
    low_rows = db.query_all(
        "SELECT p.name, p.sku, s.qty, s.safety_stock FROM stock s "
        "JOIN product p ON p.product_id = s.product_id "
        "WHERE s.qty <= s.safety_stock ORDER BY s.qty ASC LIMIT 6"
    )
    recent = db.query_all(
        "SELECT o.order_id, o.order_no, o.type, o.total_qty, o.created_at, u.real_name AS operator "
        "FROM stock_order o JOIN users u ON u.user_id = o.operator_id "
        "ORDER BY o.created_at DESC LIMIT 6"
    )
    return render(request, "dashboard.html", summary=summary, low_rows=low_rows,
                  recent=recent, active="dashboard")
