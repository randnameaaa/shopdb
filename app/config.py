"""应用配置：全部来自环境变量 / .env，不硬编码凭据。"""

from __future__ import annotations

import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))
load_dotenv()

DB_HOST = os.environ.get("SEEKDB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("SEEKDB_PORT", "2881"))
DB_USER = os.environ.get("SEEKDB_USER", "root")
DB_TENANT = os.environ.get("SEEKDB_TENANT", "sys")
DB_PASSWORD = os.environ.get("SEEKDB_PASSWORD", "")
DB_NAME = os.environ.get("SEEKDB_DATABASE", "shopdb")

SECRET_KEY = os.environ.get("APP_SECRET_KEY", "dev-only-secret-please-change")

# 语义检索配置。
# EMBEDDING_PROVIDER:
#   openai_compatible - 调用 OpenAI 兼容 /embeddings 接口（DashScope、SiliconFlow 等）
#   sentence_transformers - 本地 Python 模型（需要额外安装 sentence-transformers）
#   local_hash - 无外部依赖的中文二元哈希向量，仅用于离线演示和兜底，不是真实语义模型
EMBEDDING_PROVIDER = os.environ.get("EMBEDDING_PROVIDER", "local_hash").strip().lower()
EMBEDDING_BASE_URL = os.environ.get(
    "EMBEDDING_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
).rstrip("/")
EMBEDDING_API_KEY = os.environ.get("EMBEDDING_API_KEY", "")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-v3")
EMBEDDING_DIM = int(os.environ.get("EMBEDDING_DIM", "1024"))
EMBEDDING_TIMEOUT = int(os.environ.get("EMBEDDING_TIMEOUT", "20"))
# 某些 OpenAI 兼容服务要求显式传 dimensions；不需要时保持 false。
EMBEDDING_SEND_DIMENSIONS = os.environ.get("EMBEDDING_SEND_DIMENSIONS", "false").lower() in (
    "1", "true", "yes", "on"
)

# 语义检索弱相关过滤：
#   语义分 < max(SEARCH_SEM_FLOOR, 最高语义分 - SEARCH_SEM_WINDOW) 且关键词未命中时过滤掉
SEARCH_SEM_FLOOR = float(os.environ.get("SEARCH_SEM_FLOOR", "0.50"))
SEARCH_SEM_WINDOW = float(os.environ.get("SEARCH_SEM_WINDOW", "0.10"))
SEARCH_LEX_FLOOR = float(os.environ.get("SEARCH_LEX_FLOOR", "0.40"))

APP_NAME = "商品与库存管理系统"
