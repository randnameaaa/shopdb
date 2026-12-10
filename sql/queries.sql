-- ============================================================
-- 关键业务查询示例
-- 说明：
-- 1. 普通查询可直接在远程 SQL 控制台执行；
-- 2. 向量查询中的 '[...]' 必须替换成 Embedding 服务生成的 1024 维向量；
-- 3. 应用代码中的参数化版本见 app/services/search_service.py。
-- ============================================================

USE shopdb;

-- 1. 商品列表：分类、库存、售价、成本（viewer 不应查询 cost）
SELECT p.product_id, p.sku, p.name, c.name AS cat_name,
       p.price, s.qty, s.safety_stock, p.status
FROM product p
JOIN category c ON c.cat_id = p.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
WHERE p.status = 'on'
ORDER BY p.product_id
LIMIT 20;

-- 2. 多表 JOIN：商品 + 分类 + 库存 + 供应商
SELECT p.name, c.name AS category, s.qty, s.safety_stock,
       sup.name AS supplier, ps.supply_price, ps.lead_days
FROM product p
JOIN category c ON c.cat_id = p.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
LEFT JOIN product_supplier ps ON ps.product_id = p.product_id
LEFT JOIN supplier sup ON sup.supplier_id = ps.supplier_id
ORDER BY p.product_id, ps.supply_price;

-- 3. 聚合统计：各分类库存数量、库存金额和低库存数量
SELECT c.name AS category,
       COUNT(p.product_id) AS product_kinds,
       COALESCE(SUM(s.qty), 0) AS total_qty,
       ROUND(SUM(s.qty * p.cost), 2) AS stock_cost_amount,
       SUM(CASE WHEN s.qty <= s.safety_stock THEN 1 ELSE 0 END) AS low_stock_kinds
FROM category c
LEFT JOIN product p ON p.cat_id = c.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
GROUP BY c.cat_id, c.name
ORDER BY total_qty DESC;

-- 4. 出入库流水统计：近 7 天按单据类型汇总
SELECT o.type,
       COUNT(*) AS order_count,
       SUM(o.total_qty) AS total_qty,
       ROUND(SUM(o.total_amount), 2) AS total_amount
FROM stock_order o
WHERE o.created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
GROUP BY o.type;

-- 5. 语义检索：向量 Top-K + 结构化过滤 + 回表关联
-- 把下面的查询向量替换为“适合宿舍使用的便携小台灯”的 Embedding。
SELECT p.product_id, p.name, c.name AS cat_name, p.price,
       s.qty, p.status,
       ROUND(cosine_distance(p.embedding, '[0.00000000]'), 6) AS cosine_distance
FROM product p
JOIN category c ON c.cat_id = p.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
WHERE p.status = 'on'
  AND p.embedding IS NOT NULL
  AND p.price BETWEEN 0 AND 200
  AND COALESCE(s.qty, 0) > 0
ORDER BY cosine_distance(p.embedding, '[0.00000000]') APPROXIMATE
LIMIT 10;

-- 6. 查看向量同步状态
SELECT embedding_status, COUNT(*) AS cnt
FROM product
GROUP BY embedding_status;
