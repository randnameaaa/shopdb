# -*- coding: utf-8 -*-
"""生成《数据库系统课程综合应用实验报告》docx（白纸黑字、简洁排版）。"""

import os

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(BASE), "交付", "数据库系统综合应用实验报告.docx")
DOCX_DATE = "2026 年 12 月"

doc = Document()

# ---------------- 页面与默认样式 ----------------
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.top_margin = Cm(2.5)
sec.bottom_margin = Cm(2.5)
sec.left_margin = Cm(2.7)
sec.right_margin = Cm(2.7)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def set_font(run, size=12, bold=False, east="宋体", latin="Times New Roman"):
    run.font.name = latin
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)


def para(text="", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True,
         before=0, after=6, spacing=1.5, east="宋体", latin="Times New Roman"):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = spacing
    if indent:
        pf.first_line_indent = Pt(size * 2)
    r = p.add_run(text)
    set_font(r, size, bold, east, latin)
    return p


def h1(text):
    return para(text, size=16, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent=False,
                before=18, after=8, spacing=1.3, east="黑体", latin="Times New Roman")


def h2(text):
    return para(text, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent=False,
                before=12, after=6, spacing=1.3, east="黑体", latin="Times New Roman")


def h3(text):
    return para(text, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent=False,
                before=8, after=4, spacing=1.3, east="黑体", latin="Times New Roman")


def code(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.5)
    pf.space_before = Pt(4)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.0
    r = p.add_run(text)
    set_font(r, 9, False, east="宋体", latin="Consolas")
    # 浅灰底纹
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F2F2F2")
    p._p.get_or_add_pPr().append(shd)
    return p


def shade(cell, color="D9D9D9"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def table(headers, rows, widths=None, size=10.5, header=True):
    t = doc.add_table(rows=len(rows) + (1 if header else 0), cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    idx = 0
    if header:
        for j, h in enumerate(headers):
            cell = t.cell(0, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(h)
            set_font(r, size, True, east="黑体")
            shade(cell)
        idx = 1
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i + idx, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(val))
            set_font(r, size, False)
    if widths:
        for j, w in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(w)
    return t


def picture(path, width_cm, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width_cm))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(8)
    r = c.add_run(caption)
    set_font(r, 10.5, False, east="宋体")


def page_number_footer():
    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("第 ")
    set_font(r, 9)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    p._p.append(fld)
    r2 = p.add_run(" 页")
    set_font(r2, 9)


# ---------------- 封面 ----------------
for _ in range(3):
    doc.add_paragraph()

para("计算机科学与技术学院", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False,
     after=4, east="黑体")
para("数据库系统 课程实验报告", size=20, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False,
     after=24, east="黑体")

para("数智系统综合应用实验", size=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False,
     after=6, east="黑体")
para("——基于 SeekDB 的智能商品与库存管理系统", size=14, bold=False,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, after=30)

info = [
    ("实验题目", "数智系统综合应用实验——基于 SeekDB 的智能商品与库存管理系统"),
    ("学　　号", "202400130238"),
    ("班　　级", "24.5"),
    ("姓　　名", "彭震楠、×××"),
    ("Email", "1640662773@qq.com"),
    ("日　　期", DOCX_DATE),
]
table(["项目", "内容"], info, widths=[3.2, 12.3], size=11)
doc.add_paragraph()
para("（注：姓名一栏请补上组员真实姓名；本报告与源代码压缩包一并提交。）",
     size=10, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, after=0)

doc.add_page_break()

# ---------------- 摘要 ----------------
h1("摘　要")
para(
    "本实验设计并实现了一个面向小型商店/仓库的商品与库存管理系统。系统以 SeekDB 作为数据库，"
    "使用 FastAPI + Jinja2 构建 Web 应用，完成了商品、分类、供应商、供货关系、库存、出入库单及明细共 8 张表的设计，"
    "实现了商品管理、供应商管理、出入库、查询统计、三角色权限控制和异常处理；通过事务、行锁与数据库约束保证库存与单据的一致性。"
    "在业务系统之上，使用商品表的 VECTOR(1024) 列与 HNSW 向量索引，结合 bge-m3 中文 Embedding 模型实现自然语言语义检索、"
    "向量与关键词混合检索以及弱相关结果过滤。系统部署在 Ubuntu 云服务器的 Docker 容器中，通过浏览器即可完成全部业务与检索操作。"
)
para("关键词：SeekDB；向量检索；语义搜索；事务；权限控制；FastAPI", indent=False)

# ---------------- 一、实验目的 ----------------
h1("一、实验目的")
for i, t in enumerate([
    "综合运用数据库课程知识，完成需求分析、ER 图与关系模式设计，合理设置主键、外键、约束与索引；",
    "编写建表与数据操作 SQL，实现增、删、改、查、多表关联查询与聚合统计；",
    "实现完整业务流程，使用事务与行锁保证库存、单据数据的一致性；",
    "实现用户登录、角色权限与数据访问控制，妥善处理业务异常；",
    "使用 SeekDB 的向量检索能力实现与业务数据紧密结合的语义搜索功能；",
    "完成 Web 应用的开发、部署与测试，并能够解释核心实现。",
], 1):
    para(f"（{i}）{t}", indent=True)

# ---------------- 二、实验环境 ----------------
h1("二、实验软件和硬件环境")
table(
    ["类别", "配置"],
    [
        ("服务器", "腾讯云 Ubuntu 24.04 LTS，2 核 CPU / 2 GB 内存 / 50 GB 磁盘"),
        ("数据库", "SeekDB 1.4（OceanBase seekdb），Docker 容器 oceanbase/seekdb，端口 2881"),
        ("运行时", "Python 3.12、FastAPI、uvicorn、Jinja2、pymysql、python-dotenv"),
        ("Embedding", "硅基流动 BAAI/bge-m3，1024 维，OpenAI 兼容接口"),
        ("客户端", "Windows 11 + 浏览器；本地开发使用 Python 3.11 虚拟环境"),
        ("访问地址", "http://120.53.12.233:8000（Web 应用）；120.53.12.233:2881（SeekDB）"),
    ],
    widths=[3.0, 12.5],
)

# ---------------- 三、原理与方法 ----------------
h1("三、实验原理和方法")
para(
    "（1）关系模型与完整性。系统按关系模型设计 8 张表，使用主键保证实体完整性、外键保证参照完整性，"
    "并使用 UNIQUE、CHECK 约束把业务规则（如库存不能为负、价格必须为正、单号唯一）落到数据库层。"
)
para(
    "（2）事务与并发控制。出库操作需要在同一事务中扣减库存、写单据头、写单据明细。实现上使用 "
    "BEGIN/COMMIT/ROLLBACK 控制事务，使用 SELECT … FOR UPDATE 对库存行加锁，避免并发超卖；"
    "任何一步失败由事务回滚保证整体一致。"
)
para(
    "（3）索引。普通索引按查询场景建立，例如商品列表按“分类 + 价格”筛选，建立组合索引 (cat_id, price)；"
    "向量检索使用 SeekDB 的向量列 VECTOR(1024) 与 HNSW 近似最近邻索引，距离函数为余弦距离。"
)
para(
    "（4）向量检索与语义搜索。文本先经 Embedding 模型映射为 1024 维向量，检索时把用户查询同样向量化，"
    "在数据库中用 cosine_distance(embedding, 查询向量) 计算相似度，结合业务条件过滤（在售、有货、价格区间）与关键词召回，"
    "按加权分数融合排序，得到语义相关且可购买的候选商品。"
)
para(
    "（5）分层架构。Web 应用分为路由层（routers，处理 HTTP 参数与鉴权）、业务层（services，业务规则与事务边界）、"
    "数据访问层（db，连接与事务原语），页面使用 Jinja2 模板渲染，权限在服务端校验。"
)

# ---------------- 四、需求分析 ----------------
h1("四、需求分析")
h2("4.1 系统目标")
para(
    "系统面向小型商店或仓库的日常进销存业务：维护商品与分类、供应商与供货关系，记录采购入库、销售出库与退货入库，"
    "实时维护库存并给出低库存预警，支持按名称、类别、价格、库存状态查询与统计。"
    "同时，用户在不知道商品准确名称时，可以用自然语言描述需求（如“宿舍用的便携小台灯”），系统按语义推荐相关商品。"
)

h2("4.2 用户角色与权限")
table(
    ["角色", "账号示例", "可执行操作", "数据范围"],
    [
        ("管理员", "admin", "商品、供应商、出入库、统计、用户、SQL 控制台", "全部数据"),
        ("仓库操作员", "wh01", "出入库、库存查看、统计", "不能修改商品与价格；看不到用户管理"),
        ("查询用户", "viewer", "商品浏览、库存查看、统计、语义搜索", "看不到成本字段、看不到出入库单据、看不到已下架商品"),
    ],
    widths=[2.4, 2.2, 6.0, 4.9],
)

h2("4.3 业务流程")
para(
    "主流程为：管理员建立分类与供应商 → 录入商品（自动建立库存记录）→ 操作员进行采购入库或销售出库 → "
    "系统在事务中更新库存并生成单据与明细 → 用户按分类、价格、库存等条件查询商品，或通过“智能找货”按语义检索 → "
    "统计页汇总各分类库存、供应商供货与低库存预警。"
)
para(
    "需要特殊处理的业务异常包括：库存不足、数量非法、商品不存在、SKU 重复、单号重复、未登录或无权限、"
    "下架商品不应被普通用户检索到等。"
)

# ---------------- 五、数据库设计 ----------------
h1("五、数据库设计")
h2("5.1 概念结构设计")
para(
    "系统共涉及 8 个实体：用户、分类、供应商、商品、供货关系、库存、出入库单、出入库明细。"
    "主要联系为：分类与商品一对多；供应商与商品通过供货关系实现多对多；商品与库存一对一；"
    "商品与出入库明细一对多；出入库单与明细一对多；用户与出入库单一对多。ER 图如下。"
)
picture(os.path.join(BASE, "docs", "验收", "ER图.png"), 15.6, "图 1  系统 ER 图")

h2("5.2 关系模式")
para(
    "将 ER 图转换为如下关系模式（下划线部分为主键，* 标注外键）："
)
code(
    "users(user_id PK, username UNIQUE, password_hash, real_name, role, status, created_at)\n"
    "category(cat_id PK, name UNIQUE, parent_id* , sort_no)\n"
    "supplier(supplier_id PK, name UNIQUE, contact, phone, address, status)\n"
    "product(product_id PK, sku UNIQUE, name, cat_id*, brand, spec, unit, price, cost,\n"
    "        status, intro, embedding VECTOR(1024), embedding_status, embedding_error,\n"
    "        embedding_updated_at, created_at)\n"
    "product_supplier(product_id PK*, supplier_id PK*, supply_price, min_qty, lead_days)\n"
    "stock(product_id PK*, qty, safety_stock, updated_at)\n"
    "stock_order(order_id PK, order_no UNIQUE, type, supplier_id*, operator_id*,\n"
    "            total_qty, total_amount, remark, created_at)\n"
    "stock_order_item(order_id PK*, product_id PK*, qty, price)"
)

h2("5.3 主要表结构")
table(
    ["表名", "作用", "关键字段与约束"],
    [
        ("product", "商品主表", "sku 唯一；price>0；cost>=0；status∈(on,off)；embedding VECTOR(1024)"),
        ("stock", "库存（每个商品一行）", "qty>=0；safety_stock>=0；外键 product_id"),
        ("stock_order", "出入库单头", "order_no 唯一；type∈(in,out,return)；total_qty>0；外键 supplier/operator"),
        ("stock_order_item", "单据明细", "联合主键(order_id,product_id)；qty>0；外键到单据与商品"),
        ("users", "账号与角色", "username 唯一；role∈(admin,operator,viewer)；密码 PBKDF2 加盐存储"),
        ("category", "商品分类", "name 唯一；parent_id 自关联，支持父子分类"),
        ("supplier", "供应商", "name 唯一；status 控制合作/停用"),
        ("product_supplier", "供货关系", "联合主键；供货价、起订量、到货天数"),
    ],
    widths=[2.7, 3.8, 9.0],
)

h2("5.4 索引设计")
table(
    ["索引", "表/列", "用途"],
    [
        ("PRIMARY", "各表主键", "按主键定位与关联"),
        ("uk_product_sku / uk_order_no / uk_users_username", "唯一键", "防止重复 SKU、重复单号、重复用户名"),
        ("idx_product_cat_price", "product(cat_id, price)", "商品列表按分类与价格区间查询"),
        ("idx_product_status", "product(status)", "只查询在售商品、下架过滤"),
        ("idx_product_name", "product(name)", "按名称模糊查询"),
        ("idx_product_embedding", "product(embedding)", "HNSW 向量索引，余弦距离，用于语义 Top-K 检索"),
        ("idx_stock_qty", "stock(qty)", "低库存排序与筛选"),
        ("idx_order_created / idx_order_type", "stock_order(created_at) / (type,created_at)", "单据按时间倒序、按类型筛选"),
    ],
    widths=[7.2, 4.6, 3.7],
)
para(
    "设计原则：索引服务于真实查询条件。列表页以“分类 + 价格区间”为高频条件，因此建组合索引；"
    "向量检索以余弦相似度为排序依据，因此建立 HNSW 向量索引；"
    "低库存预警按 qty 排序，因此对 stock.qty 建索引。"
)

h2("5.5 向量列与向量索引")
para(
    "商品表新增 embedding VECTOR(1024) 列，用于存放商品文本（名称、分类、品牌、规格、简介、SKU）经 bge-m3 编码后的向量；"
    "同时增加 embedding_status（pending/ready/failed）记录向量生成状态，便于失败重试。"
    "向量索引定义为 cosine 距离的 HNSW 索引，检索时使用 ORDER BY cosine_distance(…) APPROXIMATE 触发索引。"
)
code(
    "CREATE TABLE product (\n"
    "  ...,\n"
    "  embedding VECTOR(1024) NULL,\n"
    "  embedding_status VARCHAR(20) NOT NULL DEFAULT 'pending',\n"
    "  CONSTRAINT ck_product_embedding_status\n"
    "    CHECK (embedding_status IN ('pending','ready','failed'))\n"
    ") ORGANIZATION = HEAP;\n"
    "CREATE VECTOR INDEX idx_product_embedding ON product (embedding)\n"
    "  WITH (distance=cosine, type=hnsw, lib=vsag);"
)

# ---------------- 六、系统实现 ----------------
h1("六、系统设计与实现")
h2("6.1 总体架构")
picture(os.path.join(BASE, "docs", "验收", "架构图.png"), 15.6, "图 2  系统架构图")
para(
    "浏览器通过 HTTP 访问部署在云服务器上的 FastAPI 应用；应用通过 pymysql 以 MySQL 协议连接本机 SeekDB；"
    "语义检索时，业务层调用外部 Embedding 接口把用户输入编码为向量，再在 SeekDB 中执行向量检索与回表。"
    "Web 应用由 systemd 守护，SeekDB 运行在 Docker 容器中，数据目录挂在宿主机 /opt/seekdb。"
)

h2("6.2 代码结构")
table(
    ["路径", "功能"],
    [
        ("app/main.py", "应用装配、会话中间件、登录/登出、概览、全局异常处理"),
        ("app/routers/", "HTTP 路由：products / stock / search / stats / admin / sql_console"),
        ("app/services/stock_service.py", "出入库业务与事务（锁行、扣减、写单、写明细）"),
        ("app/services/search_service.py", "语义检索：意图抽取、向量召回、关键词召回、融合、弱相关过滤"),
        ("app/services/embedding_service.py", "Embedding 提供方分发（bge-m3 / local_hash）"),
        ("app/services/product_vector_service.py", "商品文本拼装、向量写回与批量同步"),
        ("app/db.py", "连接、事务上下文 tx()、查询封装"),
        ("app/auth.py", "密码哈希、登录校验、require() 角色依赖"),
        ("app/templates/", "Jinja2 页面（登录、概览、商品、库存、单据、统计、智能找货、SQL 控制台等）"),
        ("sql/schema.sql、seed.sql", "建表脚本与测试数据（20 商品、6 单据、3 账号）"),
        ("deploy/deploy_web.py", "一键部署：打包上传、venv、.env、systemd、健康检查"),
    ],
    widths=[6.2, 9.3],
)

h2("6.3 关键业务流程：出库事务")
para(
    "出库是本系统最能体现事务一致性的流程。路由层只做参数解析和鉴权，事务边界在 stock_service.create_order 中。"
)
code(
    "def create_order(order_type, operator_id, items, supplier_id=None, remark=''):\n"
    "    with tx() as conn:                       # 开启事务，异常自动 rollback\n"
    "        for pid, qty in merged.items():\n"
    "            cur.execute(\"SELECT ... FROM product LEFT JOIN stock \"\n"
    "                        \"WHERE product_id=%s FOR UPDATE\", (pid,))   # 行锁\n"
    "            row = cur.fetchone()\n"
    "            if order_type == 'out':\n"
    "                if row['stock_qty'] < qty:\n"
    "                    raise BusinessError('库存不足...')               # 回滚\n"
    "                cur.execute(\"UPDATE stock SET qty=qty-%s ...\")\n"
    "            else:\n"
    "                cur.execute(\"UPDATE stock SET qty=qty+%s ...\")\n"
    "            ...\n"
    "        cur.execute(\"INSERT INTO stock_order ...\")\n"
    "        for pid, qty, price in lines:\n"
    "            cur.execute(\"INSERT INTO stock_order_item ...\")"
)
para(
    "出库的一致性由四层共同保证：应用层先校验数量与库存；SELECT … FOR UPDATE 对库存行加锁，"
    "使并发出库串行化；同一事务中完成“扣减库存 + 写单头 + 写明细”，任一步失败整体回滚；"
    "数据库层还有 CHECK(qty>=0) 与 UNIQUE(order_no) 兜底。实测当出库数量为 99999 时，"
    "页面提示“库存不足：现有 120，需要 99999”，库存、单据数、明细数均不变；"
    "在 SQL 控制台执行 BEGIN → UPDATE → 插入重复单号 → ROLLBACK，库存从 120 到 110 后回滚为 120。"
)

h2("6.4 权限控制")
para(
    "系统实现三层权限控制：路由层通过 Depends(require('admin')) 等依赖拦截未登录与越权请求（未登录 303 跳转登录，"
    "角色不符返回 403）；查询层在 SQL 中根据角色决定是否返回成本字段（查询用户得到 NULL AS cost）以及是否过滤下架商品"
    "（非管理员强制 p.status='on'）；页面层只显示当前角色可用的入口。实测 viewer 访问 /orders 返回 403 且商品列表不含成本，"
    "operator 访问 /products/new 返回 403。"
)

h2("6.5 异常处理")
para(
    "业务规则失败抛出 BusinessError（如库存不足、数量非法、商品不存在），由路由捕获后以 flash 消息显示并重定向；"
    "其他异常由全局处理器与路由的兜底异常捕获；数据库约束（唯一键、CHECK、外键）作为最后一道防线。"
    "管理员 SQL 控制台还限制单次 SQL 长度、单条结果最多 200 行，并禁止 DROP DATABASE/TRUNCATE/SHUTDOWN 等危险语句。"
)

# ---------------- 七、智能功能 ----------------
h1("七、SeekDB 智能功能")
h2("7.1 功能设计")
para(
    "系统在商品表中保存向量，实现“智能找货”：用户输入自然语言需求，系统先抽取价格、库存等意图，"
    "再通过 SeekDB 的向量列与 HNSW 索引召回语义相关商品，同时用关键词召回补充精确匹配，按 0.65/0.35 加权融合，"
    "随后过滤弱相关结果，回表带出价格、库存、分类与供应商信息。"
)

h2("7.2 向量生成与同步")
para(
    "商品新增或编辑时，系统将名称、分类、品牌、规格、简介、SKU 拼成一段文本，调用 bge-m3 得到 1024 维向量，"
    "与商品数据在同一事务中写回 embedding 列；若 Embedding 服务暂不可用，商品仍可保存并标记 embedding_status='failed'，"
    "之后可用 scripts/sync_product_embeddings.py --all 批量补同步。批量写入后执行 CALL dbms_index_manager.refresh() "
    "刷新 HNSW 索引，避免异步索引导致的漏查。"
)

h2("7.3 检索流程与 SQL")
para("检索的核心是“业务过滤 + 向量排序”在同一条 SQL 中完成，例如：")
code(
    "SELECT p.product_id, p.name,\n"
    "       ROUND(cosine_distance(p.embedding, '[查询向量]'), 6) AS dist\n"
    "FROM product p\n"
    "WHERE p.status = 'on'\n"
    "  AND EXISTS (SELECT 1 FROM stock s WHERE s.product_id=p.product_id AND s.qty>0)\n"
    "ORDER BY cosine_distance(p.embedding, '[查询向量]') APPROXIMATE\n"
    "LIMIT 40;"
)
para(
    "向量召回与关键词召回合并后先按分数排序，再进行弱相关过滤：语义分低于 max(0.50, 最高语义分-0.10) 且关键词分低于 0.40 的结果被丢弃，"
    "页面会显示“已过滤 N 条弱相关结果”。若 Embedding 接口不可用，自动降级为关键词检索并在页面提示。"
)

h2("7.4 检索效果")
table(
    ["查询", "local_hash（离线兜底）", "bge-m3（正式）"],
    [
        ("宿舍照明", "字面不匹配，效果差", "2 条：护眼LED台灯、落地阅读灯（过滤 18 条）"),
        ("台灯", "能匹配字面但混入无关商品", "4 条台灯（过滤 16 条）"),
        ("给电脑充电的", "结果杂乱", "65W 氮化镓充电器、Type-C 数据线、快充头"),
        ("宠物粮（无此商品）", "返回无关结果", "0 条，提示未找到（过滤 20 条）"),
    ],
    widths=[3.4, 5.6, 6.5],
)

h2("7.5 权限与数据可见性")
para(
    "语义检索同样遵守业务权限：查询者只能检索到在售商品；下架或删除的商品在 SQL 的 WHERE 条件中就被过滤，"
    "不是先检索再隐藏；成本字段只对有权限的角色返回。数据更新（改文案、下架）与向量更新保持同步，避免检索到过期数据。"
)

# ---------------- 八、测试 ----------------
h1("八、系统测试")
para(
    "系统按功能流程、异常与约束、权限隔离、事务一致性、语义检索五类进行了测试，主要用例如下（完整 38 条见仓库 docs/验收/测试用例.md）。"
)
table(
    ["编号", "测试内容", "预期结果", "结果"],
    [
        ("T01", "admin 登录", "进入概览，显示角色", "通过"),
        ("T02", "错误密码登录", "提示用户名或密码错误", "通过"),
        ("T03", "商品按分类、关键词、价格筛选", "返回符合条件的商品", "通过"),
        ("T04", "正常入库/出库", "库存增减，生成单据与明细", "通过"),
        ("T05", "出库数量 99999", "提示库存不足，库存与单据不变", "通过"),
        ("T06", "出库数量为 0 或负数", "被表单/业务校验拒绝", "通过"),
        ("T07", "新增重复 SKU", "提示 SKU 已存在（唯一约束）", "通过"),
        ("T08", "数据库 UPDATE stock qty=-1", "报 check constraint violated，数据不变", "通过"),
        ("T09", "BEGIN; UPDATE; INSERT 重复单号; ROLLBACK", "库存 120→110→120，单据数不变", "通过"),
        ("T10", "viewer 访问单据、商品新增", "返回 403", "通过"),
        ("T11", "viewer 查看商品列表", "不显示成本字段，看不到下架商品", "通过"),
        ("T12", "operator 访问商品新增", "返回 403（仅可出入库）", "通过"),
        ("T13", "查询“宿舍照明”", "返回 2 条台灯（语义匹配）", "通过"),
        ("T14", "查询“宠物粮”", "返回 0 条并提示未找到", "通过"),
        ("T15", "价格/有货筛选", "检索结果满足条件", "通过"),
    ],
    widths=[1.4, 6.0, 6.3, 1.8],
)

# ---------------- 九、部署 ----------------
h1("九、部署与运行")
para(
    "SeekDB 以 Docker 容器运行在 Ubuntu 云服务器上，端口映射为 0.0.0.0:2881，数据目录挂载到宿主机 /opt/seekdb，"
    "容器重启后数据保留；内存限制 1 GB 以适配 2 GB 的云主机。"
)
code(
    "docker run -d --name seekdb -p 2881:2881 \\\n"
    "  -e ROOT_PASSWORD='***' -e MEMORY_LIMIT=1G -v /opt/seekdb:/var/lib/seekdb \\\n"
    "  --restart unless-stopped oceanbase/seekdb\n"
    "# 初始化：python tools/远程SQL控制台.py -f sql/schema.sql\n"
    "#           python tools/远程SQL控制台.py -f sql/seed.sql\n"
    "# 重建向量：/opt/shopdb/venv/bin/python scripts/sync_product_embeddings.py --all"
)
para(
    "Web 应用由 systemd 服务 shopdb 守护，ExecStart 为 uvicorn app.main:app --host 0.0.0.0 --port 8000；"
    "部署脚本 deploy/deploy_web.py 负责打包上传、创建虚拟环境、写入 .env（保留服务器已有配置）、注册服务并做健康检查。"
)
table(
    ["账号", "密码", "角色"],
    [
        ("admin", "admin123", "管理员（含 SQL 控制台）"),
        ("wh01", "wh123456", "仓库操作员"),
        ("viewer", "guest123", "查询用户"),
    ],
    widths=[3.0, 3.0, 9.5],
)

# ---------------- 十、结论 ----------------
h1("十、结论与体会")
h2("10.1 完成情况")
para(
    "系统完成了商品、供应商、库存、出入库、查询统计、权限控制与异常处理等业务功能，实现了基于 SeekDB 向量列的语义检索，"
    "并已部署到云服务器、可通过浏览器访问；建表脚本、测试数据、测试用例与验收材料均随代码提交。"
)
h2("10.2 遇到的问题与解决")
table(
    ["问题", "原因与解决"],
    [
        ("Windows 上 pyseekdb 无法直接启动嵌入式引擎", "pyseekdb 在 Windows 上不自动安装 pylibseekdb；手动安装 pylibseekdb 后仍受命名管道限制，"
                                                        "因此改用服务器模式：用 MySQL 协议连接 SeekDB（2881）"),
        ("向量写入后立即检索不到", "HNSW 索引异步构建，需要调用 CALL dbms_index_manager.refresh() 或执行 collection.refresh_index()"),
        ("部署后检索结果变成乱码/不相关", "部署脚本曾重写 .env，把 bge-m3 配置覆盖为 local_hash，而数据库里是 bge-m3 向量；"
                                        "改为合并策略（本地环境变量 > 服务器已有值 > 默认值）并固定 .env 属主"),
        ("语义检索结果混入无关商品", "短文本商品库的余弦相似度整体偏高，单一阈值不可靠；改为“相对最高分-窗口”+绝对下限+关键词兜底"),
    ],
    widths=[5.2, 10.3],
)
h2("10.3 收获与不足")
para(
    "通过本实验，加深了对关系建模、约束与索引设计、事务与并发控制、权限隔离的理解，也实际体验了向量数据库与传统关系数据库融合后的"
    "检索方式：Embedding 模型负责把文字变成向量，检索、排序与业务过滤仍由数据库完成。"
    "不足方面：当前数据规模较小，HNSW 的优势未充分体现；语义检索依赖外部 Embedding 服务，断网时会降级为关键词检索；"
    "系统未实现图片、盘点、退货单等扩展功能。"
)

# ---------------- 十一、问答 ----------------
h1("十一、问题与回答")
qa = [
    ("Q1：为什么用 SeekDB，而不是 MySQL 加一个独立的向量库？",
     "A：向量存在 product 表的 embedding 列中，与价格、库存等业务字段位于同一行。检索时可以在一条 SQL 里完成业务过滤、"
     "向量排序和回表关联，不需要在业务库与向量库之间同步数据；事务、外键、CHECK 约束也是同一套。"),
    ("Q2：如何保证出库时库存与单据一致？",
     "A：出库在一个事务内完成：先 SELECT … FOR UPDATE 锁住库存行，校验库存足够后扣减，再插入单据头与明细，最后提交；"
     "任何一步失败都会回滚。数据库层还有 CHECK(qty>=0) 与 UNIQUE(order_no) 兜底。"),
    ("Q3：商品修改后向量怎么保持同步？",
     "A：商品新增或编辑时同步重新生成向量并写回；如果调用 Embedding 失败，商品仍然保存并标记 failed，"
     "之后通过 scripts/sync_product_embeddings.py 补同步；下架商品在检索 SQL 的 WHERE 条件中直接过滤。"),
    ("Q4：弱相关过滤的阈值是怎么确定的？",
     "A：实测短文本商品库中无关商品的语义相似度也可达到 0.4～0.5，因此采用“相对最高分减去窗口 + 绝对下限 + 关键词兜底”的组合规则，"
     "并把阈值做成配置项（SEARCH_SEM_FLOOR/SEARCH_SEM_WINDOW/SEARCH_LEX_FLOOR）便于调整。"),
]
for q, a in qa:
    para(q, bold=True, indent=False, before=6, after=2)
    para(a, indent=True)

# ---------------- 附录 ----------------
h1("附录：提交文件说明")
table(
    ["文件/目录", "说明"],
    [
        ("app/", "Web 应用源码（routers、services、templates、static）"),
        ("sql/schema.sql、sql/seed.sql", "建表脚本与测试数据"),
        ("sql/02_semantic_search.sql", "已有数据库增加向量列的迁移脚本"),
        ("scripts/sync_product_embeddings.py", "商品向量批量生成/补同步"),
        ("scripts/make_er_diagram.py、make_architecture_diagram.py", "生成 ER 图与架构图"),
        ("deploy/", "SeekDB 与 Web 应用的部署脚本"),
        ("tools/", "远程 SQL 控制台、连通性自检脚本"),
        ("docs/", "阶段说明、语义搜索实现说明、验收材料（流程、SQL、测试用例、核心代码导览）"),
        ("docs/验收/ER图.png、架构图.png", "本报告使用的两张图"),
        ("README.md", "运行说明、功能说明、环境变量与协作约定"),
    ],
    widths=[7.0, 8.5],
)

page_number_footer()
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved:", OUT)
