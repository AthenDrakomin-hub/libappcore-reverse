#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/test_admin_api_parity.py — 146 端点覆盖对拍测试

做法：
  1. 用临时 SQLite 建库 + seed（admin/admin123）
  2. 用 Flask test_client 遍历 spec.ENDPOINTS 的 146 条（method + path）
  3. 判定：状态码不为 501（=未实现 stub）、不为 5xx（=handler 崩）。
     400/401/403/404 都算通过 —— 说明路由已注册并由 handler 接管。
  4. 另外验证：无 token 访问 admin 路由 → 401；login → 200 + token；
     /api/_meta/health → covered=146 missing=0

运行：
  python3 tests/test_admin_api_parity.py
  python3 -m pytest tests/test_admin_api_parity.py -q
"""
import os
import sys
import json
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from mirage.app import create_app          # noqa: E402
from mirage import spec, db as mdb         # noqa: E402


SAMPLE_TABLE = {
    "customers": "customers",
    "agents": "agents",
    "apps": "apps",
    "distribution-domains": "distribution_domains",
    "audit-logs": "audit_logs",
    "app-reviews": "app_reviews",
    "ios-enterprise-certificates": "ios_enterprise_certificates",
    "ios-signing": "ios_signing_managed_certificates",
    "mdm": "mdm_push_certificates",
    "telegram-broadcasts": "telegram_broadcasts",
    "zsign-logs": "zsign_logs",
    "certificate-check-logs": "certificate_check_logs",
    "testflight": "testflight_accounts",
    "admin-users": "admin_users",
    "ios-lock": "ios_lock_activations",
    "admin-dashboard": "apps",
    "admin": "apps",
}


def _sample_id(path):
    first = path.strip("/").split("/")[0]
    tbl = SAMPLE_TABLE.get(first)
    if not tbl:
        return "no-such-id"
    rows, _ = mdb.list_rows(tbl, limit=1)
    return rows[0]["id"] if rows else "no-such-id"


def build_app(tmpdb):
    mdb.DB_PATH = tmpdb
    app = create_app(db_path=tmpdb, with_seed=True)
    return app


def login(client, username, password):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, (r.status_code, r.data[:300])
    return r.get_json()["accessToken"]


def test_parity():
    tmp = tempfile.mktemp(suffix=".db", prefix="mirage_test_")
    app = build_app(tmp)
    c = app.test_client()
    token = login(c, "admin", "admin123")
    auth = {"Authorization": f"Bearer {token}"}

    assert app.MISSING_COUNT == 0, f"有 {app.MISSING_COUNT} 个端点没 handler"
    assert app.COVERED_COUNT == spec.TOTAL == 146

    # 公开分发面（对标被测站实测）
    r = c.get("/api/distribution/apps/gtgj")
    assert r.status_code == 200, r.status_code
    j = r.get_json()
    assert j["app"]["slug"] == "gtgj" and j["distribution"]["domain"] == "luilpw.cn", j

    r = c.post("/api/distribution/apps/gtgj/download", json={"deviceType": "ios"})
    assert r.status_code == 201 and r.get_json()["action"] == "ios_enterprise_manifest", r.data

    r = c.post("/api/distribution/apps/gtgj/download", json={"deviceType": "android"})
    assert r.status_code == 400 and r.get_json()["errorCode"] == "DL-ANDROID-001", r.data

    r = c.get("/api/distribution/apps/nosuch")
    assert r.status_code == 404
    assert r.get_json()["errorCode"] == "DL-APP-001"



    results = []
    fails = []
    for ep in spec.ENDPOINTS:
        path = ep["path"]
        if "{id}" in path:
            path = path.replace("{id}", _sample_id(path))
        url = "/api" + path
        if ep.get("query"):
            url += "?" + ep["query"]
        method = ep["method"]
        body = {}
        # 给写操作一个最小合法 body，尽量走到业务逻辑而不是 400
        for f in ep.get("fields") or []:
            if f in ("null",):
                continue
            if "amount" in f or "Price" in f or "Order" in f or "order" in f:
                body[f] = 100
            elif f in ("enabled", "isActive", "icpConfirmed", "requiredOverride", "override"):
                body[f] = True
            elif f == "ids":
                body[f] = [_sample_id(path)]
            elif f == "decision":
                body[f] = "APPROVED"
            else:
                body[f] = "test"
        kwargs = {"headers": auth}
        if method in ("POST", "PATCH", "PUT", "DELETE"):
            kwargs["json"] = body

        r = c.open(url, method=method, **kwargs)
        st = r.status_code
        results.append((method, path, st))
        if st == 501 or st >= 500:
            fails.append((method, path, st, r.data[:200]))

    print("\n===== 146 端点覆盖对拍 =====")
    by_status = {}
    for m, p, st in results:
        by_status[st] = by_status.get(st, 0) + 1
    print("状态码分布:", dict(sorted(by_status.items())))
    print(f"通过 {len(results) - len(fails)}/{len(results)}")
    if fails:
        print("失败项:")
        for f in fails:
            print(" ", f)

    # 负向：无 token 访问 admin 路由应 401
    r = c.get("/api/customers")
    assert r.status_code == 401, r.status_code
    # 登录态：/api/_meta/health
    r = c.get("/api/_meta/health", headers=auth)
    assert r.status_code == 200
    h = r.get_json()
    assert h["covered"] == 146 and h["missing"] == 0, h

    # 错误体结构对齐（message/error/statusCode/errorCode）
    r = c.get("/api/customers/does-not-exist", headers=auth)
    assert r.status_code == 404 and set(r.get_json().keys()) >= {"message", "error", "statusCode"}

    assert not fails, fails
    return len(results)


if __name__ == "__main__":
    n = test_parity()
    print(f"\n[OK] 全量对拍通过：{n}/146 端点已注册并由 handler 接管")
