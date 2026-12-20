"""生成黑白架构图（报告插图）。"""

from PIL import Image, ImageDraw, ImageFont

W, H = 1700, 820
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"
ink = (0, 0, 0)
gray = (90, 90, 90)
light = (235, 235, 235)

img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)


def f(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def box(x, y, w, h, title, lines, fill="white", title_fill=None):
    d.rectangle([x, y, x + w, y + h], fill=fill, outline=ink, width=3)
    if title_fill:
        d.rectangle([x, y, x + w, y + 46], fill=title_fill, outline=ink, width=3)
    d.text((x + 16, y + 24), title, fill=ink, font=f(22, True), anchor="lm")
    cy = y + 68
    for line in lines:
        d.text((x + 18, cy), line, fill=ink, font=f(18), anchor="lm")
        cy += 32


def arrow(x1, y1, x2, y2, label="", dashed=False, label_pos=None):
    if dashed:
        import math

        dist = math.hypot(x2 - x1, y2 - y1)
        steps = int(dist // 16)
        for i in range(steps):
            if i % 2 == 0:
                t0, t1 = i / steps, (i + 1) / steps
                d.line([(x1 + (x2 - x1) * t0, y1 + (y2 - y1) * t0),
                        (x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1)], fill=ink, width=3)
    else:
        d.line([(x1, y1), (x2, y2)], fill=ink, width=3)
    # 箭头
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    for sign in (-1, 1):
        d.line([(x2, y2),
                (x2 - 18 * math.cos(ang - sign * 0.4), y2 - 18 * math.sin(ang - sign * 0.4))],
               fill=ink, width=3)
    if label:
        lx, ly = label_pos or ((x1 + x2) / 2, (y1 + y2) / 2 - 16)
        d.text((lx, ly), label, fill=gray, font=f(16), anchor="mm")


d.text((40, 30), "商品与库存管理系统 · 系统架构", fill=ink, font=f(34, True))
d.text((40, 76), "业务走 SQL + 事务，智能检索走向量列；同库存储，不额外部署向量库", fill=gray, font=f(18))

# 浏览器
box(40, 300, 220, 150, "浏览器", ["HTML 页面", "表单 / 链接", "cookie 会话"])

# Web 应用
d.rectangle([360, 170, 880, 640], outline=ink, width=3)
d.text((380, 190), "FastAPI 应用（uvicorn，:8000）", fill=ink, font=f(24, True))
box(390, 240, 190, 165, "routers", ["解析参数", "依赖鉴权", "跳转 / 渲染"])
box(600, 240, 250, 165, "services", ["业务规则", "事务边界", "检索编排"])
box(390, 450, 460, 150, "db.py", ["pymysql 连接", "tx(): 提交 / 回滚", "query_all / query_one"])
d.text((640, 400), "→", fill=ink, font=f(30, True), anchor="mm")
d.text((610, 430), "调用", fill=gray, font=f(15), anchor="mm")
d.text((655, 632), "systemd 守护 · 启动依赖 Docker", fill=gray, font=f(15), anchor="lm")

# SeekDB
box(1080, 170, 560, 380, "SeekDB（Docker 容器，:2881）", [
    "数据库 shopdb（8 张表）",
    "product.embedding VECTOR(1024)",
    "HNSW 向量索引 idx_product_embedding",
    "事务 / 行锁 / CHECK / UNIQUE / 外键",
    "数据卷：/opt/seekdb（宿主机）",
], title_fill=light)

# Embedding
box(1080, 640, 560, 120, "Embedding 服务（外部）", ["硅基流动 BAAI/bge-m3，1024 维", "HTTPS / OpenAI 兼容接口"])

# 连线
arrow(260, 375, 360, 375, "HTTP")
arrow(880, 320, 1080, 320, "pymysql\n127.0.0.1:2881", label_pos=(980, 285))
arrow(880, 600, 1080, 700, "检索时调用", dashed=True, label_pos=(960, 690))

# 图例
d.text((40, 690), "说明：routers 是 HTTP 外壳；services 掌握业务规则与事务；db 只负责连接与事务原语；", fill=gray, font=f(17))
d.text((40, 725), "        向量列与业务字段同在 product 表，检索由 SeekDB 执行 HNSW，不在应用里计算。", fill=gray, font=f(17))

img.save("docs/验收/架构图.png")
print("saved", img.size)
