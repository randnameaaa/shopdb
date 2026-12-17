"""生成 ER 图（PNG），用于验收讲解 / 报告插图。"""

from PIL import Image, ImageDraw, ImageFont

W, H = 1800, 1260
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"

ink = (20, 36, 54)
muted = (91, 107, 124)
line = (200, 210, 220)
teal = (14, 124, 134)
dark = (24, 45, 68)

img = Image.new("RGB", (W, H), (250, 251, 252))
d = ImageDraw.Draw(img)


def f(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


TABLES = {
    "users": ("users 用户", ["PK user_id", "username 唯一", "password_hash", "role 角色", "status 状态"], 80, 130),
    "category": ("category 分类", ["PK cat_id", "name 名称", "parent_id 自关联"], 80, 470),
    "supplier": ("supplier 供应商", ["PK supplier_id", "name 名称唯一", "contact / phone"], 1300, 130),
    "product": ("product 商品", ["PK product_id", "sku 唯一", "FK cat_id", "price / cost", "embedding VECTOR(1024)", "embedding_status"], 620, 430),
    "product_supplier": ("product_supplier 供货", ["PK product_id + supplier_id", "supply_price 供货价", "min_qty / lead_days"], 1300, 450),
    "stock": ("stock 库存", ["PK product_id", "qty 库存量", "safety_stock 安全库存"], 620, 890),
    "stock_order": ("stock_order 出入库单", ["PK order_id", "order_no 单号唯一", "type: in/out/return", "FK supplier_id / operator_id"], 80, 800),
    "stock_order_item": ("stock_order_item 明细", ["PK order_id + product_id", "qty 数量", "price 单价"], 1300, 890),
}
BOX_W = 330


def box_h(name):
    return 70 + 34 * len(TABLES[name][1]) + 14


def box_rect(name):
    _, _, x, y = TABLES[name]
    return x, y, x + BOX_W, y + box_h(name)


def mid(name):
    x, y, x2, y2 = box_rect(name)
    return (x + x2) / 2, (y + y2) / 2


# 正交折线：每次只走水平/垂直；一条路径是若干点
PATHS = {
    "category->product": ([(410, 560), (520, 560), (520, 500), (620, 500)], "1 : N"),
    "supplier->product_supplier": ([(1465, 310), (1465, 450)], "1 : N"),
    "product->product_supplier": ([(950, 560), (1300, 560)], "1 : N"),
    "product->stock": ([(785, 718), (785, 890)], "1 : 1"),
    "product->stock_order_item": ([(950, 600), (1120, 600), (1120, 1000), (1300, 1000)], "1 : N"),
    "stock_order->stock_order_item": ([(245, 1020), (245, 1110), (1465, 1110), (1465, 1076)], "1 : N"),
    "users->stock_order": ([(80, 257), (45, 257), (45, 1000), (80, 1000)], "1 : N"),
    "supplier->stock_order": ([(1630, 310), (1740, 310), (1740, 1180), (300, 1180), (300, 1020)], "0..1 : N"),
}

for key, (points, label) in PATHS.items():
    dashed = key == "supplier->stock_order"
    for i in range(len(points) - 1):
        (x1, y1), (x2, y2) = points[i], points[i + 1]
        if dashed:
            # 简单虚线
            import math

            dist = math.hypot(x2 - x1, y2 - y1)
            steps = int(dist // 14)
            for s in range(steps):
                t0, t1 = s / steps, (s + 0.5) / steps
                d.line([(x1 + (x2 - x1) * t0, y1 + (y2 - y1) * t0),
                        (x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1)], fill=(170, 182, 195), width=2)
        else:
            d.line([points[i], points[i + 1]], fill=(178, 190, 202), width=2)
    # 标签位置：优先取指定点，否则第一段中点
    label_pos = {
        "users->stock_order": (45, 620),
        "supplier->stock_order": (1740, 800),
        "stock_order->stock_order_item": (700, 1110),
    }.get(key)
    if label_pos:
        lx, ly = label_pos
    else:
        (x1, y1), (x2, y2) = points[0], points[1]
        lx, ly = (x1 + x2) / 2, (y1 + y2) / 2
    d.rectangle([lx - 30, ly - 12, lx + 30, ly + 12], fill=(250, 251, 252))
    d.text((lx, ly), label, fill=muted, font=f(15), anchor="mm")

for name, (title, cols, x, y) in TABLES.items():
    h = box_h(name)
    d.rounded_rectangle([x, y, x + BOX_W, y + h], radius=10, fill=(255, 255, 255), outline=line, width=2)
    d.rectangle([x, y, x + BOX_W, y + 46], fill=dark)
    d.text((x + 14, y + 23), title, fill=(255, 255, 255), font=f(19, True), anchor="lm")
    cy = y + 62
    for c in cols:
        color = teal if ("PK" in c or "FK" in c) else ink
        d.text((x + 14, cy), c, fill=color, font=f(16, "PK" in c or "FK" in c), anchor="lm")
        cy += 34

d.text((60, 30), "商品与库存管理系统 · ER 图", fill=ink, font=f(30, True))
d.text((60, 72), "8 张表 · PK 主键 / FK 外键 · 向量列在 product 表 · 虚线为可空外键", fill=muted, font=f(18))

img.save("docs/验收/ER图.png")
print("saved docs/验收/ER图.png", img.size)
