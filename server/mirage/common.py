#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirage/common.py — 对标被测服务端 NestJS 风格的公共层

统一要素（从实测响应头/响应体反推）：
  - 响应头：x-request-id（UUIDv4）、etag: W/"<sha1-16>"、cache-control: private, no-store
  - 错误体：{"message": "...", "error": "Bad Request", "statusCode": 400, "errorCode": "DL-ANDROID-001"}
  - 成功体：业务字段直接平铺（无 data 包装），列表为数组或 {items,total}
  - CORS：access-control-allow-origin: *

鉴权：Authorization: Bearer <JWT HS256>，payload 与前端 localStorage key 对齐：
  quanneng_access_token / quanteng_user / dihao_access_token / dihao_user /
  quanneng_impersonation_token / quanneng_impersonation_user
"""

import os
import time
import json
import uuid
import hmac
import hashlib
import base64
from functools import wraps

from flask import request, jsonify, g, make_response

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
JWT_SECRET = os.environ.get("MIRAGE_JWT_SECRET", "mirage_jwt_secret_2026_change_me")
JWT_EXPIRE = int(os.environ.get("MIRAGE_JWT_EXPIRE", "86400"))

# 被测站错误码表（从 200/400/403/404 实测响应里抓到的原文，其它为对拍补全）
ERROR_CODES = {
    "DL-APP-001": "Published app not found",
    "DL-ANDROID-001": "Android APK channel is disabled",
    "DL-LINK-001": "Download link is invalid or expired",
    "AUTH-001": "Unauthorized",
    "AUTH-002": "Invalid credentials",
    "AUTH-003": "Account disabled",
    "AUTH-004": "Login locked",
    "AUTH-005": "Captcha required",
    "AUTH-006": "Impersonation code expired",
    "VAL-001": "Validation failed",
    "NF-001": "Not Found",
    "CONF-001": "Conflict",
    "BIZ-001": "Business rule violated",
}

STATUS_TEXT = {
    200: "OK",
    201: "Created",
    204: "No Content",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    409: "Conflict",
    422: "Unprocessable Entity",
    429: "Too Many Requests",
    500: "Internal Server Error",
}


# ---------------------------------------------------------------------------
# 统一响应
# ---------------------------------------------------------------------------
def ok(payload=None, status=200, headers=None):
    """成功响应：业务字段平铺，不加 data 包装（与被测站 /api/distribution/apps/gtgj 一致）"""
    if status == 204:
        resp = make_response("", 204)
    elif payload is None:
        resp = make_response(jsonify({}), status)
    else:
        resp = make_response(json.dumps(payload, ensure_ascii=False), status)
        resp.headers["Content-Type"] = "application/json; charset=utf-8"
    if headers:
        for k, v in headers.items():
            resp.headers[k] = v
    return resp


def fail(message, status=400, error_code=None, extra=None):
    body = {
        "message": message,
        "error": STATUS_TEXT.get(status, "Error"),
        "statusCode": status,
    }
    if error_code:
        body["errorCode"] = error_code
    if extra:
        body.update(extra)
    return make_response(json.dumps(body, ensure_ascii=False), status), status


def err(message, status=400, error_code=None, extra=None):
    """直接返回 flask Response（错误体）"""
    body = {
        "message": message,
        "error": STATUS_TEXT.get(status, "Error"),
        "statusCode": status,
    }
    if error_code:
        body["errorCode"] = error_code
    if extra:
        body.update(extra)
    resp = make_response(json.dumps(body, ensure_ascii=False), status)
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    return resp


# ---------------------------------------------------------------------------
# JWT（HS256，纯标准库）
# ---------------------------------------------------------------------------
def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    pad = 4 - len(s) % 4
    if pad != 4:
        s += "=" * pad
    return base64.urlsafe_b64decode(s)


def create_token(user_id, username, role, customer_id=None, agent_id=None,
                 impersonated_by=None, expire=None):
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "customerId": customer_id,
        "agentId": agent_id,
        "impersonatedBy": impersonated_by,
        "iat": now,
        "exp": now + (expire or JWT_EXPIRE),
    }
    h = _b64e(json.dumps(header, separators=(",", ":")).encode())
    p = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64e(hmac.new(JWT_SECRET.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{sig}"


def decode_token(token: str):
    try:
        h, p, s = token.split(".")
    except ValueError:
        return None
    expect = _b64e(hmac.new(JWT_SECRET.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(expect, s):
        return None
    try:
        payload = json.loads(_b64d(p))
    except Exception:
        return None
    if payload.get("exp", 0) < int(time.time()):
        return None
    return payload


def current_user():
    """从请求头取 Bearer token，返回 payload dict 或 None"""
    auth = request.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    return decode_token(auth[7:].strip())


ROLE_ALIASES = {
    "admin": {"admin", "superadmin", "staff"},
    "agent": {"agent"},
    "customer": {"customer", "user"},
    "any": None,
    "public": None,
}


def require(roles):
    """路由权限装饰器。

    roles 允许: 'public' | 'any' | 'admin' | 'agent' | 'customer' | 列表
    - public: 不校验
    - any:    必须登录，不限角色
    - admin:  admin 角色；但 agent/customer 访问自身 /me 路由走 handler 内再判
    """
    if isinstance(roles, str):
        roles = [roles]

    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if "public" in roles:
                return fn(*a, **kw)
            user = current_user()
            if not user:
                return err("Unauthorized", 401, "AUTH-001")
            if "any" in roles:
                g.user = user
                return fn(*a, **kw)
            allowed = set()
            for r in roles:
                allowed |= ROLE_ALIASES.get(r, {r})
            if user.get("role") not in allowed:
                return err("Forbidden resource", 403, "AUTH-001")
            g.user = user
            return fn(*a, **kw)

        return wrapper

    return deco


# ---------------------------------------------------------------------------
# 请求解析 / 分页 / 过滤
# ---------------------------------------------------------------------------
def body_json():
    if request.is_json:
        return request.get_json(silent=True) or {}
    raw = request.get_data(as_text=True) or ""
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {}


def qs_int(name, default=None):
    v = request.args.get(name)
    if v is None or v == "":
        return default
    try:
        return int(v)
    except ValueError:
        return default


def qs_bool(name, default=None):
    v = request.args.get(name)
    if v is None:
        return default
    return v.lower() in ("1", "true", "yes", "on")


def pagination(default_limit=20, max_limit=200):
    page = qs_int("page", 1) or 1
    limit = qs_int("limit", default_limit) or default_limit
    limit = max(1, min(limit, max_limit))
    return page, limit


# ---------------------------------------------------------------------------
# 请求上下文中间件（x-request-id / etag / 安全头 / CORS）
# ---------------------------------------------------------------------------
def install_middleware(app):
    @app.before_request
    def _ctx():
        g.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

    @app.after_request
    def _headers(resp):
        rid = getattr(g, "request_id", None) or str(uuid.uuid4())
        resp.headers["X-Request-ID"] = rid
        resp.headers["Cache-Control"] = "private, no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Request-ID"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PATCH,PUT,DELETE,OPTIONS"
        resp.headers["Access-Control-Expose-Headers"] = "X-Request-ID"
        if request.method == "GET" and resp.status_code == 200 and resp.data:
            etag = hashlib.sha1(resp.data).hexdigest()[:16]
            resp.headers["ETag"] = f'W/"{etag}"'
        return resp

    @app.route("/api/<path:any>", methods=["OPTIONS"])
    def _options(any):
        return make_response("", 204)


# ---------------------------------------------------------------------------
# 造数据辅助（cuid 风格 id）
# ---------------------------------------------------------------------------
_CUID_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"


def cuid(prefix="c"):
    """近似 Prisma cuid：c + 24 位（时间戳基数 + 随机）"""
    ts = int(time.time() * 1000)
    base = ""
    n = ts
    while n and len(base) < 8:
        base = _CUID_ALPHABET[n % 36] + base
        n //= 36
    rnd = "".join(_CUID_ALPHABET[int(uuid.uuid4().int >> i & 0xFF) % 36] for i in range(17))
    return prefix + base + rnd


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + ".000Z"
