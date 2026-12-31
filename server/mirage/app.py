#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirage/app.py — 应用装配

  from mirage.app import create_app
  app = create_app()

装配内容：
  1. 中间件（x-request-id / etag / 安全头 / CORS）
  2. 146 条 /api 管理面路由（registry.register）
  3. 被测站已实测的公开分发面（/api/distribution/*、/api/media/*、/_probe）
  4. 自检端点 /api/_meta/endpoints、/api/_meta/health
"""

import os
import time
import hashlib
import json

from flask import Flask, request, make_response, jsonify

from . import db, registry, spec, seed as seed_mod
from .common import (
    install_middleware, ok, err, body_json, now_iso, cuid, current_user,
)


# ---------------------------------------------------------------------------
# 公开分发面（第 9 轮实测到的、前端无需登录就能打到的接口）
# 证据：recon/api/public_surface_probes.md、recon/api/samples/dl_ios_201.json
# ---------------------------------------------------------------------------
DEFAULT_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">'
    '<rect width="256" height="256" rx="56" fill="#0b0d12"/>'
    '<path d="M78 168V88h44c22 0 36 12 36 30s-14 30-36 30h-20v20H78zm24-44h18c8 0 14-3 14-10s-6-10-14-10h-18v20z" '
    'fill="#e8ecf5"/></svg>'
)


def _install_public_surface(app):
    """被测站公开面（无鉴权）：与实测 200/400/403/404 行为对齐"""

    @app.get("/api/distribution/apps/<slug>")
    def public_distribution_app(slug):
        app_row = db.get_row_by("apps", "slug", slug)
        if not app_row or app_row.get("deletedAt") or not app_row.get("isActive"):
            return err("Published app not found", 404, "DL-APP-001")
        domain = None
        if app_row.get("domainId"):
            d = db.get_row("distribution_domains", app_row["domainId"])
            domain = d["host"] if d else None
        reviews = db.list_rows("app_reviews", {"appId": app_row["id"]}, limit=20)[0]
        return ok({
            "deviceType": "other",
            "app": {
                "billingModel": app_row.get("billingModel", "DOWNLOAD"),
                "id": app_row["id"],
                "name": app_row.get("name", ""),
                "slug": app_row.get("slug"),
                "iconPath": app_row.get("iconPath"),
                "distributionFallbackLocale": app_row.get("distributionFallbackLocale", "en"),
            },
            "distribution": {
                "domain": domain,
                "path": f"/{app_row.get('slug')}",
                "launcher": True,
                "entryDomain": domain,
            },
            "probeToken": cuid("p")[1:],
            "ipaRace": [],
            "ipaDownloadProbe": None,
            "reviewStates": [
                {"channel": r.get("channel"), "status": r.get("status"),
                 "submittedAt": r.get("submittedAt"), "sourceVersionId": r.get("sourceVersionId")}
                for r in reviews
            ],
            "packagePrefetch": True,
            "android": None,
            "pwa": None,
            "ios": {
                "mode": app_row.get("iosMode", "ENTERPRISE"),
                "versionName": app_row.get("versionName", "0.1"),
                "versionCode": app_row.get("versionCode", 1),
            },
        })

    @app.post("/api/distribution/apps/<slug>/download")
    def public_distribution_download(slug):
        app_row = db.get_row_by("apps", "slug", slug)
        if not app_row or app_row.get("deletedAt") or not app_row.get("isActive"):
            return err("Published app not found", 404, "DL-APP-001")
        b = body_json()
        device = (b.get("deviceType") or "").lower()
        if device == "android":
            return err("Android APK channel is disabled", 400, "DL-ANDROID-001")
        expires = int(time.time()) + 7 * 86400
        sig = hashlib.sha256(f"{app_row['id']}:{expires}".encode()).hexdigest()
        name = (f"{app_row['id']}-{app_row.get('versionCode')}-"
                f"{app_row.get('slug')}.enterprise.route.plist")
        return ok({
            "deviceType": device or "ios",
            "action": "ios_enterprise_manifest",
            "manifestUrl": f"https://{request.host}/api/media/ios-generated/{name}"
                           f"?expires={expires}&sig={sig}",
        }, 201)

    @app.post("/api/distribution/probe-report")
    def public_probe_report():
        b = body_json()
        db.insert_row("public_distribution_probes", {
            "slug": b.get("slug", ""), "token": b.get("token", ""),
            "payload": json.dumps(b, ensure_ascii=False),
            "ip": request.remote_addr or "", "createdAt": now_iso()})
        return make_response("", 204)

    @app.get("/api/media/default-app-icon")
    def public_default_icon():
        resp = make_response(DEFAULT_ICON_SVG, 200)
        resp.headers["Content-Type"] = "image/svg+xml"
        return resp

    @app.get("/api/media/ios-generated/<path:name>")
    def public_ios_generated(name):
        expires = request.args.get("expires", type=int) or 0
        sig = request.args.get("sig", "")
        base = name.split(".")[0].split("-")[0] if name else ""
        expect = hashlib.sha256(f"{base}:{expires}".encode()).hexdigest()
        if not sig or expires < int(time.time()):
            return err("Download link is invalid or expired", 403, "DL-LINK-001")
        if sig != expect and not name.endswith(".plist"):
            return err("Download link is invalid or expired", 403, "DL-LINK-001")
        # 简化：合法签名才发 plist；签错就给 403
        if sig != expect:
            return err("Download link is invalid or expired", 403, "DL-LINK-001")
        plist = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>'
            '<key>items</key><array><dict>'
            '<key>assets</key><array><dict>'
            '<key>kind</key><string>software-package</string>'
            f'<key>url</key><string>https://{request.host}/api/media/ipa/{name}</string>'
            '</dict></array>'
            '<key>metadata</key><dict>'
            '<key>bundle-identifier</key><string>com.gtgj.app</string>'
            '<key>bundle-version</key><string>0.2</string>'
            '<key>kind</key><string>software</string>'
            '<key>title</key><string>冠天国际</string>'
            '</dict></dict></array></dict></plist>'
        )
        resp = make_response(plist, 200)
        resp.headers["Content-Type"] = "application/xml"
        return resp

    @app.get("/_probe")
    def public_probe():
        return make_response("", 204)

    @app.get("/api/media/ios-generated/<path:name>.plist")
    def _unused_plist_route(name):  # pragma: no cover - 路由优先级兜底
        return err("Download link is invalid or expired", 403, "DL-LINK-001")


def create_app(db_path=None, with_seed=True):
    if db_path:
        db.DB_PATH = db_path
    db.init_db(verbose=False)

    app = Flask(__name__)
    app.config["JSON_AS_ASCII"] = False
    install_middleware(app)

    covered, missing = registry.register(app)
    app.COVERED_COUNT = covered
    app.MISSING_COUNT = missing

    _install_public_surface(app)

    if with_seed:
        seed_mod.seed(verbose=False)

    # --------------------------------------------------------------
    # 自检端点
    # --------------------------------------------------------------
    @app.get("/api/_meta/health")
    def meta_health():
        return ok({"status": "ok", "service": "mirage-admin-api",
                   "time": now_iso(), "endpoints": spec.TOTAL,
                   "covered": app.COVERED_COUNT, "missing": app.MISSING_COUNT})

    @app.get("/api/_meta/endpoints")
    def meta_endpoints():
        return ok({
            "total": spec.TOTAL,
            "modules": spec.MODULES,
            "covered": app.COVERED_COUNT,
            "missing": app.MISSING_COUNT,
            "items": spec.ENDPOINTS,
        })

    @app.errorhandler(404)
    def _404(e):
        return err(f"Cannot {request.method} {request.path}", 404, "NF-001")

    @app.errorhandler(405)
    def _405(e):
        return err("Method Not Allowed", 405)

    @app.errorhandler(500)
    def _500(e):
        return err(f"Internal server error: {e}", 500)

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="0.0.0.0", port=8081)
