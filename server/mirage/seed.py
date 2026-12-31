#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirage/seed.py — 初始数据（与被测站 gtgj 管理后台的实体形状一致）

账号：
  admin     / admin123      角色 admin
  agent01   / agent123      角色 agent（看 /agents/me/*）
  customer01/ customer123   角色 customer（看 /customers/me/*）
"""


def seed(verbose=True):
    from . import db
    from .special import hash_pw
    from .common import now_iso

    created = []

    # 管理员
    if not db.get_row_by("admin_users", "username", "admin"):
        db.insert_row("admin_users", {
            "username": "admin", "passwordHash": hash_pw("admin123"),
            "role": "admin", "isActive": 1, "createdAt": now_iso()})
        created.append("admin_users:admin")

    # 代理
    agent = db.get_row_by("agents", "loginId", "agent01")
    if not agent:
        agent = db.insert_row("agents", {
            "loginId": "agent01", "name": "默认代理",
            "passwordHash": hash_pw("agent123"), "enabled": 1,
            "balanceInCents": 0, "customerQuota": 100,
            "appMinimumPermission": '{"canCreateApp": true, "canReview": false}',
            "createdAt": now_iso()})
        created.append("agents:agent01")

    # 客户
    customer = db.get_row_by("customers", "loginId", "customer01")
    if not customer:
        customer = db.insert_row("customers", {
            "loginId": "customer01", "userName": "默认客户",
            "passwordHash": hash_pw("customer123"), "note": "seed",
            "isActive": 1, "channel": "DIRECT", "billingModel": "DOWNLOAD",
            "renewalCycle": "MONTHLY", "renewalPriceInCents": 0,
            "rules": "{}", "agentId": agent["id"], "capabilities": "{}",
            "createdAt": now_iso()})
        db.insert_row("billing_accounts", {"customerId": customer["id"], "balanceInCents": 0,
                                           "currency": "CNY", "updatedAt": now_iso()})
        created.append("customers:customer01")

    # 分发域（被测站已确认的域，见 recon/api/endpoints.json 的 distribution-domains）
    for host in ("luilpw.cn", "bexupe.cn", "swotzz.cn", "nmksuz.cn"):
        if not db.get_row_by("distribution_domains", "host", host):
            db.insert_row("distribution_domains", {
                "host": host, "enabled": 1, "isActive": 1,
                "note": "seed", "sortOrder": 0, "provider": "eo",
                "createdAt": now_iso()})
            created.append(f"distribution_domains:{host}")

    # 应用（命中被测站 /api/distribution/apps/gtgj 的字段）
    app = db.get_row_by("apps", "slug", "gtgj")
    if not app:
        dom = db.get_row_by("distribution_domains", "host", "luilpw.cn")
        app = db.insert_row("apps", {
            "name": "冠天国际", "slug": "gtgj",
            "iconPath": "/api/media/default-app-icon",
            "isActive": 1, "billingModel": "DOWNLOAD",
            "domainId": dom["id"] if dom else None,
            "iosMode": "ENTERPRISE", "versionName": "0.2", "versionCode": 119,
            "distributionFallbackLocale": "en",
            "ownerCustomerId": customer["id"],
            "createdAt": now_iso()})
        db.insert_row("app_reviews", {
            "appId": app["id"], "appName": "冠天国际", "slug": "gtgj",
            "channel": "IOS_ENTERPRISE", "status": "APPROVED",
            "submittedAt": "2026-12-30T15:57:34.764Z",
            "sourceVersionId": "cmyabjgat01tbz4uq4wqu4che",
            "createdAt": now_iso()})
        created.append("apps:gtgj")

    # 平台设置基线
    for key, val in (
        ("platform.runtime", '{"eoUploadAccelerationEnabled": true, "ossDownloadAccelerated": false, "ossDownloadEnabled": false, "ossEnabled": false}'),
        ("platform.distribution-cache", '{"enabled": true}'),
        ("platform.eo-cache", '{"enabled": true}'),
        ("platform.customer-maintenance", '{"enabled": false}'),
        ("aws.cloudfront", '{"enabled": false, "distributionId": null, "domain": null}'),
    ):
        if not db.get_row_by("platform_settings", "key", key):
            db.insert_row("platform_settings", {"key": key, "value": val})

    if verbose:
        print(f"[mirage] seed 完成，新增 {len(created)} 条: {created}")
    return created


if __name__ == "__main__":
    from . import db
    db.init_db()
    seed()
