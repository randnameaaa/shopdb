"""商品语义检索：向量召回 + 关键词召回 + 业务字段回表。

为什么分两段查：
1. 第一段只在 product 表上做近似检索，SQL 里只有向量距离和标量条件，
   执行计划能稳定走 HNSW 向量索引，不会被 JOIN 干扰；
2. 第二段按 product_id 回表 JOIN category / stock 取业务字段，
   保证结果里的价格、库存、分类是数据库当前值，而不是建索引时的快照。

打分口径：
- semantic_score：由 SeekDB 的 cosine_distance 换算成 0~1；
- lexical_score：查询词在名称/品牌/规格/简介里的加权覆盖率；
- final = 0.65 × 语义 + 0.35 × 关键词（纯关键词命中时按 0.9 × 覆盖率折算）。
"""

from __future__ import annotations

import re
import time
from typing import Any

from markupsafe import Markup, escape

from .. import config, db
from .embedding_service import EmbeddingError, embed_one, vector_to_literal

# 文本字段权重：名称最重要，简介最次要。
FIELD_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("name", 3.0),
    ("sku", 2.0),
    ("brand", 1.6),
    ("spec", 1.4),
    ("cat_name", 1.4),
    ("intro", 1.0),
)

# 口语填充词，参与检索会把结果带偏。
FILLER_PATTERNS = (
    r"我想(要|买|找)?", r"帮我(找|搜|查|看看)", r"给我(找|推荐)", r"有没有", r"有哪些",
    r"推荐(一下|几款|点)?", r"找(一个|一款|个|款)", r"想要", r"需要", r"麻烦", r"请",
    r"一下", r"比较", r"什么", r"怎么", r"吗", r"呢", r"吧", r"啊",
)

STOP_TOKENS = {
    "的", "了", "是", "我", "你", "他", "在", "有", "和", "与", "就", "都", "也",
    "个", "件", "用", "能", "可以", "适合", "一款", "一个", "一些", "这", "那",
}


def parse_price(value: str, field: str) -> float | None:
    """解析筛选框里的价格，空值表示不限。"""
    value = (value or "").strip()
    if not value:
        return None
    try:
        number = float(value)
    except ValueError as exc:
        raise ValueError(f"{field}必须是数字") from exc
    if number < 0:
        raise ValueError(f"{field}不能为负数")
    return number


# --------------------------------------------------------------------------
# 查询理解
# --------------------------------------------------------------------------
def normalize_query(text: str) -> str:
    """去掉口语填充词，统一大小写和连字符，保留有语义的实词。"""
    q = (text or "").strip().lower()
    q = q.replace("－", "-").replace("—", "-").replace("　", " ")
    for pattern in FILLER_PATTERNS:
        q = re.sub(pattern, " ", q)
    q = re.sub(r"\s+", " ", q).strip(" ，。,.!！?？")
    return q


def extract_intent(query: str) -> dict:
    """从自然语言里抽出价格上限/区间和"要现货"这类意图。

    只做确定性规则，不猜；抽不到就不加过滤，避免把用户没说的条件强加上去。
    """
    raw = query or ""
    intent: dict[str, Any] = {"price_max": None, "price_min": None, "in_stock": False, "cleaned": raw}

    def to_num(s: str) -> float | None:
        try:
            return float(s)
        except (TypeError, ValueError):
            return None

    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块|rmb)?\s*(?:以内|以下|之内|左右以内)", raw, re.I)
    if not m:
        m = re.search(r"不超过\s*(\d+(?:\.\d+)?)", raw)
    if not m:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块)\s*(?:以下|内)", raw)
    if m:
        intent["price_max"] = to_num(m.group(1))

    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块)?\s*[-~到至]\s*(\d+(?:\.\d+)?)\s*(?:元|块)", raw)
    if m:
        low, high = to_num(m.group(1)), to_num(m.group(2))
        if low is not None and high is not None and low <= high:
            intent["price_min"], intent["price_max"] = low, high

    if re.search(r"有货|现货|有库存|能马上|马上要", raw):
        intent["in_stock"] = True

    # 把这些数字表达从检索文本里去掉，否则"100元以内"会被当成商品关键词。
    cleaned = raw
    for pattern in (
        r"\d+(?:\.\d+)?\s*(?:元|块)?\s*(?:以内|以下|之内)",
        r"不超过\s*\d+(?:\.\d+)?",
        r"\d+(?:\.\d+)?\s*(?:元|块)?\s*[-~到至]\s*\d+(?:\.\d+)?\s*(?:元|块)?",
        r"有货|现货|有库存",
    ):
        cleaned = re.sub(pattern, " ", cleaned)
    intent["cleaned"] = cleaned.strip()
    return intent


def tokenize_query(text: str) -> list[str]:
    """中文单字 + 二元组，英文/数字按词切。

    二元组让"宿舍台灯"能命中"宿舍款台灯"，单字兜住用户输入的生僻组合。
    """
    q = (text or "").lower()
    if not q:
        return []

    parts = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", q)
    cjk = [x for x in parts if re.fullmatch(r"[\u4e00-\u9fff]", x)]
    tokens: list[str] = list(parts)
    tokens += [f"{cjk[i]}{cjk[i + 1]}" for i in range(len(cjk) - 1)]

    result: list[str] = []
    for token in tokens:
        if token in STOP_TOKENS:
            continue
        if token and token not in result:
            result.append(token)
    return result[:16]


# --------------------------------------------------------------------------
# 结构化条件（第一段查询用，别名固定为 p）
# --------------------------------------------------------------------------
def build_where(
    *,
    user: dict,
    cat: str = "",
    status: str = "",
    low: str = "",
    price_min: float | None = None,
    price_max: float | None = None,
    in_stock: bool = False,
) -> tuple[list[str], list[Any]]:
    where: list[str] = []
    args: list[Any] = []

    if user.get("role") != "admin":
        # 非管理员只能看到在售商品，这条在 SQL 层生效，不依赖前端隐藏。
        where.append("p.status = 'on'")
    elif status in ("on", "off"):
        where.append("p.status = %s")
        args.append(status)

    if cat:
        try:
            where.append("p.cat_id = %s")
            args.append(int(cat))
        except ValueError as exc:
            raise ValueError("分类参数不合法") from exc

    if price_min is not None:
        where.append("p.price >= %s")
        args.append(price_min)
    if price_max is not None:
        where.append("p.price <= %s")
        args.append(price_max)

    if in_stock:
        where.append(
            "EXISTS (SELECT 1 FROM stock s2 "
            "WHERE s2.product_id = p.product_id AND s2.qty > 0)"
        )
    if low == "1":
        where.append(
            "EXISTS (SELECT 1 FROM stock s3 WHERE s3.product_id = p.product_id "
            "AND s3.qty <= s3.safety_stock)"
        )
    return where, args


# --------------------------------------------------------------------------
# 两段式检索
# --------------------------------------------------------------------------
def _vector_rank(query: str, where: list[str], args: list[Any], limit: int) -> list[tuple[int, float]]:
    """只查 product 表做向量 Top-K，返回 [(product_id, 余弦距离)]。"""
    vector_literal = vector_to_literal(embed_one(query))
    conditions = " AND ".join(["p.embedding IS NOT NULL"] + where)
    sql = f"""
        SELECT p.product_id,
               ROUND(cosine_distance(p.embedding, %s), 6) AS cos_dist
        FROM product p
        WHERE {conditions}
        ORDER BY cosine_distance(p.embedding, %s) APPROXIMATE
        LIMIT {int(limit)}
    """
    rows = db.query_all(sql, [vector_literal] + list(args) + [vector_literal])
    result = []
    for row in rows:
        try:
            dist = float(row["cos_dist"])
        except (TypeError, ValueError):
            dist = 2.0
        result.append((int(row["product_id"]), dist))
    return result


def _keyword_rank(tokens: list[str], where: list[str], args: list[Any], limit: int) -> list[int]:
    """关键词召回：任意词命中任意文本字段即可，取候选集交给 Python 精排。"""
    if not tokens:
        return []

    text_expr = "CONCAT_WS(' ', p.name, p.sku, p.brand, p.spec, p.intro, c.name)"
    clauses = [f"{text_expr} LIKE %s" for _ in tokens]
    conditions = " AND ".join(where) if where else "1=1"
    sql = f"""
        SELECT DISTINCT p.product_id
        FROM product p
        JOIN category c ON c.cat_id = p.cat_id
        WHERE {conditions} AND ({' OR '.join(clauses)})
        LIMIT {int(limit)}
    """
    keyword_args = list(args) + [f"%{token}%" for token in tokens]
    return [int(r["product_id"]) for r in db.query_all(sql, keyword_args)]


def _fetch_rows(ids: list[int], include_cost: bool) -> dict[int, dict]:
    """第二段：按主键回表，取当前业务字段。"""
    if not ids:
        return {}

    cost_expr = "p.cost" if include_cost else "NULL AS cost"
    placeholders = ",".join(["%s"] * len(ids))
    sql = f"""
        SELECT p.product_id, p.sku, p.name, p.brand, p.spec, p.unit, p.price,
               {cost_expr}, p.status, p.intro,
               c.name AS cat_name, c.cat_id,
               COALESCE(s.qty, 0) AS qty,
               COALESCE(s.safety_stock, 0) AS safety_stock
        FROM product p
        JOIN category c ON c.cat_id = p.cat_id
        LEFT JOIN stock s ON s.product_id = p.product_id
        WHERE p.product_id IN ({placeholders})
    """
    return {int(r["product_id"]): r for r in db.query_all(sql, ids)}


def lexical_score(row: dict, tokens: list[str], full_query: str) -> float:
    """加权覆盖率：每个词只要在某字段命中，就取该字段的最高权重。"""
    if not tokens:
        return 0.0

    haystack = {field: str(row.get(field) or "").lower() for field, _ in FIELD_WEIGHTS}
    total = 0.0
    for token in tokens:
        best = 0.0
        for field, weight in FIELD_WEIGHTS:
            if token in haystack[field]:
                best = max(best, weight)
        total += best

    score = total / (FIELD_WEIGHTS[0][1] * len(tokens))

    # 整句命中是强信号，额外加权。
    phrase = (full_query or "").lower().strip()
    if phrase:
        if phrase in haystack["name"]:
            score += 0.30
        elif phrase in haystack["intro"] or phrase in haystack["spec"]:
            score += 0.12
    return min(1.0, score)


def highlight(text: str, tokens: list[str]) -> Markup:
    """把命中的词包成 <mark>。先按命中区间切分再逐段转义，避免破坏标签。"""
    source = str(text or "")
    words = sorted(
        {t for t in tokens if len(t) >= 2 and t.lower() != "mark"},
        key=len,
        reverse=True,
    )
    if not words:
        return Markup(str(escape(source)))

    pattern = "|".join(re.escape(w) for w in words)
    pieces: list[str] = []
    pos = 0
    for m in re.finditer(pattern, source, flags=re.IGNORECASE):
        if m.start() > pos:
            pieces.append(str(escape(source[pos:m.start()])))
        pieces.append("<mark>" + str(escape(m.group(0))) + "</mark>")
        pos = m.end()
    pieces.append(str(escape(source[pos:])))
    return Markup("".join(pieces))


# --------------------------------------------------------------------------
# 对外入口
# --------------------------------------------------------------------------
def search_products(
    query: str,
    *,
    user: dict,
    cat: str = "",
    status: str = "",
    low: str = "",
    price_min: float | None = None,
    price_max: float | None = None,
    in_stock: bool = False,
    limit: int = 20,
) -> tuple[list[dict], dict]:
    """返回 (结果列表, 元信息)。元信息里带降级提示、耗时、检索模式。"""
    started = time.perf_counter()
    raw_query = (query or "").strip()
    intent = extract_intent(raw_query)

    # 用户没在筛选框里填价格时，才采用语句里识别出的价格条件。
    eff_min = price_min if price_min is not None else intent["price_min"]
    eff_max = price_max if price_max is not None else intent["price_max"]
    eff_stock = in_stock or intent["in_stock"]

    search_text = normalize_query(intent["cleaned"] or raw_query)
    include_cost = user.get("role") in ("admin", "operator")
    meta: dict[str, Any] = {
        "mode": "structured",
        "warning": None,
        "elapsed_ms": 0,
        "filtered": 0,
        "intent": intent,
        "effective": {"price_min": eff_min, "price_max": eff_max, "in_stock": eff_stock},
    }

    def run(
        text: str,
        cat_: str,
        min_: float | None,
        max_: float | None,
        stock_: bool,
    ) -> list[dict]:
        where, args = build_where(
            user=user, cat=cat_, status=status, low=low,
            price_min=min_, price_max=max_, in_stock=stock_,
        )

        if not text:
            sql = f"""
                SELECT p.product_id
                FROM product p
                WHERE {' AND '.join(where) if where else '1=1'}
                ORDER BY p.product_id
                LIMIT {int(limit)}
            """
            ids = [int(r["product_id"]) for r in db.query_all(sql, args)]
            rows_map = _fetch_rows(ids, include_cost)
            # 无关键词时走结构化列表，这里补齐模板需要的字段，
            # 否则 search.html 访问 r.score / r.name_html 会抛 UndefinedError。
            structured: list[dict] = []
            for pid in ids:
                row = rows_map.get(pid)
                if not row:
                    continue
                row["score"] = 0.0
                row["semantic_score"] = None
                row["lexical_score"] = 0.0
                row["match_type"] = "structured"
                row["name_html"] = highlight(row.get("name", ""), [])
                structured.append(row)
            return structured

        tokens = tokenize_query(text)

        # ---- 向量召回 ----
        vector_hits: dict[int, float] = {}
        try:
            for pid, dist in _vector_rank(text, where, args, max(limit * 4, 40)):
                vector_hits[pid] = max(0.0, min(1.0, 1.0 - dist))
            meta["mode"] = "hybrid"
        except EmbeddingError as exc:
            meta["mode"] = "keyword"
            meta["warning"] = f"向量服务不可用，已自动降级为关键词检索：{exc}"
        except Exception as exc:  # noqa: BLE001
            meta["mode"] = "keyword"
            meta["warning"] = f"向量检索失败，已自动降级为关键词检索：{exc}"

        # ---- 关键词召回 ----
        try:
            keyword_ids = _keyword_rank(tokens, where, args, max(limit * 4, 40))
        except Exception as exc:  # noqa: BLE001
            keyword_ids = []
            if not vector_hits:
                meta["warning"] = f"检索失败：{exc}"

        candidate_ids = list(dict.fromkeys(list(vector_hits.keys()) + keyword_ids))
        rows_map = _fetch_rows(candidate_ids, include_cost)

        results: list[dict] = []
        for pid in candidate_ids:
            row = rows_map.get(pid)
            if not row:
                continue

            lexical = lexical_score(row, tokens, text)
            semantic = vector_hits.get(pid)
            if semantic is not None:
                score = 0.65 * semantic + 0.35 * lexical
                match_type = "hybrid" if lexical >= 0.25 else "semantic"
            else:
                score = 0.9 * lexical
                match_type = "keyword"

            row["semantic_score"] = semantic
            row["lexical_score"] = round(lexical, 3)
            row["score"] = round(min(1.0, score), 4)
            row["match_type"] = match_type
            row["name_html"] = highlight(row.get("name", ""), tokens)
            results.append(row)

        # 过滤弱相关：短文本商品库的余弦相似度普遍偏高，绝对值不可靠，
        # 因此用“相对最高语义分 - 窗口”+ 绝对下限双重判断；
        # 关键词真正命中的（lexical 高）即使语义分一般也保留。
        before = len(results)
        if results:
            top_sem = max((r["semantic_score"] or 0.0) for r in results)
            floor = max(config.SEARCH_SEM_FLOOR, top_sem - config.SEARCH_SEM_WINDOW)
            results = [
                r
                for r in results
                if (r["semantic_score"] is not None and r["semantic_score"] >= floor)
                or r["lexical_score"] >= config.SEARCH_LEX_FLOOR
            ]
        meta["filtered"] = before - len(results)

        results.sort(
            key=lambda r: (
                r["score"],
                r.get("qty") or 0,
                -int(r["product_id"]),
            ),
            reverse=True,
        )
        return results[:limit]

    rows = run(search_text, cat, eff_min, eff_max, eff_stock)

    # 空结果时放宽条件再试一次，并明确告诉用户放宽了什么，而不是只显示"无结果"。
    if not rows and (search_text or cat or eff_min is not None or eff_max is not None or eff_stock):
        relaxed = run(search_text, "", None, None, False)
        if relaxed:
            meta["warning"] = "当前价格/库存/分类条件下没有匹配商品，已自动放宽这些筛选条件。"
            rows = relaxed

    # 匹配说明
    for row in rows:
        semantic = row.get("semantic_score")
        st = row.get("match_type")
        if st == "hybrid":
            row["match_reason"] = "语义与关键词双重命中"
        elif st == "semantic":
            row["match_reason"] = f"语义相似度 {semantic:.2f}" if semantic else "语义相关"
        else:
            row["match_reason"] = "名称/简介关键词命中"

        qty = row.get("qty") or 0
        safety = row.get("safety_stock") or 0
        if qty <= 0:
            row["stock_label"] = "无货"
        elif qty <= safety:
            row["stock_label"] = "库存紧张"
        else:
            row["stock_label"] = "现货"

    meta["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
    meta["tokens"] = tokenize_query(search_text)
    meta["search_text"] = search_text
    return rows, meta


def similar_products(product_id: int, *, user: dict, limit: int = 4) -> list[dict]:
    """详情页"相似商品"：用本商品已存向量找邻居，结果仍回表取业务字段。"""
    row = db.query_one(
        "SELECT name, brand, spec, intro, sku, embedding FROM product WHERE product_id = %s",
        (product_id,),
    )
    if not row:
        return []

    literal = _as_vector_literal(row.get("embedding"))
    if not literal:
        # 历史数据没向量时按文本现算，算不出就静默跳过，不影响详情页。
        try:
            literal = vector_to_literal(embed_one(row.get("name") or ""))
        except Exception:  # noqa: BLE001
            return []

    where = ["p.product_id <> %s", "p.embedding IS NOT NULL"]
    args: list[Any] = [product_id]
    if user.get("role") != "admin":
        where.append("p.status = 'on'")

    sql = f"""
        SELECT p.product_id
        FROM product p
        WHERE {' AND '.join(where)}
        ORDER BY cosine_distance(p.embedding, %s) APPROXIMATE
        LIMIT {int(limit)}
    """
    try:
        ids = [int(r["product_id"]) for r in db.query_all(sql, args + [literal])]
    except Exception:  # noqa: BLE001
        return []

    rows_map = _fetch_rows(ids, user.get("role") in ("admin", "operator"))
    return [rows_map[i] for i in ids if i in rows_map]


def _as_vector_literal(value: Any) -> str | None:
    """把数据库读出来的向量列转成 SQL 字面量；驱动返回类型不稳定，做多重兜底。"""
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return vector_to_literal([float(x) for x in value])
    if isinstance(value, (bytes, bytearray)):
        try:
            value = value.decode("utf-8")
        except UnicodeDecodeError:
            return None
    text = str(value).strip()
    if text.startswith("[") and text.endswith("]") and re.fullmatch(r"[\[\]\d\.,\-\seE+]+", text):
        return text
    return None
