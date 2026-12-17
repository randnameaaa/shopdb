-- ============================================================
-- 现场验收 SQL 演示脚本
-- 用法：python tools/远程SQL控制台.py -f docs/验收/验收SQL.sql
--       或在服务器上：sudo docker exec -i seekdb mysql -h127.0.0.1 -uroot -P2881 -p'密码' < 本文件
-- ============================================================

USE shopdb;

-- ---------- 1. 普通 SQL：条件查询 ----------
SELECT product_id, sku, name, price, status
FROM product
WHERE status = 'on' AND price BETWEEN 40 AND 100
ORDER BY price;

-- ---------- 2. 多表关联：商品 + 分类 + 库存 + 供应商 ----------
SELECT p.product_id, p.name, c.name AS category,
       COALESCE(s.qty, 0) AS stock,
       COUNT(ps.supplier_id) AS supplier_cnt,
       MIN(ps.supply_price) AS best_supply_price
FROM product p
JOIN category c ON c.cat_id = p.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
LEFT JOIN product_supplier ps ON ps.product_id = p.product_id
WHERE p.product_id IN (1, 2, 7, 12)
GROUP BY p.product_id, p.name, c.name, s.qty;

-- ---------- 3. 聚合统计：各分类商品数 / 库存 / 均价 ----------
SELECT c.name AS category,
       COUNT(p.product_id) AS kinds,
       COALESCE(SUM(s.qty), 0) AS total_stock,
       ROUND(AVG(p.price), 2) AS avg_price
FROM category c
LEFT JOIN product p ON p.cat_id = c.cat_id
LEFT JOIN stock s ON s.product_id = p.product_id
GROUP BY c.cat_id, c.name
HAVING COUNT(p.product_id) > 0
ORDER BY total_stock DESC;

-- ---------- 4. 低库存预警 ----------
SELECT p.name, s.qty, s.safety_stock, (s.safety_stock - s.qty) AS shortage
FROM stock s JOIN product p ON p.product_id = s.product_id
WHERE s.qty <= s.safety_stock
ORDER BY shortage DESC;

-- ---------- 5. 出入库汇总 ----------
SELECT type, COUNT(*) AS orders, SUM(total_qty) AS qty, SUM(total_amount) AS amount
FROM stock_order GROUP BY type;

-- ---------- 6. 向量检索：用商品 1 的向量找相近商品 ----------
SELECT p.product_id, p.name,
       ROUND(cosine_distance(p.embedding,
             (SELECT embedding FROM product WHERE product_id = 1)), 4) AS dist
FROM product p
WHERE p.product_id <> 1
ORDER BY dist
LIMIT 5;

-- ---------- 7. 索引 ----------
SHOW INDEX FROM product;

-- ---------- 8. 事务与约束（现场演示） ----------
-- 8.1 回滚：库存 120 -> 110 -> 回滚后仍 120
SELECT qty AS before_tx FROM stock WHERE product_id = 1;
BEGIN;
UPDATE stock SET qty = qty - 10 WHERE product_id = 1;
SELECT qty AS inside_tx FROM stock WHERE product_id = 1;
ROLLBACK;
SELECT qty AS after_rollback FROM stock WHERE product_id = 1;

-- 8.2 CHECK 约束：预期报错 check constraint violated，库存保持 120
UPDATE stock SET qty = -1 WHERE product_id = 1;
SELECT qty AS after_bad_update FROM stock WHERE product_id = 1;
