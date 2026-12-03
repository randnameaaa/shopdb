# 商品与库存管理系统 · SeekDB

> 数据库系统课程「数智系统综合应用实验」
> 题目四 · 方向 B：商品与库存管理 + 自然语言语义搜索
> 小组成员：×××、×××

面向小型商店 / 仓库的进销存系统：商品、供应商、库存与出入库走标准 SQL 与事务；
在商品数据上增加向量列，实现"用大白话说需求就能找到货"，检索结果直接带出价格与库存。

---

## 一、能做什么

### 业务功能

| 模块 | 能力 |
| --- | --- |
| 商品与分类 | 商品档案（名称、卖点、规格、图片）、多级分类、价格与上下架状态、按名称/类别/价格区间查询 |
| 供应商与供货 | 供应商档案、供货关系（供货价、起订量、周期）、同一商品多家供货比价 |
| 库存与出入库 | 采购入库、销售出库、退货；每次变动写流水；库存不足与重复单号拦截 |
| 统计与预警 | 库存汇总、出入库汇总、低库存提醒、按类别/供应商统计 |
| 权限 | 管理员 / 仓库操作员 / 查询用户，三种角色可执行的操作与可读数据不同 |

### 智能功能

- 输入自然语言（如"适合宿舍使用的便携小台灯"）→ 向量检索 Top-K
- 检索前先按业务条件过滤（在售、有货、价格区间、分类）
- 结果回表，带出价格、库存、供应商
- 下架 / 删除即不可见；Embedding 服务不可用时降级为全文检索

> 详细设计见 [`docs/`](docs) 与中期 PPT（[`ppt/`](ppt)）。

---

## 二、技术栈

| 层 | 选型 |
| --- | --- |
| 数据库 | SeekDB 1.4（单机服务器模式，Docker 部署在 Ubuntu 云服务器） |
| 数据库访问 | Python + `pymysql`（SQL 与事务）、`pyseekdb`（向量 / Collection） |
| 后端 | FastAPI（阶段三开始实现） |
| 前端 | Jinja2 模板 + Bootstrap（阶段三开始实现） |
| Embedding | text-embedding-v3 / bge-m3（1024 维），失败降级全文检索 |

---

## 三、目录结构

```text
shopdb/
├── README.md                  ← 你在这里
├── requirements.txt
├── .env.example               ← 环境变量模板，复制成 .env 后填自己的
├── .gitignore
├── app/                       ← 业务系统（阶段三）：FastAPI + 页面
├── sql/                       ← 建表、种子数据、常用查询
├── scripts/                   ← 阶段一：SeekDB 基础验证脚本
│   ├── common.py              ← 连接封装（嵌入式 / 服务器模式自动切换）
│   ├── 00_env_check.py        ← 环境自检
│   ├── 01_sql_basics.py       ← 建表 / 增删改查 / JOIN / 聚合 / 事务
│   ├── 02_vector_search.py    ← 向量列 / HNSW / Top-K / 过滤
│   └── 03_collection_api.py   ← pyseekdb Collection API
├── tools/                     ← 运维小工具
│   ├── 远程SQL控制台.py        ← 不装 MySQL 客户端也能查库
│   └── 远程连接测试.py         ← 5 步连通性自检
├── deploy/                    ← SeekDB 部署脚本
│   ├── deploy_seekdb_docker.sh
│   ├── start_seekdb_server.ps1
│   └── 启动seekdb服务器.bat
├── docs/                      ← 文档
│   ├── 阶段一-SeekDB入门.md
│   └── 云服务器部署.md
└── ppt/                       ← 中期检查材料
    └── 中期检查.pptx
```

---

## 四、快速开始

```bash
git clone <你的仓库地址>
cd shopdb

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

配置连接信息（**不要提交 `.env`**）：

```bash
cp .env.example .env
# 编辑 .env，填服务器 IP、端口、密码
```

自检：

```bash
python scripts/00_env_check.py
```

看到 `[通过] 环境自检完成` 就说明连上了。之后可以逐个跑 `scripts/` 下的脚本。

查库：

```bash
python tools/远程SQL控制台.py
```

---

## 五、环境变量

| 变量 | 说明 | 默认 |
| --- | --- | --- |
| `SEEKDB_BACKEND` | `embedded` / `server` / 留空自动 | 自动 |
| `SEEKDB_HOST` | 服务器地址 | `127.0.0.1` |
| `SEEKDB_PORT` | 端口 | `2881` |
| `SEEKDB_USER` | 用户名（不带 @租户） | `root` |
| `SEEKDB_TENANT` | 租户 | `sys` |
| `SEEKDB_PASSWORD` | 密码 | 空 |
| `SEEKDB_DIR` | 嵌入式数据目录 | `scripts/data/seekdb` |

> 代码里统一从环境变量读，不硬编码任何密码。`scripts/common.py` 会自动加载仓库根目录的 `.env`。

---

## 六、进度

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| 阶段一 | 实验 0：环境、SQL、向量检索 | ✅ 完成 |
| 阶段二 | 实验 3：中文语义查询 | ⏳ 进行中 |
| 阶段三 | 业务系统：库表 → 后端 → 前端 → 联调 | ⬜ 未开始 |
| 收尾 | 测试用例、实验报告、录屏 | ⬜ 未开始 |

---

## 七、协作约定

1. **分支**：`main` 保持可运行；每人开 `feature/xxx`（如 `feature/product-api`），完成后提 PR，另一人 review 再合并。
2. **提交信息**：`feat: 商品列表接口`、`fix: 出库库存校验`、`docs: 补部署说明`。
3. **不要提交**：`.venv/`、`data/`、`.env`、任何含密码的文件（`.gitignore` 已覆盖）。
4. **建表 SQL 变更**：改 `sql/schema.sql` 后，同步在 PR 描述里写清楚，另一人重新导库验证。
5. **依赖变更**：改了 `requirements.txt` 要在群里说一声。

---

## 八、安全提醒

- 仓库里**不存放任何凭据**。数据库地址、账号、密码只放在本机 `.env`。
- 如果之前把密码写在聊天记录、文档或截图里，建议在服务器上改一次密码：
  ```bash
  sudo docker exec -it seekdb mysql -h127.0.0.1 -uroot -P2881 -p'旧密码' \
    -e "ALTER USER 'root'@'%' IDENTIFIED BY '新密码';"
  ```
- 公网暴露的 2881 端口，安全组来源尽量限制为自己的 IP。
