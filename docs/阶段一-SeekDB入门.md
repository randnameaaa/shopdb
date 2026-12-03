# 阶段一：SeekDB 是什么 + 实验 0 怎么跑（Windows 版）

> 适用：数据库系统课程「数智系统综合应用实验」阶段一（实验 0：环境配置与向量入门）。
> 本目录里的 4 个脚本都已在本机跑通，输出见文末。

---

## 一、SeekDB 是什么

**一句话**：SeekDB 是 OceanBase 开源的一款 **AI 原生（AI-native）数据库**——把关系表、向量、全文、JSON、GIS 放进同一个引擎，用标准 SQL 就能做向量检索和混合检索。

它的血统和定位：

| 维度 | 说明 |
| --- | --- |
| 出身 | OceanBase 团队，2025 年开源（[github.com/oceanbase/seekdb](https://github.com/oceanbase/seekdb)），内核是 OceanBase 4.x 的 SQL 引擎 |
| 协议 | **MySQL 兼容**，所以 `pymysql`、Navicat、DBeaver、`mysql` 客户端都能直接连 |
| 特点 | 单机轻量（1 核 2G 能跑）、支持事务/ACID、支持 `VECTOR(dim)` 类型 + HNSW 向量索引 + 全文索引 + 一条 SQL 里混合检索 |
| 形态 | ① 嵌入式（`pip install` 后进程内起一个本地引擎）② 单机服务器（一个可执行文件 / 一个 Docker 容器）③ OceanBase 分布式集群 |
| 和你以前用的库的区别 | MySQL 只能存结构化数据；Milvus/Chroma 只能存向量、没有事务和 JOIN。SeekDB 想让你**用一张表同时存业务字段和向量**，不用在"业务库"和"向量库"之间同步数据 |

对你这个实验最关键的一点：**综合应用要求"关系表 + SQL + 事务"，而实验 0~3 教程用的是 `pyseekdb` 的 Collection API。SeekDB 同时支持两种写法**：

```text
SQL 写法（业务主体）                      Collection API（智能检索部分）
CREATE TABLE book(... embedding VECTOR(4))  collection.add(ids, documents, metadatas)
SELECT ... ORDER BY l2_distance(...)        collection.query(query_texts, where=...)
```

- 业务表：用 SQL 建，主键/外键/约束/事务/多表 JOIN 一个不少；
- 智能检索：可以用 SQL 的向量函数，也可以用 Collection API；
- 两者在**同一个数据库**里，Collection 本质就是一张 `c$v2$xxx` 表（`03_collection_api.py` 第 6 节会现场 `SHOW TABLES` 给你看），所以"检索结果回表关联业务字段"天然可行。

> ⚠️ 但 **Collection 的 metadata 不能替代关系模式**。任务书明确说了：不能拿 metadata 字段当全部表设计。metadata 只放检索用的少量冗余字段，真正的类别、库存、权限仍要建表。

---

## 二、Windows 上能不能用？（我替你先踩了坑）

结论：**能，但有个坑**。

`pyseekdb` 的包元数据里，嵌入式依赖 `pylibseekdb` 的条件是：

```text
pylibseekdb; sys_platform == "linux" or (sys_platform == "darwin" and platform_machine == "arm64")
```

也就是说 **Windows 上 `pip install pyseekdb` 不会自动装 `pylibseekdb`**，于是默认的嵌入式模式会报：

```text
RuntimeError: Embedded mode requires pylibseekdb. Supply host and port to connect to a remote server.
```

而 `pylibseekdb` 官方**是有 Windows x64 轮子的**（cp311 / cp312 都有，约 43 MB，自带 `seekdb.exe` 和引擎 DLL）。所以解决办法很简单：

```powershell
pip install pyseekdb pylibseekdb    # 手动把 Windows 轮子装上
```

装完之后嵌入式模式的调用方式和 Linux 完全一样。另外两条保底路线：

- **服务器模式**：直接跑包里的 `seekdb.exe`（或 Docker 镜像 `oceanbase/seekdb`），用 MySQL 协议连 `127.0.0.1:2881`；
- 本目录的脚本 **两种模式都支持**，用环境变量 `SEEKDB_BACKEND=embedded|server` 切换。

> 说明：我这边的执行环境有命名管道限制，嵌入式 `seekdb_open()` 会超时（引擎其实起来了，只是客户端连不上管道），所以下面的截图/输出是**服务器模式**跑的。你在自己的 PowerShell / PyCharm 里跑不受这个限制，嵌入式一般直接可用；万一也起不来，就用服务器模式，功能完全一样。

---

## 三、环境准备（10 分钟）

### 1. Python

需要 **3.11 或 3.12**（`pylibseekdb` 目前只发这两个版本的 Windows 轮子；3.13/3.14 在 Windows 上装不了，别用）。

```powershell
python --version          # 3.11.x 或 3.12.x
```

本机已确认有 3.11.6 和 3.12 两个版本。

### 2. 建虚拟环境 + 安装

```powershell
cd "C:\Users\16406\Desktop\数据库实验报告\lab3"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install pyseekdb pylibseekdb
```

国内网络慢就加镜像：

```powershell
pip install pyseekdb pylibseekdb -i https://pypi.tuna.tsinghua.edu.cn/simple
```

> 本机 `.venv` 已经建好并装完，直接 `.\.venv\Scripts\Activate.ps1` 即可。

### 3. 选一种运行方式

**方式 A：嵌入式（最省事，推荐自己电脑用）**

不用启动任何服务，脚本里 `pyseekdb.Client(path="./data/seekdb")` 会自动拉起本地引擎，数据就在这个目录里。

**方式 B：服务器模式（推荐答辩演示 / 多人共用）**

```powershell
# 用 pip 包自带的 seekdb.exe 起服务（本目录已提供脚本）
.\deploy\start_seekdb_server.ps1

# 如果提示"未对文件进行数字签名/禁止运行脚本"，二选一：
#   1) 双击 启动seekdb服务器.bat（内部已带 -ExecutionPolicy Bypass）
#   2) 当前窗口临时放开：Set-ExecutionPolicy -Scope Process Bypass

# 或者 Docker
docker run -d -p 2881:2881 --name seekdb oceanbase/seekdb
```

首次启动要 bootstrap，**等 30~60 秒**，日志出现 `seekdb starts` 且端口 2881 可连才算好。然后：

```powershell
$env:SEEKDB_BACKEND="server"
```

数据默认落在 `data/server`（脚本里可改）。

---

## 四、实验 0 做什么：4 个脚本，一条线

任务书里实验 0 的要求是"了解 SeekDB 基本使用方法，完成数据增删改查与简单向量检索"。拆成 4 步，每一步都能单独跑、单独截图进报告：

| 脚本 | 对应实验 0 的要求 | 你会看到什么 |
| --- | --- | --- |
| `00_env_check.py` | 环境配置 | 打印 Python / pyseekdb / pylibseekdb 版本，连上引擎，`SELECT VERSION()`，建一张 3 维向量表并做第一次 Top-3 检索（水果例子） |
| `01_sql_basics.py` | 数据增删改查 | 建 4 张有关联的表（category/book/reader/borrow，含主键、外键、CHECK、索引），INSERT/UPDATE/DELETE，三表 LEFT JOIN + GROUP BY 统计，**借书事务**（成功提交 / 库存不足回滚），`EXPLAIN` 看索引 |
| `02_vector_search.py` | 简单向量检索 | 业务表里加 `VECTOR(4)` + HNSW 索引，插入 6 本书，Top-3 相似检索、向量 + 条件过滤、L2 与余弦两种距离、删除后检索结果同步消失、`EXPLAIN` 看到 `VECTOR INDEX SCAN` |
| `03_collection_api.py` | pyseekdb 用法（衔接实验 1/3） | Collection 的 create/add/query/where 过滤/get/update/delete，并证明 Collection 就是库里的表 |

运行：

```powershell
cd scripts
..\.venv\Scripts\python.exe 00_env_check.py
..\.venv\Scripts\python.exe 01_sql_basics.py
..\.venv\Scripts\python.exe 02_vector_search.py
..\.venv\Scripts\python.exe 03_collection_api.py

# 服务器模式就在前面加一行
$env:SEEKDB_BACKEND="server"
```

---

## 五、必须搞懂的 6 个概念（验收会问）

1. **`VECTOR(n)` 类型**：一列存 n 个 float。写入用字符串字面量 `'[0.1,0.2,0.3,0.4]'`。
2. **距离函数**：`l2_distance`（欧氏，越小越像）、`cosine_distance`（余弦距离，越小越像）、`inner_product`（内积，越大越像）。建索引时 `distance=l2` 要和查询用的函数一致，否则索引不走。
3. **HNSW 索引**：近邻图索引，`type=hnsw, lib=vsag`。`M`、`ef_construction`、`ef_search` 是精度/速度旋钮；数据量小的时候暴力扫描也够快，但实验要求你建索引并解释它。
4. **`ORDER BY 距离 APPROXIMATE LIMIT k`**：`APPROXIMATE` 表示"走向量索引近似检索"。**必须把距离表达式直接写在 ORDER BY 里，不能写别名**，否则报 `Using vector index without vector_sort_expr is not supported`。
5. **索引是异步的**：刚 insert 完立刻做 `APPROXIMATE` 查询可能返回 0 行，因为 HNSW 还在后台构建。解决：`CALL dbms_index_manager.refresh();`（Collection API 里是 `collection.refresh_index()`）。这是本实验最容易踩的坑。
6. **事务**：`BEGIN / COMMIT / ROLLBACK` 与 MySQL 一致；DDL 会隐式提交。借书/还书这种"扣库存 + 写记录"必须在同一事务里。

---

## 六、常见报错对照表

| 报错 | 原因 | 解决 |
| --- | --- | --- |
| `Embedded mode requires pylibseekdb` | Windows 没自动装 pylibseekdb | `pip install pylibseekdb` |
| `seekdb_open failed: code=-1` | 引擎起不来/客户端连不上：数据目录无权限、命名管道被安全软件拦截、上次进程没退干净 | 换 ASCII 路径；关掉拦截；任务管理器结束 `seekdb.exe`；或改用服务器模式 |
| `Using vector index without vector_sort_expr is not supported` | ORDER BY 用了别名 | 把 `l2_distance(...)` 原样写进 ORDER BY |
| `(1210, 'Invalid argument')` | 向量维度与建表维度不一致（最常见） | 检查 `VECTOR(n)` 的 n 和插入向量长度；Collection 默认 384 维 |
| 刚插入就查询返回 0 行 | HNSW 异步索引没刷 | `CALL dbms_index_manager.refresh();` |
| 连接 2881 被拒 | 服务还没 bootstrap 完 / 端口没映射 | 等 60 秒；`Get-NetTCPConnection -LocalPort 2881`；Docker 加 `-p 2881:2881` |
| 中文输出乱码 | Windows 控制台默认 GBK | 脚本里已 `sys.stdout.reconfigure(encoding="utf-8")`；或 `chcp 65001` |

---

## 七、实验 0 之后：阶段二怎么选

三选一，结合你综合应用的题目选：

- 想做的综合题是**图书馆** → 选**实验 3（中文语义查询）**，正好对应"输入一句话推荐科幻小说"；
- 想做的综合题是**课程知识库 / RAG 问答** → 选**实验 1（RAG）**；
- 想做的综合题是**宠物店 / 商品图像搜索** → 选**实验 2（图像搜索）**。

做完实验 0 你已经具备：建表 + 向量列 + HNSW + Top-K + 条件过滤。实验 3 会在此之上加"文本切块 + Embedding + 语义相似度"，实验 1 再加"检索结果拼 prompt 调大模型"。

---

## 八、有 Ubuntu 云服务器？可以搭上去

详细步骤、备案说明、安全组配置、SSH 隧道都在
[`docs/云服务器部署.md`](云服务器部署.md)，这里只给结论：

- 能搭：Ubuntu 20.04+ / x86_64 或 ARM64 / 内存 ≥2G，Docker 一条命令起服务；
- **没备案也能用 IP+端口**，但别用 80/443（这两个端口大陆云厂商会拦）；课程演示用 2881、8000 这类端口没问题；
- **更推荐 SSH 隧道**：`ssh -N -L 2881:127.0.0.1:2881 root@IP`，数据库不暴露公网，安全，也彻底绕开备案；
- 一键部署：`sudo ROOT_PASSWORD='强密码' bash deploy/deploy_seekdb_docker.sh`；
- 连通性自检：`python tools/远程连接测试.py <IP> 2881 <密码>`（连接、建表、向量检索、事务全测一遍）。

搭好之后，本目录所有脚本只要设三个环境变量就能连过去，代码零改动：

```powershell
$env:SEEKDB_BACKEND="server"
$env:SEEKDB_HOST="1.2.3.4"     # 或 127.0.0.1（走 SSH 隧道时）
$env:SEEKDB_PORT="2881"
$env:SEEKDB_PASSWORD="你的密码"
```

---

## 九、接一个真正的中文 Embedding 模型（做实验 3 / 综合题时用）

实验 0 为了离线可跑，用的是手写的 4 维"主题向量"，**它不代表真实语义**。真实项目要换成模型，按方便程度排：

1. **DashScope（阿里云百炼）`text-embedding-v3`**：注册送额度，中文效果好，`pip install dashscope`；
2. **SiliconFlow / 智谱等 OpenAI 兼容接口**：`OpenAIEmbeddingFunction(base_url=..., api_key=..., model="BAAI/bge-m3")`；
3. **Ollama 本地跑**：`ollama pull bge-m3`，用 `OllamaEmbeddingFunction`，完全离线；
4. **pyseekdb 自带 `DefaultEmbeddingFunction`**：`all-MiniLM-L6-v2`（384 维，英文为主），首次使用会从 Hugging Face 下载模型；国内建议先设 `$env:HF_ENDPOINT="https://hf-mirror.com"`。

换成真实模型后，`02_vector_search.py` 里的 `VECTOR(4)` 要改成 `VECTOR(1024)`（v3）或 `VECTOR(1024)`（bge-m3），查询向量改成 `embedding_model.encode(用户输入)` 的结果，其余 SQL 完全不变。

---

## 十、实验 0 报告可以这样写（骨架）

1. **实验目的**：掌握 SeekDB 部署与连接；掌握向量类型、向量索引、相似度检索；能在 SQL 中完成 CRUD/多表/事务。
2. **环境**：Windows 11 + Python 3.11.6 + pyseekdb 1.4.1 + pylibseekdb 1.4.1.post2 + 引擎 seekdb 1.4.1.0；部署方式（嵌入式/服务器）及理由。
3. **过程与结果**：贴 4 个脚本的关键输出（版本信息、建表、JOIN、事务回滚前后库存对比、Top-3 检索结果、`EXPLAIN` 的 `VECTOR INDEX SCAN`）。
4. **遇到的问题**：至少写 2 个真实踩坑（例：Windows 不自动装 pylibseekdb；异步索引导致查不到；ORDER BY 别名报错），以及怎么定位、怎么解决。
5. **小结**：SeekDB 与 MySQL、与专用向量库的差异；对后续综合应用的启发（业务表 + 向量列同库，检索结果回表关联）。

---

## 十一、本机实测输出（节选）

```text
===== 连接 seekdb =====
[连接] 服务器模式 127.0.0.1:2881，数据库 test
引擎版本: 5.7.25-OceanBase seekdb-v1.4.1.0
当前模式: server

===== 第一次向量检索：找和 [0.9, 1.0, 0.9] 最接近的 3 条（应该是水果） =====
    (3, '橙子', 0.2236)
    (2, '香蕉', 0.3742)
    (1, '苹果', 0.4690)

===== 事务：借书要么全成功，要么全回滚 =====
[借书成功] reader=1 book=三体          → available 5 → 4
[借书失败，已回滚] 《银河帝国：基地》已无可借库存
一致性检查: 通过

===== 向量检索：Top-3 相似图书 =====
    (3, '人工智能简史', '科技', 4, 0.5339)
    (2, '银河帝国：基地', '科幻', 0, 0.5452)
    (1, '三体', '科幻', 3, 0.5847)

===== 执行计划 =====
|0 |VECTOR INDEX SCAN|book(idx_book_vec)|
```
