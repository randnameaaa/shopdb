"""商品业务数据与 SeekDB 向量数据的同步。

设计选择：
- 向量列直接放在 product 表，和名称、分类、价格、库存等业务字段在同一个库；
- 检索时用 product_id 回表并 JOIN category/stock，不把向量元数据当成业务表；
- 商品新增/编辑时尽量同步生成向量；Embedding 服务暂时不可用时不阻断商品保存，
  先标记 failed，之后可用 scripts/sync_product_embeddings.py 补同步。
"""

from __future__ import annotations

from .. import db
from .embedding_service import embed_one, vector_to_literal


def product_text(
    name: str = "",
    brand: str = "",
    spec: str = "",
    category_name: str = "",
    intro: str = "",
    sku: str = "",
) -> str:
    """把用于语义检索的文本拼成一段。

    分类名和简介很重要：用户说“宿舍用的便携小台灯”时，名称可能只有“护眼LED台灯”，
    但简介里有“宿舍、便携、USB 供电”等语义线索。
    """
    parts = [
        name,
        category_name,
        brand,
        spec,
        intro,
        sku,
    ]
    return " ".join(str(x or "").strip() for x in parts if str(x or "").strip())


def embed_product_fields(
    name: str,
    brand: str = "",
    spec: str = "",
    category_name: str = "",
    intro: str = "",
    sku: str = "",
) -> tuple[str | None, str, str | None]:
    """返回 (向量字面量, 状态, 错误信息)。

    状态：
    - ready：向量已生成；
    - failed：Embedding 服务失败，业务数据仍可保存，等待补同步。
    """
    text = product_text(name, brand, spec, category_name, intro, sku)
    try:
        return vector_to_literal(embed_one(text)), "ready", None
    except Exception as exc:  # noqa: BLE001  向量失败不能阻断商品主业务
        return None, "failed", str(exc)[:500]


def embed_product_row(row: dict) -> tuple[str | None, str, str | None]:
    return embed_product_fields(
        name=row.get("name", ""),
        brand=row.get("brand", ""),
        spec=row.get("spec", ""),
        category_name=row.get("cat_name", ""),
        intro=row.get("intro", ""),
        sku=row.get("sku", ""),
    )


def sync_product(product_id: int) -> bool:
    """按主键重新生成并更新一个商品的向量。"""
    row = db.query_one(
        """
        SELECT p.*, c.name AS cat_name
        FROM product p
        LEFT JOIN category c ON c.cat_id = p.cat_id
        WHERE p.product_id = %s
        """,
        (product_id,),
    )
    if not row:
        return False

    vector_literal, status, error = embed_product_row(row)
    db.execute(
        """
        UPDATE product
        SET embedding = %s,
            embedding_status = %s,
            embedding_error = %s,
            embedding_updated_at = NOW()
        WHERE product_id = %s
        """,
        (vector_literal, status, error, product_id),
    )
    return True


def sync_all(only_pending: bool = True, limit: int = 200) -> dict:
    """批量补同步。返回成功/失败数量，供脚本和管理员排查。"""
    where = ""
    if only_pending:
        where = "WHERE embedding IS NULL OR embedding_status <> 'ready'"

    rows = db.query_all(
        f"""
        SELECT product_id
        FROM product
        {where}
        ORDER BY product_id
        LIMIT {int(limit)}
        """
    )

    result = {"total": len(rows), "ready": 0, "failed": 0, "errors": []}
    for row in rows:
        pid = row["product_id"]
        try:
            sync_product(pid)
            result["ready"] += 1
        except Exception as exc:  # noqa: BLE001  单条失败不影响其他商品
            result["failed"] += 1
            result["errors"].append(f"product_id={pid}: {exc}")
    return result
