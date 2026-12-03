"""实验 0-4：pyseekdb 的 Collection API（集合式写法）。

Collection = 一张带向量列 + 全文索引的表 + 一套增删改查封装。
适合快速搭 RAG / 语义检索；关系型业务仍然用 SQL 操作（见 01、02）。

注意：Collection 的 metadata 只是 JSON 字段，不能替代关系表设计——
综合应用里业务表用 SQL 建，向量检索结果再按主键回表关联。

    python 03_collection_api.py
"""

from __future__ import annotations

import os

import pyseekdb
from pyseekdb import EmbeddingFunction

import common

COLLECTION = "book_semantic"
DB = "lab3_collection"


class TopicEmbeddingFunction(EmbeddingFunction):
    """4 维"主题向量"，替代真实 Embedding 模型，保证实验 0 离线可跑。

    维度含义：1≈科幻/宇宙  2≈人工智能  3≈数据库/工程  4≈历史人文
    真实项目请换成 Qwen / bge-m3 / text-embedding-v3 等模型（见 README）。
    """

    KEYWORDS = {
        (0.92, 0.10, 0.05, 0.20): ("三体", "星际", "宇宙", "黑暗森林"),
        (0.88, 0.12, 0.08, 0.30): ("银河", "帝国", "基地", "心理史学"),
        (0.15, 0.90, 0.10, 0.25): ("人工智能", "AI", "未来社会", "大模型"),
        (0.10, 0.86, 0.20, 0.10): ("机器学习", "神经网络", "算法"),
        (0.05, 0.15, 0.92, 0.12): ("数据库", "SQL", "事务", "索引"),
        (0.10, 0.20, 0.10, 0.90): ("人类", "历史", "文明", "革命"),
    }

    def __init__(self):
        self._dim = 4

    @property
    def dimension(self) -> int:
        return self._dim

    def __call__(self, input):
        vectors = []
        for text in input:
            best, score = [0.1, 0.1, 0.1, 0.1], 0
            for vec, words in self.KEYWORDS.items():
                hit = sum(1 for w in words if w in text)
                if hit > score:
                    best, score = list(vec), hit
            vectors.append(best)
        return vectors

    def get_config(self):
        return {"name": "topic-4d", "dimension": self._dim}

    @staticmethod
    def build_from_config(config):
        return TopicEmbeddingFunction()


def make_client(database: str):
    """按环境变量选择嵌入式 / 服务器模式。"""
    backend = (os.environ.get("SEEKDB_BACKEND") or "auto").lower()
    if backend in ("embedded", "auto"):
        try:
            path = common.EMBED_DIR
            os.makedirs(path, exist_ok=True)
            return pyseekdb.Client(path=path, database=database), "embedded"
        except Exception as exc:  # noqa: BLE001
            if backend == "embedded":
                raise
            print(f"[客户端] 嵌入式不可用（{exc}），改用服务器模式")
    return (
        pyseekdb.Client(
            host=common.SERVER["host"],
            port=common.SERVER["port"],
            user=common.SERVER["user"],
            password=common.SERVER["password"],
            tenant=common.SERVER["tenant"],
            database=database,
        ),
        "server",
    )


print("\n===== 1. 准备数据库和客户端 =====")
conn = common.connect("test")
cur = conn.cursor()
cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB}")
conn.commit()
conn.close()

client, backend = make_client(DB)
print("连接模式:", backend, " 数据库:", DB)
if client.has_collection(COLLECTION):
    client.delete_collection(COLLECTION)
collection = client.create_collection(COLLECTION, embedding_function=TopicEmbeddingFunction())
print("已创建 collection:", COLLECTION)

print("\n===== 2. 写入文档（只给文本，向量由 EmbeddingFunction 自动生成）=====")
docs = [
    ("1", "三体：地球文明与三体文明的星际博弈，黑暗森林法则。", {"category": "科幻", "price": 45.0, "available": 3}),
    ("2", "银河帝国：基地，心理史学预测银河帝国衰亡。", {"category": "科幻", "price": 39.8, "available": 0}),
    ("3", "人工智能简史：AI 发展史与未来社会影响。", {"category": "科技", "price": 68.0, "available": 4}),
    ("4", "机器学习：神经网络与模型评估。", {"category": "科技", "price": 88.0, "available": 2}),
    ("5", "数据库系统概论：关系模型、SQL 与事务。", {"category": "教材", "price": 52.0, "available": 6}),
    ("6", "人类简史：从认知革命到科学革命。", {"category": "历史", "price": 68.0, "available": 5}),
]
collection.add(
    ids=[d[0] for d in docs],
    documents=[d[1] for d in docs],
    metadatas=[d[2] for d in docs],
)
collection.refresh_index()  # 同 SQL 的 CALL dbms_index_manager.refresh()
print(f"已写入 {len(docs)} 条文档，并刷新索引")

print("\n===== 3. 语义检索：query_texts 直接传自然语言 =====")
result = collection.query(query_texts=["想找一本讲人工智能和未来社会的书"], n_results=3)
for i, doc_id in enumerate(result["ids"][0]):
    meta = result["metadatas"][0][i]
    print(f"  {doc_id}  {result['documents'][0][i][:30]}...  类别={meta['category']} 可借={meta['available']} 距离={result['distances'][0][i]:.4f}")

print("\n===== 4. 带业务过滤的检索：科幻题材，但只要还能借的 =====")
print("--- 先不加过滤 ---")
for i, doc_id in enumerate(collection.query(query_texts=["星际帝国题材的科幻小说"], n_results=3)["ids"][0]):
    meta = collection.get(ids=[doc_id])["metadatas"][0]
    print(f"  {doc_id}  类别={meta['category']} 可借={meta['available']}")
print("--- 加上 available > 0 ---")
result = collection.query(
    query_texts=["星际帝国题材的科幻小说"],
    n_results=3,
    where={"available": {"$gt": 0}},
)
for i, doc_id in enumerate(result["ids"][0]):
    meta = result["metadatas"][0][i]
    print(f"  {doc_id}  {result['documents'][0][i][:30]}...  类别={meta['category']} 可借={meta['available']}")

print("\n===== 5. 按 id 取回、更新、删除 =====")
one = collection.get(ids=["3"])
print("get(ids=['3']) ->", one["documents"][0][:30])
collection.update(ids=["3"], metadatas=[{"category": "科技", "price": 68.0, "available": 1}])
print("update 后可借数量 ->", collection.get(ids=["3"])["metadatas"][0]["available"])
collection.delete(ids=["2"])
print("delete 后剩余条数 ->", len(collection.get(ids=[d[0] for d in docs])["ids"]))

print("\n===== 6. 证明 Collection 就是库里的真实表（业务表用 SQL 关联它）=====")
conn = common.connect(DB)
cur = conn.cursor()
cur.execute("SHOW TABLES")
print("库中的表:", [r[0] for r in cur.fetchall()])
cur.execute(f"SELECT COUNT(*) FROM sdk_collections WHERE collection_name = '{COLLECTION}'")
print("sdk_collections 中登记数:", cur.fetchone()[0])
conn.close()

print("\n[完成] Collection API 部分结束。")
print("提示：真实语义检索需要把 TopicEmbeddingFunction 换成 embedding 模型，")
print("     见 README“接一个真正的中文 Embedding 模型”一节。")
