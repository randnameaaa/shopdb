# 商品与库存管理系统 · SeekDB

> 数据库系统课程「数智系统综合应用实验」
> 题目四 · 方向 B：商品与库存管理 + 自然语言语义搜索
> 小组成员：×××、×××

面向小型商店 / 仓库的进销存系统：商品、供应商、库存与出入库走标准 SQL 与事务，
后续在商品数据上增加向量列，实现"用大白话说需求就能找到货"。

---

## 一、现在能做什么

### 已实现（Web 应用，可在浏览器操作）

| 模块 | 能力 | 谁能用 |
| --- | --- | --- |
| 登录 | 账号密码登录、会话、退出；密码 PBKDF2 加盐存储 | 全部 |
| 概览 | 商品数 / 在售数 / 库存总量 / 低库存数 / 近 7 天单据；库存预警与最近单据 | 全部 |
| 商品 | 列表（关键词、分类、状态、只看低库存筛选）、详情、新增、编辑、上下架、无单据删除 | 管理员可写，其余只读 |
| 智能找货 | 自然语言语义检索、分类/价格/库存过滤、关键词混合召回、相似度说明 | 全部；viewer 不返回成本 |
| 库存 | 库存列表（按低库存排序）、总量统计 | 全部 |
| 出入库 | 入库 / 出库表单，**扣减库存 + 写单据在同一事务**，库存不足整体回滚 | 管理员、仓库操作员 |
| 单据 | 单据列表、明细查看 | 管理员、仓库操作员 |
| 供应商 | 列表、新增、启用/停用、供货商品数 | 管理员可写 |
| 统计 | 分类库存、供应商供货、低库存预警、近 7 天出入库 | 全部 |
| 用户 | 用户与角色列表 | 仅管理员 |
| SQL 控制台 | 浏览器里直接执行 SQL（条件/多表/聚合/事务演示），单次最多 200 行、禁止 DROP DATABASE / TRUNCATE | 仅管理员 |

### 演示账号

| 用户名 | 密码 | 角色 | 能看到 |
| --- | --- | --- | --- |
| `admin` | `admin123` | 管理员 | 全部功能 |
| `wh01` | `wh123456` | 仓库操作员 | 出入库、库存、单据；不能改商品和价格、看不到用户 |
| `viewer` | `guest123` | 查询用户 | 只看商品与库存统计，**看不到成本、看不到单据** |

### 权限是在服务端拦的

- 页面入口：路由依赖 `require("admin")` 等，未登录 303 跳登录，越权返回 **403**；
- 数据入口：viewer 查询商品时 SQL 不返回成本字段，单据接口直接 403；
- 前端只是"少显示按钮"，不是权限本身。

### 还没做

- 商品图片上传、盘点、退货单
- 测试用例与实验报告

---

## 二、技术栈

| 层 | 选型 |
| --- | --- |
| 数据库 | SeekDB 1.4（Docker 部署在 Ubuntu 云服务器，MySQL 协议 2881），商品表含 `VECTOR(1024)` 与 HNSW 索引 |
| 访问 | Python 3.12 + `pymysql`（原生 SQL + 事务，不藏 SQL） |
| 向量模型 | 可选 OpenAI 兼容 Embedding 接口、本地 sentence-transformers；无密钥时使用离线中文哈希向量兜底 |
| 后端 | FastAPI + Starlette Session（cookie 会话） |
| 前端 | Jinja2 模板 + 手写 CSS（无 CDN 依赖，离线可用） |
| 部署 | systemd 服务 + uvicorn，端口 8000 |

---

## 三、目录结构

```text
shopdb/
├── app/                        ← Web 应用
│   ├── main.py                 ← 入口、登录、概览、异常处理
│   ├── config.py / db.py       ← 配置与连接、事务上下文
│   ├── auth.py                 ← 密码哈希、角色依赖
│   ├── render.py               ← 模板与 flash
│   ├── errors.py               ← BusinessError
│   ├── routers/                ← products / search / stock / stats / admin
│   ├── services/
│   │   ├── stock_service.py          ← 出入库事务（核心）
│   │   ├── embedding_service.py       ← Embedding 接口/本地模型/离线兜底
│   │   ├── product_vector_service.py ← 商品向量生成与补同步
│   │   └── search_service.py         ← 向量 Top-K、关键词混合排序、权限裁剪
│   ├── templates/              ← 13 个 Jinja2 页面（含智能找货）
│   └── static/style.css
├── sql/
│   ├── schema.sql              ← 8 张表：用户/分类/供应商/商品/供货/库存/单据/明细，商品含向量列
│   ├── 02_semantic_search.sql  ← 已部署旧库的向量字段增量迁移
│   └── seed.sql                ← 3 个账号、5 类、5 供应商、20 商品、6 张单据
├── scripts/
│   ├── sync_product_embeddings.py ← 全量/增量同步商品向量
│   └── 00~03 阶段一验证脚本
├── tools/                      ← SQL 控制台、连通性自检
├── deploy/                     ← Docker/本地启动 + Web 部署脚本
├── docs/                       ← 阶段一说明、云部署说明、Git 速查
└── ppt/                        ← 中期检查
```

---

## 四、本地运行

```bash
git clone <仓库地址>
cd shopdb
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt -r requirements-web.txt

cp .env.example .env             # 填数据库地址和密码
python tools/远程SQL控制台.py -f sql/schema.sql   # 新库：建库建表（含向量列）
python tools/远程SQL控制台.py -f sql/seed.sql     # 导入测试数据
# 已有旧库时，先执行增量迁移，再同步向量：
# python tools/远程SQL控制台.py -f sql/02_semantic_search.sql
python scripts/sync_product_embeddings.py --all

uvicorn app.main:app --reload --port 8000
```

打开 http://127.0.0.1:8000 ，用上表账号登录。

---

## 五、部署到云服务器

```bash
# 本地执行（需要 paramiko）
pip install paramiko
DEPLOY_HOST=1.2.3.4 DEPLOY_USER=ubuntu DEPLOY_PASSWORD=*** DB_PASSWORD=*** \
  python deploy/deploy_web.py
```

脚本会：打包上传 → 建 venv → 装依赖 → 写 `.env`（600）→ 注册 `shopdb` systemd 服务 → 健康检查。

首次部署语义搜索时，还需要在服务器执行一次向量字段迁移和历史数据同步：

```bash
cd /opt/shopdb
./venv/bin/python tools/远程SQL控制台.py -f sql/02_semantic_search.sql
./venv/bin/python scripts/sync_product_embeddings.py --all
sudo systemctl restart shopdb
```

**需要在云安全组放行 TCP 8000**（以及数据库的 2881，如果从本机直连）。

常用运维：

```bash
sudo systemctl status shopdb
sudo journalctl -u shopdb -n 50      # 或 tail -f /var/log/shopdb.log
sudo systemctl restart shopdb
```

---

## 六、环境变量

| 变量 | 说明 | 默认 |
| --- | --- | --- |
| `SEEKDB_HOST` / `SEEKDB_PORT` | 数据库地址端口 | `127.0.0.1` / `2881` |
| `SEEKDB_USER` / `SEEKDB_TENANT` | 用户名与租户（拼成 `root@sys`） | `root` / `sys` |
| `SEEKDB_PASSWORD` | 数据库密码 | 空 |
| `SEEKDB_DATABASE` | 业务库名 | `shopdb` |
| `APP_SECRET_KEY` | 会话签名密钥，生产必须改 | dev 值 |
| `EMBEDDING_PROVIDER` | `local_hash` / `openai_compatible` / `sentence_transformers` | `local_hash` |
| `EMBEDDING_BASE_URL` | OpenAI 兼容 Embedding 服务地址 | 阿里云百炼兼容地址 |
| `EMBEDDING_API_KEY` | Embedding 接口密钥；`local_hash` 不需要 | 空 |
| `EMBEDDING_MODEL` | 模型名，如 `text-embedding-v3`、`BAAI/bge-m3` | `text-embedding-v3` |
| `EMBEDDING_DIM` | 向量维度，必须与 `VECTOR(n)` 一致 | `1024` |

`.env` 已被 `.gitignore` 忽略，不会进仓库。

---

## 七、关键设计：出库为什么不会超卖

```text
BEGIN
  SELECT ... FROM product p LEFT JOIN stock s ... WHERE p.product_id = ? FOR UPDATE
  -- 行锁住这条库存，别的事务只能等
  校验 s.qty >= 出库数量，不够就抛错 → 整个事务回滚
  UPDATE stock SET qty = qty - ?
  INSERT stock_order / stock_order_item
COMMIT
```

再加数据库层 `CHECK (qty >= 0)` 双保险；单号 `UNIQUE(order_no)` 防重复提交。

---

## 八、语义搜索怎么工作

```text
用户输入“适合宿舍的便携小台灯”
        ↓
查询理解：去口语填充词，识别“100元以内”“要现货”等条件
        ↓
Embedding 服务把查询转成 1024 维向量
        ↓
第一段：只在 product 表上走 HNSW 向量索引 Top-K（不被 JOIN 干扰执行计划）
        ↓
第一段：同时用中文单字+二元组召回精确名称、SKU、简介
        ↓
第二段：按 product_id 回表 JOIN category/stock，取当前价格、库存、分类
        ↓
打分 0.65×语义 + 0.35×关键词，命中词高亮，viewer 不返回 cost
```

商品新增、编辑时会在保存主业务数据的同时生成向量；若 Embedding 服务暂时失败，
商品仍可保存，`embedding_status=failed`，之后执行：

```bash
python scripts/sync_product_embeddings.py --all
```

即可补同步。换 Embedding 模型或维度时，需要同步修改 `EMBEDDING_DIM` 和
`sql/schema.sql` / `sql/02_semantic_search.sql` 中的 `VECTOR(1024)`，然后全量重建向量。

> `local_hash` 是无外部依赖的中文词项哈希向量，只用于跑通链路和离线演示；
> 验收时建议配置真实中文 Embedding，报告中也应说明它与真实语义模型的区别。

页面样张：`docs/智能找货-静态预览.html`（双击即可看排版，不用起服务）。

---

## 九、验收材料

| 文件 | 内容 |
| --- | --- |
| [`docs/验收/验收流程.md`](docs/验收/验收流程.md) | 12 分钟现场验收脚本，对应任务书 7 条重点 |
| [`docs/验收/验收SQL.sql`](docs/验收/验收SQL.sql) | 现场要跑的 SQL：条件/多表/聚合/向量/事务/约束 |
| [`docs/验收/ER图.png`](docs/验收/ER图.png) | ER 图（8 张表、主外键、向量列） |
| [`docs/验收/测试用例.md`](docs/验收/测试用例.md) | 38 条测试用例及结果 |
| [`docs/验收/核心代码导览.md`](docs/验收/核心代码导览.md) | 核心代码路径、行号与功能，5 分钟走查顺序 |

快速体验：`http://120.53.12.233:8000`

| 账号 | 密码 | 角色 |
| --- | --- | --- |
| admin | admin123 | 管理员 |
| wh01 | wh123456 | 仓库操作员 |
| viewer | guest123 | 查询用户 |

## 十、进度

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| 阶段一 | 实验 0：环境、SQL、向量检索 | ✅ 完成 |
| 阶段二 | 实验 3：中文语义查询 | ✅ 已接入商品语义检索 |
| 阶段三 | 业务系统（库表 / 后端 / 前端 / 权限 / 异常） | ✅ 基础版完成 |
| 阶段三 | 智能检索（语义找货 + 混合检索） | ✅ 已完成首版，待真实模型联调与验收 |
| 收尾 | 测试用例、实验报告、录屏 | ⬜ 未开始 |

---

## 十一、协作约定

1. **分支**：`main` 保持可运行；每人开 `feature/xxx`，提 PR，另一人 review 后合并。
2. **提交信息**：`feat: 商品列表接口`、`fix: 出库库存校验`、`docs: 补部署说明`。
3. **不要提交**：`.venv/`、`data/`、`.env`、任何含密码的文件。
4. **改表结构**：改 `sql/schema.sql` 后，PR 里写清楚，另一人重新导库验证。
5. **改依赖**：`requirements.txt`（脚本）与 `requirements-web.txt`（Web）分开，改完群里说一声。

---

## 十二、安全提醒

- 仓库不存放凭据，数据库地址与密码只在本机 `.env`。
- 公网 2881 / 8000 端口，安全组来源尽量限制为自己的 IP。
- 演示账号密码是明文写在 `seed.sql` 里的，仅用于课程演示，**不要用于真实业务**。
