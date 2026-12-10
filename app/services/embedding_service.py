"""文本向量化服务。

课程验收时建议使用真实中文 Embedding（DashScope / SiliconFlow / 本地 bge-m3）。
如果暂时没有 API Key 或服务器不能下载模型，可使用 local_hash 离线兜底：
它能让“向量列、Top-K、混合检索、同步脚本”整条链路跑通，但本质是词项哈希，
不能替代真实语义模型，报告中必须如实说明。
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import urllib.error
import urllib.request
from typing import Iterable

from .. import config

_model_lock = threading.Lock()
_local_model = None


class EmbeddingError(RuntimeError):
    """向量化失败。调用方可以选择降级到关键词检索，而不是让商品保存失败。"""


def _tokenize(text: str) -> list[str]:
    """提取英文/数字词、中文单字和相邻中文二元组。"""
    text = (text or "").lower()
    tokens = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", text)

    # 上面的正则会把连续中文拆成单字，这里再补二元组，
    # 让“宿舍台灯”“便携台灯”等共享局部词项。
    cjk = [ch for ch in tokens if re.fullmatch(r"[\u4e00-\u9fff]", ch)]
    tokens.extend(f"{cjk[i]}{cjk[i + 1]}" for i in range(len(cjk) - 1))
    return tokens


def _hash_vector(text: str, dim: int) -> list[float]:
    """确定性特征哈希向量。相同文本永远得到相同向量，不需要联网。"""
    vec = [0.0] * dim
    for token in _tokenize(text):
        digest = hashlib.md5(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "little") % dim
        # 用另一段哈希决定正负号，降低哈希碰撞造成的同向偏差。
        sign = 1.0 if digest[4] & 1 else -1.0
        vec[index] += sign

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


def _embed_openai_compatible(texts: list[str]) -> list[list[float]]:
    if not config.EMBEDDING_API_KEY:
        raise EmbeddingError("未配置 EMBEDDING_API_KEY，无法调用在线 Embedding 接口")

    payload: dict = {
        "model": config.EMBEDDING_MODEL,
        "input": texts,
    }
    if config.EMBEDDING_SEND_DIMENSIONS:
        payload["dimensions"] = config.EMBEDDING_DIM

    url = f"{config.EMBEDDING_BASE_URL}/embeddings"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.EMBEDDING_API_KEY}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=config.EMBEDDING_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:500]
        raise EmbeddingError(f"Embedding 接口返回 {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise EmbeddingError(f"无法连接 Embedding 接口：{exc.reason}") from exc
    except (json.JSONDecodeError, OSError) as exc:
        raise EmbeddingError(f"Embedding 响应解析失败：{exc}") from exc

    items = data.get("data")
    if not isinstance(items, list) or len(items) != len(texts):
        raise EmbeddingError("Embedding 接口返回的数据条数与请求不一致")

    ordered = sorted(items, key=lambda x: x.get("index", 0))
    vectors: list[list[float]] = []
    for item in ordered:
        vector = item.get("embedding")
        if not isinstance(vector, list) or not vector:
            raise EmbeddingError("Embedding 接口返回中缺少 embedding 数组")
        if len(vector) != config.EMBEDDING_DIM:
            raise EmbeddingError(
                f"向量维度为 {len(vector)}，但 EMBEDDING_DIM={config.EMBEDDING_DIM}；"
                "请同步修改数据库 VECTOR 维度和环境变量"
            )
        vectors.append([float(x) for x in vector])
    return vectors


def _embed_sentence_transformers(texts: list[str]) -> list[list[float]]:
    global _local_model
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise EmbeddingError(
            "使用 sentence_transformers 前请先安装：pip install sentence-transformers"
        ) from exc

    with _model_lock:
        if _local_model is None:
            _local_model = SentenceTransformer(config.EMBEDDING_MODEL)

    vectors = _local_model.encode(
        texts, normalize_embeddings=True, convert_to_numpy=True
    )
    result = vectors.tolist()
    if result and len(result[0]) != config.EMBEDDING_DIM:
        raise EmbeddingError(
            f"模型输出维度 {len(result[0])} 与 EMBEDDING_DIM={config.EMBEDDING_DIM} 不一致"
        )
    return result


def embed_texts(texts: Iterable[str]) -> list[list[float]]:
    """批量生成向量。空文本会得到零向量，避免模型接口因空字符串报错。"""
    text_list = [str(t or "") for t in texts]
    if not text_list:
        return []

    provider = config.EMBEDDING_PROVIDER
    if provider == "local_hash":
        return [_hash_vector(t, config.EMBEDDING_DIM) for t in text_list]
    if provider in ("openai", "openai_compatible", "dashscope"):
        return _embed_openai_compatible(text_list)
    if provider in ("sentence_transformers", "local_model"):
        return _embed_sentence_transformers(text_list)

    raise EmbeddingError(f"不支持的 EMBEDDING_PROVIDER：{provider}")


def embed_one(text: str) -> list[float]:
    return embed_texts([text])[0]


def vector_to_literal(vector: list[float]) -> str:
    """把 Python 向量转成 SeekDB 可接受的 '[0.1,0.2]' 字面量。"""
    return "[" + ",".join(f"{x:.8f}" for x in vector) + "]"
