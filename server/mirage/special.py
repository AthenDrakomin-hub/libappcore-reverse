#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirage/special.py — 146 端点里需要业务逻辑（非纯 CRUD）的 handler

每个 handler 签名统一为 fn(item_id=None) 或 fn()，返回 flask Response。
已登记的键是 (METHOD, 规范化 path)，path 里的 {id} 段就是 Flask 的 item_id。
"""

import time
import json
import hashlib
import uuid

from flask import request, g

from . import db
from .common import (
    ok, err, body_json, qs_int, qs_bool, pagination, create_token, current_user,
    now_iso, cuid,
)

SPECIAL = {}


def special(method, path):
    def deco(fn):
        SPECIAL[(method, path)] = fn
        return fn
    return deco


# ---------------------------------------------------------------------------
# 辅助
# ---------------------------------------------------------------------------
def hash_pw(pw: str) -> str:
    return hashlib.sha256(("mirage:" + pw).encode()).hexdigest()


def _me():
    return getattr(g, "user", None) or current_user() or {}


def _audit(action, target="", detail="", user=None):
    u = user or _me()
    db.insert_row("audit_logs", {
        "userId": u.get("sub") or u.get("userId") or "",
        "userName": u.get("username", ""),
        "action": action,
        "target": target,
        "detail": detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False),
        "ip": request.remote_addr or "",
        "createdAt": now_iso(),
    })


def _page(items):
    page, limit = pagination()
    return {"items": items, "total": len(items), "page": page, "limit": limit}


def _list(table, filters=None):
    page, limit = pagination()
    rows, total = db.list_rows(table, filters or {}, limit=limit, offset=(page - 1) * limit)
    return ok({"items": rows, "total": total, "page": page, "limit": limit})


def _not_found(what="Record"):
    return err(f"{what} not found", 404, "NF-001")


# ===========================================================================
# auth (14)
# ===========================================================================
@special("GET", "/auth/login-host-status")
def auth_login_host_status():
    return ok({"ok": True, "host": request.host, "locked": False})


@special("GET", "/auth/login-challenge")
def auth_login_challenge():
    s = db.get_row_by("platform_settings", "key", "login.captcha") or {}
    val = {}
    try:
        val = json.loads(s.get("value") or "{}")
    except Exception:
        val = {}
    return ok({"enabled": bool(val.get("enabled", False)),
               "siteKey": val.get("siteKey"),
               "provider": val.get("provider", "turnstile"),
               "turnstileSiteKey": val.get("siteKey")})


@special("POST", "/auth/login")
def auth_login():
    b = body_json()
    username = (b.get("username") or b.get("loginId") or "").strip()
    password = b.get("password") or ""
    if not username or not password:
        return err("用户名或密码不能为空", 400, "VAL-001")
    # 1) 管理员
    row = db.get_row_by("admin_users", "username", username)
    role = "admin"
    if not row:
        row = db.get_row_by("agents", "loginId", username)
        role = "agent"
    if not row:
        row = db.get_row_by("customers", "loginId", username)
        role = "customer"
    if not row or row.get("passwordHash") != hash_pw(password):
        # 记登录失败
        db.insert_row("login_locks", {"username": username, "ip": request.remote_addr or "",
                                      "failedCount": 1, "createdAt": now_iso()})
        return err("用户名或密码错误", 401, "AUTH-002")
    if row.get("isActive") in (0, False) or row.get("enabled") in (0, False):
        return err("账号已被禁用", 403, "AUTH-003")
    sid = cuid("s")
    db.insert_row("sessions", {"id": sid, "userId": row["id"], "username": username, "role": role,
                               "ip": request.remote_addr or "",
                               "userAgent": request.headers.get("User-Agent", ""),
                               "createdAt": now_iso()})
    token = create_token(
        user_id=row["id"], username=username, role=role,
        customer_id=row["id"] if role == "customer" else None,
        agent_id=row["id"] if role == "agent" else None,
    )
    _audit("auth.login", username, {"role": role})
    return ok({
        "accessToken": token, "token": token, "expiresIn": 86400,
        "user": {"id": row["id"], "username": username, "role": role,
                 "userName": row.get("userName") or row.get("name") or username},
    })


@special("POST", "/auth/logout-others")
def auth_logout_others():
    u = _me()
    conn = db.get_db()
    conn.execute('UPDATE sessions SET "revokedAt" = ? WHERE userId = ? AND id != ?',
                 (now_iso(), u.get("sub"), u.get("sid", "")))
    conn.commit()
    n = conn.total_changes
    conn.close()
    _audit("auth.logout-others", u.get("username", ""), {"revoked": n})
    return ok({"revoked": n})


@special("DELETE", "/auth/admin-sessions")
def auth_admin_sessions_delete():
    conn = db.get_db()
    conn.execute('UPDATE sessions SET "revokedAt" = ? WHERE role = \'admin\'', (now_iso(),))
    conn.commit()
    n = conn.total_changes
    conn.close()
    _audit("auth.admin-sessions.delete", "", {"revoked": n})
    return ok({"revoked": n})


@special("POST", "/auth/sessions")
def auth_sessions_create():
    b = body_json()
    u = _me()
    sid = cuid("s")
    row = db.insert_row("sessions", {
        "id": sid, "userId": u.get("sub", ""), "username": u.get("username", ""),
        "role": u.get("role", ""), "ip": request.remote_addr or "",
        "userAgent": b.get("userAgent") or request.headers.get("User-Agent", ""),
        "createdAt": now_iso(),
    })
    return ok(row, 201)


@special("POST", "/auth/sessions/revoke-user/{id}")
def auth_sessions_revoke_user(item_id=None):
    conn = db.get_db()
    conn.execute('UPDATE sessions SET "revokedAt" = ? WHERE userId = ?', (now_iso(), item_id))
    conn.commit()
    n = conn.total_changes
    conn.close()
    _audit("auth.sessions.revoke-user", item_id or "", {"revoked": n})
    return ok({"userId": item_id, "revoked": n})


@special("POST", "/auth/change-password")
def auth_change_password():
    b = body_json()
    u = _me()
    cur, nxt = b.get("currentPassword", ""), b.get("nextPassword", "")
    if not nxt or len(nxt) < 6:
        return err("新密码长度不足", 400, "VAL-001")
    for table, key in (("admin_users", "username"), ("agents", "loginId"), ("customers", "loginId")):
        row = db.get_row_by(table, key, u.get("username"))
        if row:
            if row.get("passwordHash") != hash_pw(cur):
                return err("当前密码不正确", 400, "AUTH-002")
            db.update_row(table, row["id"], {"passwordHash": hash_pw(nxt)})
            _audit("auth.change-password", u.get("username", ""), "")
            return ok({"ok": True})
    return err("用户不存在", 404, "NF-001")


@special("GET", "/auth/disabled-accounts")
def auth_disabled_accounts_list():
    return _list("disabled_accounts")


@special("POST", "/auth/disabled-accounts/{id}")
def auth_disabled_accounts_set(item_id=None):
    b = body_json()
    if b.get("disabled") is False:
        db.delete_row("disabled_accounts", item_id)
        return ok({"id": item_id, "disabled": False})
    row = db.get_row("disabled_accounts", item_id) or db.insert_row("disabled_accounts", {
        "id": item_id, "username": b.get("username", ""), "reason": b.get("reason", ""),
        "disabledBy": _me().get("username", ""), "createdAt": now_iso(),
    })
    return ok(row, 201)


@special("GET", "/auth/login-locks")
def auth_login_locks_list():
    return _list("login_locks")


@special("DELETE", "/auth/login-locks/{id}")
def auth_login_locks_delete(item_id=None):
    n = db.delete_row("login_locks", item_id)
    if not n:
        return _not_found("LoginLock")
    return ok({"id": item_id, "deleted": True})


@special("POST", "/auth/impersonation/customers/{id}")
def auth_impersonation_create(item_id=None):
    """为客户生成一次性 impersonation code（前端用 302 到 /customer/impersonate?code=）"""
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    code = uuid.uuid4().hex[:24]
    row = db.insert_row("impersonation_codes", {
        "code": code, "customerId": item_id, "createdBy": _me().get("username", ""),
        "expiresAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + 300)),
        "used": 0, "createdAt": now_iso(),
    })
    _audit("auth.impersonation.create", item_id, {"code": code})
    return ok({"code": code, "customerId": item_id, "expiresIn": 300})


@special("POST", "/auth/impersonation/exchange")
def auth_impersonation_exchange():
    b = body_json()
    code = b.get("code", "")
    row = db.get_row_by("impersonation_codes", "code", code)
    if not row or row.get("used"):
        return err("Impersonation code 无效或已过期", 400, "AUTH-006")
    c = db.get_row("customers", row["customerId"])
    if not c:
        return _not_found("Customer")
    db.update_row("impersonation_codes", row["id"], {"used": 1})
    token = create_token(user_id=c["id"], username=c.get("loginId", ""), role="customer",
                         customer_id=c["id"], impersonated_by=_me().get("username"))
    _audit("auth.impersonation.exchange", c["id"], "")
    return ok({"accessToken": token, "token": token,
               "impersonationToken": token,
               "user": {"id": c["id"], "username": c.get("loginId", ""), "role": "customer"}})


# ===========================================================================
# admin-dashboard (6)
# ===========================================================================
@special("POST", "/admin-dashboard/overview")
def admin_dashboard_overview():
    b = body_json()
    return ok({
        "customers": db.count_rows("customers"),
        "agents": db.count_rows("agents"),
        "apps": db.count_rows("apps"),
        "activeApps": db.count_rows("apps", {"isActive": True}),
        "domains": db.count_rows("distribution_domains"),
        "pendingReviews": db.count_rows("app_reviews", {"status": "PENDING"}),
        "zsignLogs": db.count_rows("zsign_logs"),
        "range": b.get("range") or "7d",
        "generatedAt": now_iso(),
    })


@special("GET", "/admin-dashboard/distribution-diagnostics/")
def admin_dashboard_distribution_diagnostics():
    domains = db.list_rows("distribution_domains", limit=200)[0]
    out = []
    for d in domains:
        probes = db.list_rows("distribution_probe_events", {"host": d["host"]}, limit=50)[0]
        ok_cnt = sum(1 for p in probes if p.get("ok"))
        out.append({
            "host": d["host"], "enabled": d.get("enabled"),
            "samples": len(probes),
            "successRate": round(ok_cnt / len(probes), 4) if probes else None,
            "lastProbeAt": probes[0]["createdAt"] if probes else None,
        })
    return ok({"domains": out, "generatedAt": now_iso()})


@special("GET", "/admin-dashboard/download-rankings")
def admin_dashboard_download_rankings():
    rows = db.list_rows("apps", limit=100)[0]
    rows.sort(key=lambda a: a.get("versionCode") or 0, reverse=True)
    return ok({"items": [{"id": a["id"], "name": a.get("name"), "slug": a.get("slug"),
                          "downloads": a.get("versionCode") or 0} for a in rows]})


@special("DELETE", "/admin-dashboard/inactive-apps")
def admin_dashboard_inactive_apps():
    days = qs_int("days", 30) or 30
    cutoff = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - days * 86400))
    conn = db.get_db()
    cur = conn.execute('DELETE FROM apps WHERE "updatedAt" < ? AND "isActive" = 0', (cutoff,))
    conn.commit()
    n = cur.rowcount
    conn.close()
    _audit("admin-dashboard.inactive-apps.delete", "", {"days": days, "deleted": n})
    return ok({"days": days, "deleted": n})


@special("POST", "/admin-dashboard/cleanup/")
def admin_dashboard_cleanup():
    b = body_json()
    # 清理：过期 impersonation code / 已吊销 session / 旧 probe 事件
    conn = db.get_db()
    cur = conn.execute("DELETE FROM impersonation_codes WHERE used = 1")
    n1 = cur.rowcount
    cur = conn.execute('DELETE FROM sessions WHERE "revokedAt" IS NOT NULL')
    n2 = cur.rowcount
    conn.commit()
    conn.close()
    _audit("admin-dashboard.cleanup", "", {"impersonation": n1, "sessions": n2, "body": b})
    return ok({"impersonationCodes": n1, "sessions": n2})


@special("POST", "/admin-dashboard/login-hosts/{id}")
def admin_dashboard_login_hosts_set(item_id=None):
    b = body_json()
    row = db.get_row("login_hosts", item_id)
    if row:
        row = db.update_row("login_hosts", item_id, {"status": b.get("status", row["status"])})
    else:
        row = db.insert_row("login_hosts", {"id": item_id, "host": b.get("host", ""),
                                            "status": b.get("status", "ACTIVE"),
                                            "note": b.get("note", ""), "createdAt": now_iso()})
    return ok(row)


# ===========================================================================
# agents (12) — me/* 与充值
# ===========================================================================
@special("GET", "/agents/me/app-minimum-permission")
def agents_me_app_min_permission():
    u = _me()
    a = db.get_row("agents", u.get("agentId") or u.get("sub")) or {}
    try:
        v = json.loads(a.get("appMinimumPermission") or "{}")
    except Exception:
        v = {}
    return ok({"permission": v, "agentId": a.get("id")})


@special("GET", "/agents/me/customer-list-context")
def agents_me_customer_list_context():
    u = _me()
    aid = u.get("agentId") or u.get("sub")
    rows = db.list_rows("customers", {"agentId": aid}, limit=200)[0]
    return ok({"agentId": aid, "customers": len(rows), "items": rows})


@special("GET", "/agents/me/customers/{id}")
def agents_me_customers_get(item_id=None):
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    return ok(c)


@special("PATCH", "/agents/me/customers/{id}")
def agents_me_customers_patch(item_id=None):
    b = body_json()
    allow = ("billingModel", "channel", "renewalCycle", "renewalPriceInCents", "rules")
    patch = {k: b[k] for k in allow if k in b}
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    row = db.update_row("customers", item_id, patch)
    _audit("agents.me.customers.patch", item_id, patch)
    return ok(row)


@special("POST", "/agents/me/customers/{id}")
def agents_me_customers_credit(item_id=None):
    """给代理名下客户充值（amountInCents）"""
    b = body_json()
    amount = int(b.get("amountInCents") or 0)
    if amount <= 0:
        return err("amountInCents 必须为正整数", 400, "VAL-001")
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    acc = db.get_row_by("billing_accounts", "customerId", item_id)
    if not acc:
        acc = db.insert_row("billing_accounts", {"customerId": item_id, "balanceInCents": 0,
                                                 "currency": "CNY", "updatedAt": now_iso()})
    db.update_row("billing_accounts", acc["id"], {"balanceInCents": (acc.get("balanceInCents") or 0) + amount})
    tx = db.insert_row("billing_transactions", {
        "accountId": acc["id"], "customerId": item_id, "amountInCents": amount,
        "type": "AGENT_RECHARGE", "requestId": b.get("requestId", ""),
        "note": b.get("note", ""), "createdAt": now_iso()})
    _audit("agents.me.customers.credit", item_id, {"amountInCents": amount})
    return ok({"customerId": item_id, "balanceInCents": (acc.get("balanceInCents") or 0) + amount,
               "transaction": tx}, 201)


@special("GET", "/agents/me/overview")
def agents_me_overview():
    u = _me()
    aid = u.get("agentId") or u.get("sub")
    a = db.get_row("agents", aid) or {}
    return ok({"agent": {"id": aid, "name": a.get("name"), "enabled": a.get("enabled"),
                         "balanceInCents": a.get("balanceInCents") or 0},
               "customers": db.count_rows("customers", {"agentId": aid}),
               "apps": db.count_rows("apps"),
               "generatedAt": now_iso()})


@special("GET", "/agents/me/usage")
def agents_me_usage():
    u = _me()
    aid = u.get("agentId") or u.get("sub")
    rows, total = db.list_rows("billing_transactions", {}, limit=100)
    mine = [t for t in rows if t.get("customerId")]
    return ok({"agentId": aid, "total": total, "items": mine[:50]})


@special("POST", "/agents/{id}")
def agents_credit(item_id=None):
    """管理员给代理充值（进入代理的 balanceInCents）"""
    b = body_json()
    amount = int(b.get("amountInCents") or 0)
    a = db.get_row("agents", item_id)
    if not a:
        return _not_found("Agent")
    if amount <= 0:
        return err("amountInCents 必须为正整数", 400, "VAL-001")
    new_bal = (a.get("balanceInCents") or 0) + amount
    db.update_row("agents", item_id, {"balanceInCents": new_bal})
    db.insert_row("billing_transactions", {"customerId": item_id, "amountInCents": amount,
                                            "type": "ADMIN_AGENT_RECHARGE",
                                            "requestId": b.get("requestId", ""),
                                            "note": b.get("note", ""), "createdAt": now_iso()})
    _audit("agents.credit", item_id, {"amountInCents": amount})
    return ok({"agentId": item_id, "balanceInCents": new_bal}, 201)


# ===========================================================================
# apps (5)
# ===========================================================================
@special("GET", "/apps/trash")
def apps_trash():
    rows, total = db.list_rows("apps", limit=200)
    trashed = [r for r in rows if r.get("deletedAt")]
    return ok({"items": trashed, "total": len(trashed)})


@special("POST", "/apps/{id}")
def apps_patch_or_update(item_id=None):
    """PATCH 语义被前端用 POST 复用：改 domainId / e / expectedExpiresAt / iosPwaUrl"""
    b = body_json()
    allow = ("domainId", "e", "expectedExpiresAt", "iosPwaUrl", "name", "slug",
             "isActive", "versionName", "versionCode", "iosMode", "billingModel")
    patch = {k: b[k] for k in allow if k in b}
    a = db.get_row("apps", item_id)
    if not a:
        return _not_found("App")
    row = db.update_row("apps", item_id, patch)
    _audit("apps.update", item_id, patch)
    return ok(row)


@special("GET", "/apps/{id}")
def apps_get(item_id=None):
    a = db.get_row("apps", item_id)
    if not a:
        return _not_found("App")
    return ok(a)


@special("PATCH", "/apps/{id}")
def apps_patch(item_id=None):
    b = body_json()
    a = db.get_row("apps", item_id)
    if not a:
        return _not_found("App")
    allow = ("isActive", "name", "slug", "domainId", "iosPwaUrl", "versionName", "versionCode",
             "iosMode", "billingModel", "distributionFallbackLocale", "androidLimit", "expectedExpiresAt")
    patch = {k: b[k] for k in allow if k in b}
    row = db.update_row("apps", item_id, patch)
    _audit("apps.patch", item_id, patch)
    return ok(row)


@special("DELETE", "/apps/{id}")
def apps_delete(item_id=None):
    a = db.get_row("apps", item_id)
    if not a:
        return _not_found("App")
    db.update_row("apps", item_id, {"deletedAt": now_iso(), "isActive": False})
    _audit("apps.delete", item_id, "")
    return ok({"id": item_id, "deleted": True})


# ===========================================================================
# app-reviews (3)
# ===========================================================================
@special("PATCH", "/app-reviews/apps/{id}")
def app_reviews_patch(item_id=None):
    b = body_json()
    r = db.get_row("app_reviews", item_id)
    if not r:
        return _not_found("AppReview")
    row = db.update_row("app_reviews", item_id,
                        {"requiredOverride": b.get("requiredOverride")})
    return ok(row)


@special("POST", "/app-reviews/apps/{id}")
def app_reviews_decide(item_id=None):
    b = body_json()
    r = db.get_row("app_reviews", item_id)
    if not r:
        return _not_found("AppReview")
    decision = (b.get("decision") or "").upper()
    if decision not in ("APPROVED", "REJECTED", "PENDING"):
        return err("decision 只能是 APPROVED/REJECTED/PENDING", 400, "VAL-001")
    row = db.update_row("app_reviews", item_id, {
        "status": decision, "reason": b.get("reason", ""),
        "decidedBy": _me().get("username", ""), "decidedAt": now_iso()})
    _audit("app-reviews.decide", item_id, {"decision": decision, "reason": b.get("reason")})
    return ok(row)


# ===========================================================================
# billing (5)
# ===========================================================================
@special("GET", "/billing/admin/overview")
def billing_admin_overview():
    accounts = db.list_rows("billing_accounts", limit=500)[0]
    txs = db.list_rows("billing_transactions", limit=500)[0]
    return ok({
        "accounts": len(accounts),
        "totalBalanceInCents": sum(a.get("balanceInCents") or 0 for a in accounts),
        "transactions": len(txs),
        "totalRechargeInCents": sum(t.get("amountInCents") or 0 for t in txs),
        "generatedAt": now_iso(),
    })


@special("GET", "/billing/admin/customers/{id}")
def billing_admin_customer_get(item_id=None):
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    acc = db.get_row_by("billing_accounts", "customerId", item_id)
    txs = db.list_rows("billing_transactions", {"customerId": item_id}, limit=100)[0]
    return ok({"customer": c, "account": acc, "transactions": txs})


@special("PATCH", "/billing/admin/customers/{id}")
def billing_admin_customer_patch(item_id=None):
    b = body_json()
    acc = db.get_row_by("billing_accounts", "customerId", item_id)
    if not acc:
        return _not_found("BillingAccount")
    patch = {k: b[k] for k in ("balanceInCents", "currency") if k in b}
    row = db.update_row("billing_accounts", acc["id"], patch)
    _audit("billing.admin.customers.patch", item_id, patch)
    return ok(row)


@special("POST", "/billing/admin/customers/{id}")
def billing_admin_customer_recharge(item_id=None):
    b = body_json()
    amount = int(b.get("amountInCents") or 0)
    if amount == 0:
        return err("amountInCents 不能为 0", 400, "VAL-001")
    acc = db.get_row_by("billing_accounts", "customerId", item_id)
    if not acc:
        acc = db.insert_row("billing_accounts", {"customerId": item_id, "balanceInCents": 0,
                                                 "currency": "CNY", "updatedAt": now_iso()})
    new_bal = (acc.get("balanceInCents") or 0) + amount
    db.update_row("billing_accounts", acc["id"], {"balanceInCents": new_bal})
    tx = db.insert_row("billing_transactions", {
        "accountId": acc["id"], "customerId": item_id, "amountInCents": amount,
        "type": b.get("type", "ADMIN_RECHARGE"), "requestId": b.get("requestId", ""),
        "note": b.get("note", ""), "createdAt": now_iso()})
    _audit("billing.admin.customers.recharge", item_id, {"amountInCents": amount})
    return ok({"customerId": item_id, "balanceInCents": new_bal, "transaction": tx}, 201)


@special("GET", "/billing/usage")
def billing_usage():
    u = _me()
    cid = u.get("customerId") or u.get("sub")
    acc = db.get_row_by("billing_accounts", "customerId", cid)
    txs = db.list_rows("billing_transactions", {"customerId": cid}, limit=100)[0]
    return ok({"customerId": cid, "account": acc, "items": txs})


# ===========================================================================
# certificate-check-logs (4)
# ===========================================================================
@special("POST", "/certificate-check-logs/run")
def certificate_check_run():
    b = body_json()
    kind = b.get("kind", "ios")
    row = db.insert_row("certificate_check_logs", {
        "kind": kind, "host": b.get("host", ""), "result": "check triggered",
        "status": "OK", "createdAt": now_iso()})
    return ok(row, 201)


@special("GET", "/certificate-check-logs/telegram-bot")
def certificate_check_tg_get():
    s = db.get_row_by("platform_settings", "key", "certificate-check.telegram-bot") or {}
    try:
        v = json.loads(s.get("value") or "{}")
    except Exception:
        v = {}
    return ok({"enabled": bool(v.get("enabled", False)), "chatId": v.get("chatId"),
               "tokenMasked": v.get("tokenMasked")})


@special("PATCH", "/certificate-check-logs/telegram-bot")
def certificate_check_tg_patch():
    b = body_json()
    key = "certificate-check.telegram-bot"
    cur = db.get_row_by("platform_settings", "key", key)
    v = json.loads((cur or {}).get("value") or "{}")
    v.update({k: b[k] for k in ("enabled", "chatId", "tokenMasked") if k in b})
    _set_setting(key, v)
    return ok(v)


# ===========================================================================
# customers (10) — me/*
# ===========================================================================
@special("GET", "/customers/me/capabilities")
def customers_me_capabilities_get():
    u = _me()
    cid = u.get("customerId") or u.get("sub")
    c = db.get_row("customers", cid) or {}
    try:
        v = json.loads(c.get("capabilities") or "{}")
    except Exception:
        v = {}
    return ok({"customerId": cid, "capabilities": v})


@special("DELETE", "/customers/me/capabilities")
def customers_me_capabilities_delete():
    u = _me()
    cid = u.get("customerId") or u.get("sub")
    if db.get_row("customers", cid):
        db.update_row("customers", cid, {"capabilities": "{}"})
        return ok({"customerId": cid, "capabilities": {}})
    return _not_found("Customer")


@special("GET", "/customers/me/ios-signing-compression")
def customers_me_ios_compression_get():
    u = _me()
    cid = u.get("customerId") or u.get("sub")
    c = db.get_row("customers", cid) or {}
    return ok({"customerId": cid, "override": c.get("iosSigningCompressionOverride")})


@special("PATCH", "/customers/me/ios-signing-compression")
def customers_me_ios_compression_patch():
    b = body_json()
    u = _me()
    cid = u.get("customerId") or u.get("sub")
    if not db.get_row("customers", cid):
        return _not_found("Customer")
    row = db.update_row("customers", cid, {"iosSigningCompressionOverride": b.get("override")})
    return ok({"customerId": cid, "override": row.get("iosSigningCompressionOverride")})


@special("GET", "/customers/{id}")
def customers_get(item_id=None):
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    return ok(c)


@special("PATCH", "/customers/{id}")
def customers_patch(item_id=None):
    b = body_json()
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    allow = ("isActive", "loginId", "note", "userName", "channel", "billingModel",
             "renewalCycle", "renewalPriceInCents", "rules", "capabilities", "agentId")
    patch = {k: b[k] for k in allow if k in b}
    row = db.update_row("customers", item_id, patch)
    _audit("customers.patch", item_id, patch)
    return ok(row)


@special("POST", "/customers/{id}")
def customers_post(item_id=None):
    """复用为更新（POST 语义）：同 PATCH"""
    return customers_patch(item_id)


@special("DELETE", "/customers/{id}")
def customers_delete(item_id=None):
    c = db.get_row("customers", item_id)
    if not c:
        return _not_found("Customer")
    db.delete_row("customers", item_id)
    _audit("customers.delete", item_id, "")
    return ok({"id": item_id, "deleted": True})


@special("POST", "/customers")
def customers_create():
    b = body_json()
    if not b.get("loginId"):
        return err("loginId 必填", 400, "VAL-001")
    if db.get_row_by("customers", "loginId", b["loginId"]):
        return err("loginId 已存在", 409, "CONF-001")
    row = db.insert_row("customers", {
        "loginId": b["loginId"], "userName": b.get("userName", b["loginId"]),
        "passwordHash": hash_pw(b.get("password", "customer123")),
        "note": b.get("note", ""), "isActive": b.get("isActive", True),
        "channel": b.get("channel", "DIRECT"), "billingModel": b.get("billingModel", "DOWNLOAD"),
        "agentId": b.get("agentId"), "createdAt": now_iso()})
    db.insert_row("billing_accounts", {"customerId": row["id"], "balanceInCents": 0,
                                       "currency": "CNY", "updatedAt": now_iso()})
    _audit("customers.create", row["id"], {"loginId": b["loginId"]})
    return ok(row, 201)


# ===========================================================================
# distribution-domains (25)
# ===========================================================================
@special("GET", "/distribution-domains/admin-directory")
def dist_admin_directory():
    rows = db.list_rows("distribution_domains", limit=500)[0]
    return ok({"items": [{"id": d["id"], "host": d["host"], "enabled": d.get("enabled")} for d in rows]})


@special("GET", "/distribution-domains/admin-search")
def dist_admin_search():
    q = (request.args.get("q") or "").lower()
    rows = db.list_rows("distribution_domains", limit=500)[0]
    hit = [d for d in rows if q in (d.get("host") or "").lower()]
    return ok({"q": q, "items": hit, "total": len(hit)})


@special("POST", "/distribution-domains/bulk-delete")
def dist_bulk_delete():
    ids = body_json().get("ids") or []
    n = sum(1 for i in ids if db.delete_row("distribution_domains", i))
    return ok({"deleted": n})


@special("POST", "/distribution-domains/bulk-update")
def dist_bulk_update():
    b = body_json()
    ids = b.get("ids") or []
    patch = {k: b[k] for k in ("enabled", "isActive", "note", "order") if k in b}
    n = 0
    for i in ids:
        if db.get_row("distribution_domains", i):
            db.update_row("distribution_domains", i, patch)
            n += 1
    return ok({"updated": n})


@special("GET", "/distribution-domains/eo-jobs")
def dist_eo_jobs():
    return _list("distribution_domain_eo_jobs")


@special("POST", "/distribution-domains/eo-jobs/confirm")
def dist_eo_jobs_confirm():
    b = body_json()
    row = db.insert_row("distribution_domain_eo_jobs", {
        "host": b.get("host", ""), "fingerprint": b.get("fingerprint", ""),
        "selectedPlanId": b.get("selectedPlanId", ""),
        "icpConfirmed": bool(b.get("icpConfirmed")), "status": "RUNNING",
        "createdAt": now_iso()})
    return ok(row, 201)


@special("POST", "/distribution-domains/eo-jobs/retry")
def dist_eo_jobs_retry():
    b = body_json()
    jid = b.get("id")
    job = db.get_row("distribution_domain_eo_jobs", jid) if jid else None
    if not job:
        job = db.insert_row("distribution_domain_eo_jobs", {
            "host": b.get("host", ""), "status": "RETRY", "createdAt": now_iso()})
    else:
        job = db.update_row("distribution_domain_eo_jobs", jid, {"status": "RETRY"})
    return ok(job, 201)


@special("GET", "/distribution-domains/ipa-download-domain")
def dist_ipa_download_domain_get():
    s = db.get_row_by("platform_settings", "key", "distribution.ipa-download-domain") or {}
    try:
        v = json.loads(s.get("value") or "{}")
    except Exception:
        v = {}
    return ok({"hosts": v.get("hosts", []), "updatedAt": s.get("updatedAt")})


@special("PATCH", "/distribution-domains/ipa-download-domain")
def dist_ipa_download_domain_patch():
    b = body_json()
    host = b.get("host", "")
    key = "distribution.ipa-download-domain"
    cur = db.get_row_by("platform_settings", "key", key)
    v = json.loads((cur or {}).get("value") or "{}")
    hosts = set(v.get("hosts", []))
    if host:
        hosts.add(host)
    v["hosts"] = sorted(hosts)
    _set_setting(key, v)
    return ok({"hosts": v["hosts"]})


@special("POST", "/distribution-domains/ipa-download-domain/delete")
def dist_ipa_download_domain_delete():
    b = body_json()
    host = b.get("host", "")
    key = "distribution.ipa-download-domain"
    cur = db.get_row_by("platform_settings", "key", key)
    v = json.loads((cur or {}).get("value") or "{}")
    v["hosts"] = [h for h in v.get("hosts", []) if h != host]
    _set_setting(key, v)
    return ok({"hosts": v["hosts"]})


@special("PATCH", "/distribution-domains/ipa-download-domain/note")
def dist_ipa_download_domain_note():
    b = body_json()
    d = db.get_row_by("distribution_domains", "host", b.get("host", ""))
    if not d:
        return _not_found("Domain")
    row = db.update_row("distribution_domains", d["id"], {"note": b.get("note", "")})
    return ok(row)


@special("PATCH", "/distribution-domains/ipa-download-domain/status")
def dist_ipa_download_domain_status():
    b = body_json()
    d = db.get_row_by("distribution_domains", "host", b.get("host", ""))
    if not d:
        return _not_found("Domain")
    row = db.update_row("distribution_domains", d["id"], {"enabled": b.get("enabled", True)})
    return ok(row)


@special("POST", "/distribution-domains/ipa-download-domain/to-distribution")
def dist_ipa_download_domain_to_dist():
    b = body_json()
    host = b.get("host", "")
    d = db.get_row_by("distribution_domains", "host", host)
    if not d:
        d = db.insert_row("distribution_domains", {"host": host, "enabled": True,
                                                    "isActive": True, "provider": "eo",
                                                    "createdAt": now_iso()})
    return ok(d, 201)


@special("POST", "/distribution-domains/onboarding/apply")
def dist_onboarding_apply():
    b = body_json()
    host = ""
    items = b.get("items") or []
    if items and isinstance(items, list):
        host = (items[0] or {}).get("host", "")
    task = db.insert_row("distribution_onboarding_tasks", {
        "host": host, "status": "APPLIED",
        "snapshot": json.dumps(b.get("snapshot") or {}, ensure_ascii=False),
        "request": json.dumps(b.get("request") or {}, ensure_ascii=False),
        "overrides": json.dumps(b.get("overrides") or {}, ensure_ascii=False),
        "createdAt": now_iso(), "updatedAt": now_iso()})
    return ok(task, 201)


@special("POST", "/distribution-domains/onboarding/confirm-purchase")
def dist_onboarding_confirm_purchase():
    b = body_json()
    task = db.insert_row("distribution_onboarding_tasks", {
        "host": b.get("host", ""), "status": "PURCHASED", "quoteId": b.get("quoteId", ""),
        "createdAt": now_iso(), "updatedAt": now_iso()})
    return ok(task, 201)


@special("POST", "/distribution-domains/onboarding/detect")
def dist_onboarding_detect():
    b = body_json()
    reqs = b.get("requests") or []
    out = []
    for r in reqs if isinstance(reqs, list) else []:
        host = (r or {}).get("host") or (r or {}).get("domain") or ""
        out.append({"host": host, "detected": True, "dns": {"a": []},
                    "existing": bool(db.get_row_by("distribution_domains", "host", host))})
    return ok({"results": out}, 201)


@special("GET", "/distribution-domains/onboarding/status")
def dist_onboarding_status():
    hosts = (request.args.get("hosts") or "").split(",")
    hosts = [h.strip() for h in hosts if h.strip()]
    out = []
    for h in hosts:
        t = db.list_rows("distribution_onboarding_tasks", {"host": h}, limit=1)[0]
        out.append({"host": h, "status": t[0]["status"] if t else "NOT_FOUND",
                    "taskId": t[0]["id"] if t else None})
    return ok({"items": out})


@special("GET", "/distribution-domains/onboarding/tasks")
def dist_onboarding_tasks():
    return _list("distribution_onboarding_tasks")


@special("GET", "/distribution-domains/probe-alerts")
def dist_probe_alerts():
    min_rate = float(request.args.get("minRate", 0.3))
    min_samples = int(request.args.get("minSamples", 20))
    out = []
    for d in db.list_rows("distribution_domains", limit=500)[0]:
        probes = db.list_rows("distribution_probe_events", {"host": d["host"]}, limit=500)[0]
        if len(probes) < min_samples:
            continue
        rate = sum(1 for p in probes if p.get("ok")) / len(probes)
        if rate < min_rate:
            out.append({"host": d["host"], "rate": round(rate, 4), "samples": len(probes)})
    return ok({"items": out, "minRate": min_rate, "minSamples": min_samples})


@special("GET", "/distribution-domains/tencent-management")
def dist_tencent_management():
    s = db.get_row_by("platform_settings", "key", "distribution.tencent-management") or {}
    try:
        v = json.loads(s.get("value") or "{}")
    except Exception:
        v = {}
    return ok({"enabled": bool(v.get("enabled", False)), "sites": v.get("sites", []),
               "updatedAt": s.get("updatedAt")})


@special("POST", "/distribution-domains/tencent-management/check")
def dist_tencent_management_check():
    ids = body_json().get("ids") or []
    out = []
    for i in ids:
        d = db.get_row("distribution_domains", i)
        if d:
            out.append({"id": i, "host": d["host"], "status": "OK"})
    return ok({"results": out}, 201)


@special("GET", "/distribution-domains/{id}")
def dist_get(item_id=None):
    d = db.get_row("distribution_domains", item_id)
    if not d:
        return _not_found("DistributionDomain")
    return ok(d)


@special("PATCH", "/distribution-domains/{id}")
def dist_patch(item_id=None):
    b = body_json()
    d = db.get_row("distribution_domains", item_id)
    if not d:
        return _not_found("DistributionDomain")
    patch = {k: b[k] for k in ("enabled", "isActive", "note", "order", "host") if k in b}
    row = db.update_row("distribution_domains", item_id, patch)
    _audit("distribution-domains.patch", item_id, patch)
    return ok(row)


@special("POST", "/distribution-domains/{id}")
def dist_update(item_id=None):
    b = body_json()
    d = db.get_row("distribution_domains", item_id)
    if not d:
        return _not_found("DistributionDomain")
    patch = {k: b[k] for k in ("enabled", "isActive", "note", "order", "host") if k in b}
    return ok(db.update_row("distribution_domains", item_id, patch))


@special("GET", "/distribution-domains")
def dist_list():
    return _list("distribution_domains")


@special("POST", "/distribution-domains")
def dist_create():
    b = body_json()
    if not b.get("host"):
        return err("host 必填", 400, "VAL-001")
    if db.get_row_by("distribution_domains", "host", b["host"]):
        return err("host 已存在", 409, "CONF-001")
    row = db.insert_row("distribution_domains", {
        "host": b["host"], "enabled": b.get("enabled", True),
        "isActive": b.get("isActive", True), "note": b.get("note", ""),
        "sortOrder": b.get("order", 0), "provider": b.get("provider", "eo"),
        "createdAt": now_iso()})
    _audit("distribution-domains.create", row["id"], {"host": b["host"]})
    return ok(row, 201)


# ===========================================================================
# ios-enterprise-certificates (6)
# ===========================================================================
@special("DELETE", "/ios-enterprise-certificates/{id}")
def ios_ent_cert_delete(item_id=None):
    if not db.get_row("ios_enterprise_certificates", item_id):
        return _not_found("Certificate")
    db.delete_row("ios_enterprise_certificates", item_id)
    return ok({"id": item_id, "deleted": True})


@special("GET", "/ios-enterprise-certificates/{id}")
def ios_ent_cert_get(item_id=None):
    r = db.get_row("ios_enterprise_certificates", item_id)
    return ok(r) if r else _not_found("Certificate")


@special("PATCH", "/ios-enterprise-certificates/{id}")
def ios_ent_cert_patch(item_id=None):
    b = body_json()
    if not db.get_row("ios_enterprise_certificates", item_id):
        return _not_found("Certificate")
    patch = {k: b[k] for k in ("isActive", "name", "note", "expireAt", "teamId") if k in b}
    return ok(db.update_row("ios_enterprise_certificates", item_id, patch))


@special("POST", "/ios-enterprise-certificates/{id}")
def ios_ent_cert_post(item_id=None):
    return ios_ent_cert_patch(item_id)


@special("POST", "/ios-enterprise-certificates")
def ios_ent_cert_create():
    b = body_json()
    row = db.insert_row("ios_enterprise_certificates", {
        "name": b.get("name", ""), "serialNumber": b.get("serialNumber", ""),
        "teamId": b.get("teamId", ""), "expireAt": b.get("expireAt"),
        "isActive": b.get("isActive", True), "note": b.get("note", ""),
        "createdAt": now_iso()})
    return ok(row, 201)


# ===========================================================================
# ios-lock (2)
# ===========================================================================
@special("GET", "/ios-lock/admin/activations")
def ios_lock_activations():
    return _list("ios_lock_activations")


@special("GET", "/ios-lock/admin/heartbeat-issues")
def ios_lock_heartbeat_issues():
    rows = db.list_rows("ios_lock_heartbeats", limit=200)[0]
    issues = [r for r in rows if r.get("issue")]
    return ok({"items": issues, "total": len(issues)})


# ===========================================================================
# ios-signing (6)
# ===========================================================================
@special("GET", "/ios-signing/managed-certificates/overview")
def ios_signing_overview():
    rows = db.list_rows("ios_signing_managed_certificates", limit=500)[0]
    return ok({"total": len(rows), "active": sum(1 for r in rows if r.get("isActive")),
               "usageCount": sum(r.get("usageCount") or 0 for r in rows),
               "generatedAt": now_iso()})


@special("POST", "/ios-signing/managed-certificates")
def ios_signing_create():
    b = body_json()
    row = db.insert_row("ios_signing_managed_certificates", {
        "name": b.get("name", ""), "teamId": b.get("teamId", ""),
        "serialNumber": b.get("serialNumber", ""), "isActive": b.get("isActive", True),
        "expireAt": b.get("expireAt"), "createdAt": now_iso()})
    return ok(row, 201)


@special("GET", "/ios-signing/managed-certificates/{id}")
def ios_signing_get(item_id=None):
    r = db.get_row("ios_signing_managed_certificates", item_id)
    return ok(r) if r else _not_found("ManagedCertificate")


@special("PATCH", "/ios-signing/managed-certificates/{id}")
def ios_signing_patch(item_id=None):
    b = body_json()
    if not db.get_row("ios_signing_managed_certificates", item_id):
        return _not_found("ManagedCertificate")
    patch = {k: b[k] for k in ("isActive", "name", "teamId", "expireAt") if k in b}
    return ok(db.update_row("ios_signing_managed_certificates", item_id, patch))


@special("POST", "/ios-signing/managed-certificates/{id}")
def ios_signing_post(item_id=None):
    return ios_signing_patch(item_id)


@special("DELETE", "/ios-signing/managed-certificates/{id}")
def ios_signing_delete(item_id=None):
    if not db.get_row("ios_signing_managed_certificates", item_id):
        return _not_found("ManagedCertificate")
    db.delete_row("ios_signing_managed_certificates", item_id)
    return ok({"id": item_id, "deleted": True})


@special("GET", "/ios-signing/managed-certificates")
def ios_signing_list():
    return _list("ios_signing_managed_certificates")


# ===========================================================================
# mdm (2) — 单例
# ===========================================================================
@special("GET", "/mdm/push-certificate")
def mdm_push_cert_get():
    rows = db.list_rows("mdm_push_certificates", limit=50)[0]
    return ok({"items": rows, "total": len(rows)})


@special("POST", "/mdm/push-certificate")
def mdm_push_cert_post():
    b = body_json()
    row = db.insert_row("mdm_push_certificates", {
        "name": b.get("name", ""), "topic": b.get("topic", ""),
        "isActive": b.get("isActive", True), "expireAt": b.get("expireAt"),
        "createdAt": now_iso()})
    return ok(row, 201)


# ===========================================================================
# platform-settings (13)
# ===========================================================================
def _get_setting(key, default=None):
    row = db.get_row_by("platform_settings", "key", key)
    if not row:
        return default
    try:
        return json.loads(row.get("value") or "{}")
    except Exception:
        return default


def _set_setting(key, value):
    row = db.get_row_by("platform_settings", "key", key)
    if row:
        conn = db.get_db()
        conn.execute('UPDATE platform_settings SET value = ?, updatedAt = ? WHERE key = ?',
                     (json.dumps(value, ensure_ascii=False), now_iso(), key))
        conn.commit()
        conn.close()
    else:
        db.insert_row("platform_settings", {"key": key, "value": json.dumps(value, ensure_ascii=False),
                                            "updatedAt": now_iso()})
    return value


def _mk_setting_handlers(key, default=None, patch_keys=()):
    default = default or {}

    def _get(item_id=None):
        v = _get_setting(key, dict(default))
        return ok(v)

    def _patch(item_id=None):
        b = body_json()
        v = _get_setting(key, dict(default))
        if patch_keys:
            v.update({k: b[k] for k in patch_keys if k in b})
        else:
            v.update(b)
        _set_setting(key, v)
        return ok(v)

    return _get, _patch


_pc_get, _pc_patch = _mk_setting_handlers("platform.customer-maintenance", {"enabled": False}, ("enabled",))
special("GET", "/platform-settings/customer-maintenance")(_pc_get)
special("PATCH", "/platform-settings/customer-maintenance")(_pc_patch)

_dc_get, _dc_patch = _mk_setting_handlers("platform.distribution-cache", {"enabled": True}, ("enabled",))
special("GET", "/platform-settings/distribution-cache")(_dc_get)
special("PATCH", "/platform-settings/distribution-cache")(_dc_patch)


@special("POST", "/platform-settings/distribution-cache/clear")
def platform_distribution_cache_clear():
    v = _set_setting("platform.distribution-cache", {"enabled": True, "clearedAt": now_iso()})
    return ok(v, 201)


_eo_get, _eo_patch = _mk_setting_handlers("platform.eo-cache", {"enabled": True}, ("enabled",))
special("GET", "/platform-settings/eo-cache")(_eo_get)
special("PATCH", "/platform-settings/eo-cache")(_eo_patch)

_portal_get, _portal_patch = _mk_setting_handlers(
    "platform.portal-content", {"title": "", "content": "", "locale": "zh"}, ())
special("GET", "/platform-settings/portal-content")(_portal_get)
special("PATCH", "/platform-settings/portal-content")(_portal_patch)
special("POST", "/platform-settings/portal-content")(_portal_patch)

_runtime_get, _runtime_patch = _mk_setting_handlers(
    "platform.runtime",
    {"eoUploadAccelerationEnabled": True, "ossDownloadAccelerated": False,
     "ossDownloadEnabled": False, "ossEnabled": False},
    ("eoUploadAccelerationEnabled", "ossDownloadAccelerated", "ossDownloadEnabled", "ossEnabled"))
special("GET", "/platform-settings/runtime")(_runtime_get)
special("PATCH", "/platform-settings/runtime")(_runtime_patch)


@special("POST", "/platform-settings/telegram-test")
def platform_telegram_test():
    b = body_json()
    row = db.insert_row("telegram_broadcasts", {
        "title": "telegram-test", "content": b.get("content", ""), "status": "TEST",
        "requestId": b.get("requestId", ""), "targetCount": 1, "sentCount": 0,
        "createdAt": now_iso(), "updatedAt": now_iso()})
    return ok({"ok": True, "requestId": b.get("requestId"), "id": row["id"]})


# ===========================================================================
# security (2)
# ===========================================================================
@special("POST", "/security/credential-permissions")
def security_credential_permissions():
    b = body_json()
    return ok({"ok": True, "checked": b.get("targets") or [], "violations": [],
               "checkedAt": now_iso()})


@special("POST", "/security/credential-permissions/repair")
def security_credential_permissions_repair():
    b = body_json()
    _audit("security.credential-permissions.repair", "", b)
    return ok({"ok": True, "repaired": b.get("targets") or [], "repairedAt": now_iso()})


# ===========================================================================
# telegram-broadcasts (7)
# ===========================================================================
@special("GET", "/telegram-broadcasts/recipients")
def tg_recipients():
    bid = request.args.get("broadcastId") or ""
    filters = {"broadcastId": bid} if bid else {}
    return _list("telegram_broadcast_recipients", filters)


@special("POST", "/telegram-broadcasts/test")
def tg_test():
    b = body_json()
    return ok({"ok": True, "content": b.get("content", ""), "sentAt": now_iso()})


@special("PUT", "/telegram-broadcasts/test-chat")
def tg_test_chat():
    b = body_json()
    _set_setting("telegram.test-chat", {"code": b.get("code", "")})
    return ok({"ok": True, "code": b.get("code", "")})


@special("POST", "/telegram-broadcasts/{id}")
def tg_send(item_id=None):
    b = body_json()
    row = db.get_row("telegram_broadcasts", item_id)
    if not row:
        return _not_found("Broadcast")
    row = db.update_row("telegram_broadcasts", item_id,
                        {"status": "SENT", "requestId": b.get("requestId", row.get("requestId", "")),
                         "sentCount": row.get("sentCount") or row.get("targetCount") or 0})
    return ok(row)


@special("GET", "/telegram-broadcasts/{id}")
def tg_get(item_id=None):
    row = db.get_row("telegram_broadcasts", item_id)
    if not row:
        return _not_found("Broadcast")
    recips = db.list_rows("telegram_broadcast_recipients", {"broadcastId": item_id}, limit=200)[0]
    return ok({"broadcast": row, "recipients": recips})


@special("POST", "/telegram-broadcasts/{id}/target")
def tg_target(item_id=None):
    """POST /telegram-broadcasts/{id} 的 targetId 语义（补全按钮触发）"""
    b = body_json()
    rec = db.insert_row("telegram_broadcast_recipients", {
        "broadcastId": item_id, "chatId": b.get("targetId", ""), "status": "PENDING",
        "createdAt": now_iso()})
    return ok(rec, 201)


@special("GET", "/telegram-broadcasts")
def tg_list():
    return _list("telegram_broadcasts")


@special("POST", "/telegram-broadcasts")
def tg_create():
    b = body_json()
    row = db.insert_row("telegram_broadcasts", {
        "title": b.get("title", ""), "content": b.get("content", ""),
        "status": "DRAFT", "requestId": b.get("requestId", ""),
        "targetCount": b.get("targetCount", 0),
        "createdAt": now_iso(), "updatedAt": now_iso()})
    return ok(row, 201)


# ===========================================================================
# testflight (16)
# ===========================================================================
@special("GET", "/testflight/accounts")
def tf_accounts_list():
    return _list("testflight_accounts")


@special("POST", "/testflight/accounts")
def tf_accounts_create():
    b = body_json()
    row = db.insert_row("testflight_accounts", {
        "appleId": b.get("appleId", ""), "password": b.get("password", ""),
        "status": b.get("status", "ACTIVE"), "note": b.get("note", ""),
        "createdAt": now_iso()})
    return ok(row, 201)


@special("PATCH", "/testflight/accounts/{id}")
def tf_accounts_patch(item_id=None):
    b = body_json()
    if not db.get_row("testflight_accounts", item_id):
        return _not_found("TestflightAccount")
    patch = {k: b[k] for k in ("password", "status", "note", "appleId") if k in b}
    return ok(db.update_row("testflight_accounts", item_id, patch))


@special("POST", "/testflight/accounts/{id}")
def tf_accounts_post(item_id=None):
    return tf_accounts_patch(item_id)


@special("GET", "/testflight/apps")
def tf_apps_list():
    return _list("testflight_apps")


@special("POST", "/testflight/apps")
def tf_apps_create():
    b = body_json()
    row = db.insert_row("testflight_apps", {
        "accountId": b.get("accountId"), "appStoreId": b.get("appStoreId", ""),
        "bundleId": b.get("bundleId", ""), "name": b.get("name", ""),
        "createdAt": now_iso()})
    return ok(row, 201)


@special("POST", "/testflight/apps/{id}")
def tf_apps_post(item_id=None):
    b = body_json()
    if not db.get_row("testflight_apps", item_id):
        return _not_found("TestflightApp")
    patch = {k: b[k] for k in ("appStoreId", "bundleId", "name", "accountId") if k in b}
    return ok(db.update_row("testflight_apps", item_id, patch))


@special("GET", "/testflight/builds")
def tf_builds_list():
    return _list("testflight_builds")


@special("POST", "/testflight/builds")
def tf_builds_create():
    b = body_json()
    row = db.insert_row("testflight_builds", {
        "testflightAppId": b.get("testflightAppId"), "version": b.get("version", ""),
        "buildNumber": b.get("buildNumber", ""), "status": "PENDING",
        "ipaPath": b.get("ipaPath", ""), "createdAt": now_iso()})
    return ok(row, 201)


@special("POST", "/testflight/builds/{id}")
def tf_builds_post(item_id=None):
    b = body_json()
    if not db.get_row("testflight_builds", item_id):
        return _not_found("TestflightBuild")
    patch = {k: b[k] for k in ("version", "buildNumber", "status", "ipaPath") if k in b}
    return ok(db.update_row("testflight_builds", item_id, patch))


@special("POST", "/testflight/invitations")
def tf_invitations_create():
    b = body_json()
    row = db.insert_row("testflight_invitations", {
        "buildId": b.get("buildId", ""), "recipient": b.get("recipient", ""),
        "status": "SENT", "createdAt": now_iso()})
    return ok(row, 201)


@special("GET", "/testflight/jobs/{id}")
def tf_jobs_get(item_id=None):
    row = db.get_row("testflight_jobs", item_id)
    return ok(row) if row else _not_found("TestflightJob")


@special("POST", "/testflight/jobs/{id}")
def tf_jobs_post(item_id=None):
    b = body_json()
    if not db.get_row("testflight_jobs", item_id):
        return _not_found("TestflightJob")
    patch = {k: b[k] for k in ("value", "status", "result") if k in b}
    return ok(db.update_row("testflight_jobs", item_id, patch))


@special("GET", "/testflight/my")
def tf_my():
    u = _me()
    builds = db.list_rows("testflight_builds", limit=100)[0]
    return ok({"customerId": u.get("customerId") or u.get("sub"), "builds": builds,
               "total": len(builds)})


@special("POST", "/testflight/my/builds/{id}")
def tf_my_build(item_id=None):
    b = body_json()
    if not db.get_row("testflight_builds", item_id):
        return _not_found("TestflightBuild")
    patch = {k: b[k] for k in ("status", "version", "buildNumber") if k in b}
    return ok(db.update_row("testflight_builds", item_id, patch))


@special("POST", "/testflight/platform-apps")
def tf_platform_apps():
    q = (request.args.get("q") or "").lower()
    rows = [r for r in db.list_rows("testflight_apps", limit=200)[0]
            if q in (r.get("name") or "").lower() or q in (r.get("bundleId") or "").lower()]
    return ok({"q": q, "items": rows, "total": len(rows)})


# ===========================================================================
# aws-cloudfront (1)
# ===========================================================================
@special("GET", "/aws-cloudfront")
def aws_cloudfront():
    v = _get_setting("aws.cloudfront", {"enabled": False, "distributionId": None,
                                        "domain": None, "updatedAt": None})
    return ok(v)


# ===========================================================================
# zsign-logs (2)
# ===========================================================================
@special("GET", "/zsign-logs")
def zsign_logs_list():
    limit = qs_int("limit", 100) or 100
    limit = max(1, min(limit, 500))
    rows, total = db.list_rows("zsign_logs", limit=limit)
    return ok({"items": rows, "total": total, "limit": limit})


@special("GET", "/zsign-logs/{id}")
def zsign_logs_get(item_id=None):
    row = db.get_row("zsign_logs", item_id)
    return ok(row) if row else _not_found("ZsignLog")


# ===========================================================================
# audit-logs (2)
# ===========================================================================
@special("GET", "/audit-logs")
def audit_logs_list():
    page, limit = pagination()
    filters = {}
    for k in ("action", "userId", "target"):
        v = request.args.get(k)
        if v:
            filters[k] = v
    rows, total = db.list_rows("audit_logs", filters, limit=limit, offset=(page - 1) * limit)
    return ok({"items": rows, "total": total, "page": page, "limit": limit})


@special("GET", "/audit-logs/{id}")
def audit_logs_get(item_id=None):
    row = db.get_row("audit_logs", item_id)
    return ok(row) if row else _not_found("AuditLog")


# ===========================================================================
# admin-users (2)
# ===========================================================================
@special("POST", "/admin-users")
def admin_users_create():
    b = body_json()
    username = b.get("username", "").strip()
    if not username:
        return err("username 必填", 400, "VAL-001")
    if db.get_row_by("admin_users", "username", username):
        return err("username 已存在", 409, "CONF-001")
    row = db.insert_row("admin_users", {
        "username": username, "passwordHash": hash_pw(b.get("password", "admin123")),
        "role": b.get("role", "admin"), "isActive": b.get("isActive", True),
        "createdAt": now_iso()})
    _audit("admin-users.create", row["id"], {"username": username})
    return ok(row, 201)


@special("DELETE", "/admin-users/{id}")
def admin_users_delete(item_id=None):
    if not db.get_row("admin_users", item_id):
        return _not_found("AdminUser")
    db.delete_row("admin_users", item_id)
    _audit("admin-users.delete", item_id, "")
    return ok({"id": item_id, "deleted": True})


# ===========================================================================
# agents (12) — 普通 CRUD 部分
# ===========================================================================
@special("GET", "/agents")
def agents_list():
    return _list("agents")


@special("GET", "/agents/{id}")
def agents_get(item_id=None):
    r = db.get_row("agents", item_id)
    return ok(r) if r else _not_found("Agent")


@special("PATCH", "/agents/{id}")
def agents_patch(item_id=None):
    b = body_json()
    if not db.get_row("agents", item_id):
        return _not_found("Agent")
    patch = {k: b[k] for k in ("enabled", "name", "loginId", "customerQuota",
                               "appMinimumPermission") if k in b}
    return ok(db.update_row("agents", item_id, patch))


@special("DELETE", "/agents/{id}")
def agents_delete(item_id=None):
    if not db.get_row("agents", item_id):
        return _not_found("Agent")
    db.delete_row("agents", item_id)
    return ok({"id": item_id, "deleted": True})


@special("GET", "/agents/me/customers/{id}")
def _agents_me_customers_get_dup(item_id=None):
    return agents_me_customers_get(item_id)


# ===========================================================================
# apps (5) — 列表 / 创建
# ===========================================================================
@special("GET", "/apps")
def apps_list():
    return _list("apps")


@special("POST", "/apps")
def apps_create():
    b = body_json()
    row = db.insert_row("apps", {
        "name": b.get("name", ""), "slug": b.get("slug") or cuid("s")[:8],
        "iconPath": b.get("iconPath", "/api/media/default-app-icon"),
        "isActive": b.get("isActive", True), "billingModel": b.get("billingModel", "DOWNLOAD"),
        "domainId": b.get("domainId"), "iosMode": b.get("iosMode", "ENTERPRISE"),
        "versionName": b.get("versionName", "0.1"), "versionCode": b.get("versionCode", 1),
        "ownerCustomerId": b.get("ownerCustomerId"),
        "createdAt": now_iso()})
    _audit("apps.create", row["id"], {"slug": row["slug"]})
    return ok(row, 201)


# ===========================================================================
# 尾斜杠规范化后仍在 spec 里的补位 handler（第 10 轮补齐 7 条）
# ===========================================================================
@special("GET", "/admin/enterprise-scheduled-resign/progress")
def admin_enterprise_scheduled_resign_progress():
    rows = db.list_rows("apps", limit=200)[0]
    scheduled = [a for a in rows if a.get("iosMode") == "ENTERPRISE"]
    return ok({
        "total": len(scheduled), "pending": 0, "running": 0, "done": len(scheduled),
        "items": [{"appId": a["id"], "slug": a.get("slug"), "status": "DONE"} for a in scheduled],
        "generatedAt": now_iso(),
    })


@special("POST", "/admin-dashboard/cleanup/{id}")
def admin_dashboard_cleanup_with_id(item_id=None):
    return admin_dashboard_cleanup()


@special("GET", "/admin-dashboard/distribution-diagnostics/{id}")
def admin_dashboard_distribution_diagnostics_with_id(item_id=None):
    return admin_dashboard_distribution_diagnostics()


@special("GET", "/app-reviews")
def app_reviews_list():
    page, limit = pagination()
    filters = {}
    for k in ("status", "channel", "appId"):
        v = request.args.get(k)
        if v:
            filters[k] = v
    rows, total = db.list_rows("app_reviews", filters, limit=limit, offset=(page - 1) * limit)
    return ok({"items": rows, "total": total, "page": page, "limit": limit})


@special("GET", "/certificate-check-logs")
def certificate_check_logs_list():
    return _list("certificate_check_logs")


@special("GET", "/customers")
def customers_list():
    page, limit = pagination()
    filters = {}
    for k in ("agentId", "channel", "isActive", "billingModel"):
        v = request.args.get(k)
        if v is None:
            continue
        if k == "isActive":
            filters[k] = v.lower() in ("1", "true")
        else:
            filters[k] = v
    q = request.args.get("q")
    rows, total = db.list_rows("customers", filters, limit=200, offset=0)
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in (r.get("loginId") or "").lower()
                or ql in (r.get("userName") or "").lower()]
        total = len(rows)
    total_out = total
    rows = rows[(page - 1) * limit: page * limit]
    return ok({"items": rows, "total": total_out, "page": page, "limit": limit})


@special("GET", "/ios-enterprise-certificates")
def ios_enterprise_certificates_list():
    return _list("ios_enterprise_certificates")
