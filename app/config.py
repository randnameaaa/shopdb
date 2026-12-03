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

APP_NAME = "商品与库存管理系统"
