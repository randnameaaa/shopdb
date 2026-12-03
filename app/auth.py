"""登录、会话与角色校验。

角色：
- admin     管理员：商品、供应商、出入库、全部只读
- operator  仓库操作员：出入库、库存查看；不能改商品与价格
- viewer    查询用户：只看商品与库存，看不到成本、看不到单据
"""

from __future__ import annotations

import hashlib
import hmac
import os

from fastapi import HTTPException, Request

from . import db

ITERATIONS = 120_000
ROLE_NAMES = {"admin": "管理员", "operator": "仓库操作员", "viewer": "查询用户"}


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except Exception:  # noqa: BLE001
        return False


def authenticate(username: str, password: str):
    user = db.query_one(
        "SELECT user_id, username, password_hash, real_name, role, status "
        "FROM users WHERE username = %s",
        (username,),
    )
    if not user or user["status"] != "active":
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "real_name": user["real_name"],
        "role": user["role"],
        "role_name": ROLE_NAMES.get(user["role"], user["role"]),
    }


def current_user(request: Request):
    return request.session.get("user")


def require(*roles: str):
    """依赖：未登录跳登录页，无权限返回 403。"""

    def dep(request: Request):
        user = current_user(request)
        if not user:
            raise HTTPException(
                status_code=303,
                headers={"Location": f"/login?next={request.url.path}"},
                detail="login required",
            )
        if roles and user["role"] not in roles:
            raise HTTPException(status_code=403, detail="没有权限执行该操作")
        return user

    return dep
