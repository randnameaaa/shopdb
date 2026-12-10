"""把商品表中的文本同步成 SeekDB 向量。

用法：
    # 只同步 pending/failed 的商品（默认）
    python scripts/sync_product_embeddings.py

    # 强制重新生成全部商品向量（换 Embedding 模型或维度后使用）
    python scripts/sync_product_embeddings.py --all

    # 只同步一个商品
    python scripts/sync_product_embeddings.py --product-id 1

说明：
- 向量直接写回 product.embedding，不使用 Collection metadata 代替业务表；
- 在线模型需要在 .env 配置 EMBEDDING_PROVIDER / EMBEDDING_API_KEY / EMBEDDING_MODEL；
- 未配置时使用 local_hash 离线词项向量，可跑通流程，但不是真实语义模型。
"""

from __future__ import annotations

import argparse
import os
import sys

# 允许从 scripts/ 目录直接运行：把仓库根目录加入 sys.path。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import db  # noqa: E402
from app.services import product_vector_service  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="同步商品语义向量")
    parser.add_argument("--all", action="store_true", help="强制重新生成全部商品向量")
    parser.add_argument("--product-id", type=int, help="只同步指定商品 ID")
    parser.add_argument("--limit", type=int, default=500, help="单次最多处理多少条")
    args = parser.parse_args()

    if args.product_id:
        ok = product_vector_service.sync_product(args.product_id)
        print(f"product_id={args.product_id}: {'已更新' if ok else '商品不存在'}")
        return 0 if ok else 1

    result = product_vector_service.sync_all(
        only_pending=not args.all,
        limit=args.limit,
    )

    # HNSW 索引可能异步构建；批量更新后主动刷新，避免紧接着 APPROXIMATE 查询漏数据。
    try:
        with db.conn() as conn, conn.cursor() as cur:
            cur.execute("CALL dbms_index_manager.refresh()")
        print("已刷新向量索引：CALL dbms_index_manager.refresh()")
    except Exception as exc:  # noqa: BLE001
        print(f"[提示] 向量索引刷新失败，不影响向量写入：{exc}")

    print(
        f"同步完成：共 {result['total']} 条，"
        f"成功 {result['ready']} 条，失败 {result['failed']} 条"
    )
    for err in result["errors"][:20]:
        print("  [失败]", err)
    return 0 if result["failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
