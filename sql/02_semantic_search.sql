-- ============================================================
-- 语义搜索增量迁移（适用于已经导入过旧版 schema.sql 的云数据库）
-- 新库直接执行 schema.sql 即可，不需要执行本文件。
-- 注意：SeekDB 1.4 对 ADD COLUMN IF NOT EXISTS / CREATE INDEX IF NOT EXISTS
-- 的支持可能随版本不同而变化，因此本脚本按“只执行一次”设计。
-- 若重复执行报“列/索引已存在”，说明迁移已经完成，可忽略对应报错。
-- ============================================================

USE shopdb;

ALTER TABLE product
    ADD COLUMN embedding VECTOR(1024) NULL,
    ADD COLUMN embedding_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    ADD COLUMN embedding_error VARCHAR(500) NULL,
    ADD COLUMN embedding_updated_at DATETIME NULL;

-- 若旧库已经有同名向量索引，先删除再创建，避免重复执行时索引名冲突。
DROP INDEX idx_product_embedding ON product;

CREATE VECTOR INDEX idx_product_embedding ON product (embedding)
    WITH (distance=cosine, type=hnsw, lib=vsag);

-- 迁移后所有历史商品都是 pending，执行：
--   python scripts/sync_product_embeddings.py --all
-- 生成向量。
