"""自然语言语义搜索页面。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from .. import db
from ..auth import require
from ..render import render
from ..services.search_service import parse_price, search_products

router = APIRouter()

EXAMPLES = (
    "宿舍用的便携小台灯",
    "给笔记本快充的充电器",
    "办公室安静的鼠标",
    "100元以内的学生文具",
)


@router.get("/search")
def search_page(
    request: Request,
    q: str = "",
    cat: str = "",
    price_min: str = "",
    price_max: str = "",
    in_stock: str = "",
    user=Depends(require()),
):
    error = ""
    rows: list[dict] = []
    meta: dict = {}

    try:
        min_price = parse_price(price_min, "最低价格")
        max_price = parse_price(price_max, "最高价格")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise ValueError("最低价格不能高于最高价格")

        rows, meta = search_products(
            q,
            user=user,
            cat=cat,
            price_min=min_price,
            price_max=max_price,
            in_stock=in_stock == "1",
            limit=20,
        )
    except ValueError as exc:
        error = str(exc)
        rows, meta = [], {"mode": "structured", "warning": None, "elapsed_ms": 0, "intent": {}}

    cats = db.query_all("SELECT cat_id, name FROM category ORDER BY sort_no, cat_id")
    return render(
        request,
        "search.html",
        rows=rows,
        cats=cats,
        examples=EXAMPLES,
        q=q,
        cat=cat,
        price_min=price_min,
        price_max=price_max,
        in_stock=in_stock,
        error=error,
        meta=meta,
        active="search",
    )
