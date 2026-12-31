#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirage/registry.py — 把 spec.ENDPOINTS（146 条 / 22 模块）全部注册成 Flask 路由

职责：
  1. 路径规范化：{id} → <item_id>，统一挂 /api 前缀
  2. 鉴权：按 spec 的 role 字段（public / any / admin / agent / customer）
  3. handler 查找：special.SPECIAL[(METHOD, path)]，缺哪个由 verify_coverage() 报出
"""

import re
from functools import wraps

from flask import request, g

from . import spec, special
from .common import current_user, err

ROLE_ORDER = {"public": 0, "any": 1, "customer": 2, "agent": 2, "admin": 3}


def _flask_path(p: str) -> str:
    return p.replace("{id}", "<item_id>")


def _endpoint_name(ep) -> str:
    raw = f"{ep['module']}.{ep['method']}.{ep['path']}"
    return re.sub(r"[^a-zA-Z0-9_.]+", "_", raw)


def _role_ok(role: str, user) -> bool:
    if role == "public":
        return True
    if not user:
        return False
    if role == "any":
        return True
    if role == "admin":
        return user.get("role") == "admin"
    if role == "agent":
        return user.get("role") in ("agent", "admin")
    if role == "customer":
        return user.get("role") in ("customer", "admin")
    return False


def make_view(ep, fn):
    role = ep["role"]

    @wraps(fn)
    def view(item_id=None, **kw):
        user = current_user()
        if not _role_ok(role, user):
            if not user:
                return err("Unauthorized", 401, "AUTH-001")
            return err("Forbidden resource", 403, "AUTH-001")
        g.user = user or {}
        if item_id is not None:
            return fn(item_id=item_id)
        return fn()

    view.__name__ = _endpoint_name(ep)
    return view


def verify_coverage():
    """返回 (covered, missing)：missing 是还没有 handler 的端点列表"""
    covered, missing = [], []
    for ep in spec.ENDPOINTS:
        key = (ep["method"], ep["path"])
        if key in special.SPECIAL:
            covered.append(ep)
        else:
            missing.append(ep)
    return covered, missing


def register(app):
    covered, missing = verify_coverage()
    seen = set()
    for ep in covered:
        path = _flask_path(ep["path"])
        name = _endpoint_name(ep)
        if name in seen:
            name = name + "_dup"
        seen.add(name)
        fn = special.SPECIAL[(ep["method"], ep["path"])]
        app.add_url_rule(
            "/api" + path,
            endpoint=name,
            view_func=make_view(ep, fn),
            methods=[ep["method"]],
            strict_slashes=False,
        )
    # 兜底：没有 handler 的端点不要静默吞掉 → 注册成 501（并写入 app.UNCOVERED）
    app.UNCOVERED = missing
    for ep in missing:
        path = _flask_path(ep["path"])
        name = _endpoint_name(ep) + "_stub"

        def _stub(item_id=None, _ep=ep):
            return err(f"handler not implemented: {_ep['method']} /api{_ep['path']}", 501)

        app.add_url_rule("/api" + path, endpoint=name, view_func=_stub,
                         methods=[ep["method"]], strict_slashes=False)
    return len(covered), len(missing)
