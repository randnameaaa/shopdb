"""实验 0-3：向量类型、向量索引与相似度检索（业务化版）。

和 00 的玩具表不同，这里的向量挂在真正的业务表上：检索结果直接带出
类别、库存、价格等结构化字段，后面做综合应用时就是这个套路。

    python 02_vector_search.py
"""

import common

DB = "lab2_libvec"

# 真实项目里这些向量由 Embedding 模型算出来（如 bge-m3、text-embedding-v3）。
# 为了让实验 0 不依赖模型下载，这里手写 4 维"主题向量"：
#   第 1 维≈科幻/宇宙，第 2 维≈人工智能，第 3 维≈数据库/工程，第 4 维≈历史人文
BOOKS = [
    # (id, 书名, 类别, 作者, 价格, 可借, 简介, 向量)
    (1, "三体", "科幻", "刘慈欣", 45.0, 3, "地球文明与三体文明的星际博弈，黑暗森林法则。", [0.92, 0.10, 0.05, 0.20]),
    (2, "银河帝国：基地", "科幻", "阿西莫夫", 39.8, 0, "心理史学预测银河帝国衰亡，基地计划拯救文明。", [0.88, 0.12, 0.08, 0.30]),
    (3, "人工智能简史", "科技", "尼克", 68.0, 4, "AI 发展史、深度学习浪潮与未来社会影响。", [0.15, 0.90, 0.10, 0.25]),
    (4, "机器学习", "科技", "周志华", 88.0, 2, "监督学习、神经网络与模型评估的系统教材。", [0.10, 0.86, 0.20, 0.10]),
    (5, "数据库系统概论", "教材", "王珊", 52.0, 6, "关系模型、SQL、事务与查询优化的经典教材。", [0.05, 0.15, 0.92, 0.12]),
    (6, "人类简史", "历史", "尤瓦尔·赫拉利", 68.0, 5, "从认知革命到科学革命的人类发展脉络。", [0.10, 0.20, 0.10, 0.90]),
]

QUERY_TEXT = "推荐有关人工智能与未来社会的科幻小说"
QUERY_VEC = [0.55, 0.55, 0.05, 0.25]  # 混合了"科幻 + AI"的查询向量
QUERY_STR = ",".join(str(x) for x in QUERY_VEC)

conn = common.connect("test")
cur = conn.cursor()

print("\n===== 1. 建带向量列的业务表 =====")
cur.execute(f"DROP DATABASE IF EXISTS {DB}")
cur.execute(f"CREATE DATABASE {DB}")
cur.execute(f"USE {DB}")
cur.execute(
    """
    CREATE TABLE book (
        book_id    INT PRIMARY KEY,
        title      VARCHAR(100) NOT NULL,
        category   VARCHAR(30)  NOT NULL,
        author     VARCHAR(50),
        price      DECIMAL(8,2),
        available  INT NOT NULL DEFAULT 0,
        intro      VARCHAR(500),
        embedding  VECTOR(4),
        VECTOR INDEX idx_book_vec (embedding) WITH (distance=l2, type=hnsw, lib=vsag)
    ) ORGANIZATION = HEAP
    """
)
print("VECTOR(4) 列 + HNSW 向量索引已创建")

print("\n===== 2. 插入图书和向量 =====")
for bid, title, cat, author, price, avail, intro, vec in BOOKS:
    cur.execute(
        "INSERT INTO book VALUES (%d,'%s','%s','%s',%.2f,%d,'%s','[%s]')"
        % (bid, title, cat, author, price, avail, intro, ",".join(str(x) for x in vec))
    )
conn.commit()
# 关键：向量索引默认异步构建，刚插入的行可能还没进 HNSW 索引，
# 紧接着做 APPROXIMATE 检索会查出 0 行。这句把索引刷到最新。
cur.execute("CALL dbms_index_manager.refresh();")
print("已刷新向量索引：CALL dbms_index_manager.refresh();")
common.rows(cur, "SELECT book_id, title, category, available FROM book ORDER BY book_id", "入库结果")

print("\n===== 3. 向量检索：Top-3 相似图书 =====")
print(f'查询意图：“{QUERY_TEXT}”  →  查询向量 {QUERY_VEC}')
common.rows(
    cur,
    """
    SELECT book_id, title, category, available,
           ROUND(l2_distance(embedding, '[%s]'), 4) AS l2_dist
    FROM book
    ORDER BY l2_distance(embedding, '[%s]') APPROXIMATE
    LIMIT 3
    """
    % (QUERY_STR, QUERY_STR),
    "按 L2 距离排序（APPROXIMATE 走 HNSW 索引）",
)

print("\n===== 4. 向量检索 + 结构化过滤：只要还有库存的 =====")
common.rows(
    cur,
    """
    SELECT book_id, title, category, available,
           ROUND(l2_distance(embedding, '[%s]'), 4) AS l2_dist
    FROM book
    WHERE available > 0 AND category IN ('科幻','科技')
    ORDER BY l2_distance(embedding, '[%s]') APPROXIMATE
    LIMIT 3
    """
    % (QUERY_STR, QUERY_STR),
    "先按业务条件过滤，再按向量相似度排序",
)

print("\n===== 5. 换一种距离：余弦相似度 =====")
common.rows(
    cur,
    """
    SELECT book_id, title,
           ROUND(cosine_distance(embedding, '[%s]'), 4) AS cos_dist
    FROM book
    ORDER BY cosine_distance(embedding, '[%s]') APPROXIMATE
    LIMIT 3
    """
    % (QUERY_STR, QUERY_STR),
    "cosine_distance 越小越相似",
)

print("\n===== 6. 业务数据变了，检索数据也要跟着变 =====")
print("--- 场景 A：下架（删除）《银河帝国：基地》，检索结果里不应再出现 ---")
common.run(cur, "DELETE FROM book WHERE book_id = 2")
conn.commit()
titles = [r[1] for r in common.rows(
    cur,
    "SELECT book_id, title FROM book ORDER BY l2_distance(embedding, '[%s]') APPROXIMATE LIMIT 3"
    % QUERY_STR,
    "删除后的 Top-3",
)]
print("检查:", "通过（已下架的书不再出现）" if "银河帝国：基地" not in titles else "失败！")

print("\n--- 场景 B：修改库存为 0，语义检索仍在，但可用性字段同步更新 ---")
common.run(cur, "UPDATE book SET available = 0 WHERE book_id = 1")
conn.commit()
common.rows(
    cur,
    "SELECT book_id, title, available FROM book ORDER BY l2_distance(embedding, '[%s]') APPROXIMATE LIMIT 2"
    % QUERY_STR,
    "三体仍然语义最相关，但 available=0 表示不可借",
)

print("\n===== 7. 看看向量索引的执行计划 =====")
common.rows(
    cur,
    "EXPLAIN SELECT book_id FROM book ORDER BY l2_distance(embedding, '[0.55,0.55,0.05,0.25]') APPROXIMATE LIMIT 3",
    "应出现 VECTOR INDEX SCAN / HNSW 相关算子",
)

conn.close()
print("\n[完成] 向量检索部分结束。")
