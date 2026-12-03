# sql/

存放建库建表与数据脚本，阶段三开始填充。

| 文件 | 内容 | 状态 |
| --- | --- | --- |
| `schema.sql` | 7 张表：category / product / supplier / product_supplier / stock / stock_order / stock_order_item，含主外键、CHECK、UNIQUE(order_no)、组合索引、`VECTOR(1024)` + HNSW | 待写 |
| `seed.sql` | 测试数据：分类、20 条商品、5 家供应商、库存、几张出入库单 | 待写 |
| `queries.sql` | 演示用查询：多表 JOIN、聚合统计、低库存预警、向量检索 | 待写 |

约定：

- 所有脚本必须**可重复执行**（先 `DROP ... IF EXISTS` 或 `CREATE ... IF NOT EXISTS`）。
- 建表语句里显式写字符集 `DEFAULT CHARSET = utf8mb4`。
- 向量维度与 Embedding 模型一致（1024），换模型时同步改 `VECTOR(n)`。
- 导入方式：`python tools/远程SQL控制台.py -f sql/schema.sql`。
