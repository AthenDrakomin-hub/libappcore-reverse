#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirage/db.py — 对标被测服务端（NestJS + Prisma）的数据模型

实体来自 recon/api/endpoints.json 的 25 模块字段反推 + 141 个 page chunk 的字段读取，
表用 SQLite 落地（列名驼峰 → 下划线；JSON 字段以 TEXT 存 JSON 串）。
"""

import os
import json
import sqlite3
import time

DB_PATH = os.environ.get("MIRAGE_DB_PATH", os.path.join(os.path.dirname(__file__), "mirage.db"))

# ---------------------------------------------------------------------------
# 表定义：name -> (ddl_columns, indexes)
# id 一律 TEXT（cuid 风格），时间一律 TEXT ISO8601（与 Prisma DateTime 序列化一致）
# ---------------------------------------------------------------------------
TABLES = {
    "customers": (
        """
        id TEXT PRIMARY KEY,
        loginId TEXT UNIQUE,
        userName TEXT NOT NULL DEFAULT '',
        passwordHash TEXT NOT NULL DEFAULT '',
        note TEXT DEFAULT '',
        isActive INTEGER DEFAULT 1,
        channel TEXT DEFAULT 'DIRECT',
        billingModel TEXT DEFAULT 'DOWNLOAD',
        renewalCycle TEXT DEFAULT 'MONTHLY',
        renewalPriceInCents INTEGER DEFAULT 0,
        rules TEXT DEFAULT '{}',
        agentId TEXT,
        capabilities TEXT DEFAULT '{}',
        iosSigningCompressionOverride TEXT,
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        ["agentId"],
    ),
    "agents": (
        """
        id TEXT PRIMARY KEY,
        loginId TEXT UNIQUE,
        name TEXT NOT NULL DEFAULT '',
        passwordHash TEXT NOT NULL DEFAULT '',
        enabled INTEGER DEFAULT 1,
        balanceInCents INTEGER DEFAULT 0,
        customerQuota INTEGER DEFAULT 100,
        appMinimumPermission TEXT DEFAULT '{}',
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        [],
    ),
    "admin_users": (
        """
        id TEXT PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        passwordHash TEXT NOT NULL DEFAULT '',
        role TEXT DEFAULT 'admin',
        isActive INTEGER DEFAULT 1,
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "apps": (
        """
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL DEFAULT '',
        slug TEXT UNIQUE,
        iconPath TEXT DEFAULT '/api/media/default-app-icon',
        isActive INTEGER DEFAULT 1,
        billingModel TEXT DEFAULT 'DOWNLOAD',
        domainId TEXT,
        iosMode TEXT DEFAULT 'ENTERPRISE',
        versionName TEXT DEFAULT '0.1',
        versionCode INTEGER DEFAULT 1,
        iosPwaUrl TEXT DEFAULT '',
        expectedExpiresAt TEXT,
        distributionFallbackLocale TEXT DEFAULT 'en',
        ownerCustomerId TEXT,
        androidLimit INTEGER DEFAULT 0,
        e INTEGER DEFAULT 0,
        deletedAt TEXT,
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        ["ownerCustomerId", "slug"],
    ),
    "distribution_domains": (
        """
        id TEXT PRIMARY KEY,
        host TEXT UNIQUE NOT NULL,
        enabled INTEGER DEFAULT 1,
        isActive INTEGER DEFAULT 1,
        note TEXT DEFAULT '',
        sortOrder INTEGER DEFAULT 0,
        provider TEXT DEFAULT 'eo',
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        [],
    ),
    "distribution_domain_eo_jobs": (
        """
        id TEXT PRIMARY KEY,
        host TEXT,
        fingerprint TEXT,
        selectedPlanId TEXT,
        icpConfirmed INTEGER DEFAULT 0,
        status TEXT DEFAULT 'PENDING',
        createdAt TEXT NOT NULL
        """,
        ["host"],
    ),
    "distribution_onboarding_tasks": (
        """
        id TEXT PRIMARY KEY,
        host TEXT,
        status TEXT DEFAULT 'PENDING',
        snapshot TEXT DEFAULT '{}',
        request TEXT DEFAULT '{}',
        overrides TEXT DEFAULT '{}',
        quoteId TEXT,
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        ["host"],
    ),
    "distribution_probe_events": (
        """
        id TEXT PRIMARY KEY,
        host TEXT,
        ok INTEGER DEFAULT 1,
        ms INTEGER DEFAULT 0,
        createdAt TEXT NOT NULL
        """,
        ["host"],
    ),
    "app_reviews": (
        """
        id TEXT PRIMARY KEY,
        appId TEXT NOT NULL,
        appName TEXT DEFAULT '',
        slug TEXT DEFAULT '',
        channel TEXT DEFAULT 'IOS_ENTERPRISE',
        status TEXT DEFAULT 'PENDING',
        submittedAt TEXT NOT NULL,
        sourceVersionId TEXT,
        reason TEXT DEFAULT '',
        requiredOverride TEXT,
        decidedBy TEXT,
        decidedAt TEXT,
        createdAt TEXT NOT NULL
        """,
        ["appId"],
    ),
    "audit_logs": (
        """
        id TEXT PRIMARY KEY,
        userId TEXT,
        userName TEXT DEFAULT '',
        action TEXT NOT NULL,
        target TEXT DEFAULT '',
        detail TEXT DEFAULT '',
        ip TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["userId", "action"],
    ),
    "billing_accounts": (
        """
        id TEXT PRIMARY KEY,
        customerId TEXT UNIQUE,
        balanceInCents INTEGER DEFAULT 0,
        currency TEXT DEFAULT 'CNY',
        updatedAt TEXT NOT NULL
        """,
        [],
    ),
    "billing_transactions": (
        """
        id TEXT PRIMARY KEY,
        accountId TEXT,
        customerId TEXT,
        amountInCents INTEGER DEFAULT 0,
        type TEXT DEFAULT 'RECHARGE',
        requestId TEXT,
        note TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["customerId"],
    ),
    "certificate_check_logs": (
        """
        id TEXT PRIMARY KEY,
        kind TEXT DEFAULT 'ios',
        host TEXT DEFAULT '',
        result TEXT DEFAULT '',
        status TEXT DEFAULT 'OK',
        createdAt TEXT NOT NULL
        """,
        ["kind"],
    ),
    "ios_enterprise_certificates": (
        """
        id TEXT PRIMARY KEY,
        name TEXT DEFAULT '',
        serialNumber TEXT DEFAULT '',
        teamId TEXT DEFAULT '',
        expireAt TEXT,
        isActive INTEGER DEFAULT 1,
        note TEXT DEFAULT '',
        p12Path TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "ios_signing_managed_certificates": (
        """
        id TEXT PRIMARY KEY,
        name TEXT DEFAULT '',
        teamId TEXT DEFAULT '',
        serialNumber TEXT DEFAULT '',
        isActive INTEGER DEFAULT 1,
        expireAt TEXT,
        usageCount INTEGER DEFAULT 0,
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "ios_lock_activations": (
        """
        id TEXT PRIMARY KEY,
        udid TEXT DEFAULT '',
        deviceModel TEXT DEFAULT '',
        iosVersion TEXT DEFAULT '',
        lockStatus TEXT DEFAULT 'ACTIVE',
        activatedAt TEXT NOT NULL,
        lastHeartbeatAt TEXT
        """,
        ["udid"],
    ),
    "ios_lock_heartbeats": (
        """
        id TEXT PRIMARY KEY,
        udid TEXT DEFAULT '',
        ip TEXT DEFAULT '',
        issue TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["udid"],
    ),
    "mdm_push_certificates": (
        """
        id TEXT PRIMARY KEY,
        name TEXT DEFAULT '',
        topic TEXT DEFAULT '',
        isActive INTEGER DEFAULT 1,
        expireAt TEXT,
        p12Path TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "platform_settings": (
        """
        key TEXT PRIMARY KEY,
        value TEXT DEFAULT '{}',
        updatedAt TEXT NOT NULL
        """,
        [],
    ),
    "telegram_broadcasts": (
        """
        id TEXT PRIMARY KEY,
        title TEXT DEFAULT '',
        content TEXT DEFAULT '',
        status TEXT DEFAULT 'DRAFT',
        requestId TEXT DEFAULT '',
        targetCount INTEGER DEFAULT 0,
        sentCount INTEGER DEFAULT 0,
        failedCount INTEGER DEFAULT 0,
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        [],
    ),
    "telegram_broadcast_recipients": (
        """
        id TEXT PRIMARY KEY,
        broadcastId TEXT NOT NULL,
        chatId TEXT DEFAULT '',
        status TEXT DEFAULT 'PENDING',
        error TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["broadcastId"],
    ),
    "testflight_accounts": (
        """
        id TEXT PRIMARY KEY,
        appleId TEXT NOT NULL,
        password TEXT DEFAULT '',
        status TEXT DEFAULT 'ACTIVE',
        note TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "testflight_apps": (
        """
        id TEXT PRIMARY KEY,
        accountId TEXT,
        appStoreId TEXT DEFAULT '',
        bundleId TEXT DEFAULT '',
        name TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["accountId"],
    ),
    "testflight_builds": (
        """
        id TEXT PRIMARY KEY,
        testflightAppId TEXT,
        version TEXT DEFAULT '',
        buildNumber TEXT DEFAULT '',
        status TEXT DEFAULT 'PENDING',
        ipaPath TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["testflightAppId"],
    ),
    "testflight_invitations": (
        """
        id TEXT PRIMARY KEY,
        buildId TEXT DEFAULT '',
        recipient TEXT DEFAULT '',
        status TEXT DEFAULT 'SENT',
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "testflight_jobs": (
        """
        id TEXT PRIMARY KEY,
        kind TEXT DEFAULT 'UPLOAD',
        value TEXT DEFAULT '',
        status TEXT DEFAULT 'PENDING',
        result TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        [],
    ),
    "zsign_logs": (
        """
        id TEXT PRIMARY KEY,
        appId TEXT DEFAULT '',
        level TEXT DEFAULT 'INFO',
        message TEXT DEFAULT '',
        durationMs INTEGER DEFAULT 0,
        createdAt TEXT NOT NULL
        """,
        ["appId"],
    ),
    "login_locks": (
        """
        id TEXT PRIMARY KEY,
        username TEXT DEFAULT '',
        ip TEXT DEFAULT '',
        failedCount INTEGER DEFAULT 0,
        lockedUntil TEXT,
        createdAt TEXT NOT NULL
        """,
        ["username"],
    ),
    "disabled_accounts": (
        """
        id TEXT PRIMARY KEY,
        username TEXT DEFAULT '',
        reason TEXT DEFAULT '',
        disabledBy TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["username"],
    ),
    "sessions": (
        """
        id TEXT PRIMARY KEY,
        userId TEXT DEFAULT '',
        username TEXT DEFAULT '',
        role TEXT DEFAULT 'admin',
        ip TEXT DEFAULT '',
        userAgent TEXT DEFAULT '',
        createdAt TEXT NOT NULL,
        revokedAt TEXT
        """,
        ["userId"],
    ),
    "login_hosts": (
        """
        id TEXT PRIMARY KEY,
        host TEXT DEFAULT '',
        status TEXT DEFAULT 'ACTIVE',
        note TEXT DEFAULT '',
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL
        """,
        ["host"],
    ),
    "impersonation_codes": (
        """
        id TEXT PRIMARY KEY,
        code TEXT UNIQUE,
        customerId TEXT,
        createdBy TEXT,
        expiresAt TEXT,
        used INTEGER DEFAULT 0,
        createdAt TEXT NOT NULL
        """,
        ["code"],
    ),
    "public_distribution_probes": (
        """
        id TEXT PRIMARY KEY,
        slug TEXT DEFAULT '',
        token TEXT DEFAULT '',
        payload TEXT DEFAULT '{}',
        ip TEXT DEFAULT '',
        createdAt TEXT NOT NULL
        """,
        ["slug"],
    ),
}


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(verbose=True):
    conn = get_db()
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except Exception:
        pass
    cur = conn.cursor()
    for name, (cols, indexes) in TABLES.items():
        cur.execute(f"CREATE TABLE IF NOT EXISTS {name} ({cols})")
        for idx in indexes:
            cur.execute(f"CREATE INDEX IF NOT EXISTS idx_{name}_{idx} ON {name}({idx})")
    conn.commit()
    conn.close()
    if verbose:
        print(f"[mirage] 数据库就绪: {DB_PATH}（{len(TABLES)} 张表）")


# ---------------------------------------------------------------------------
# 通用访问层
# ---------------------------------------------------------------------------
def _row(r):
    return dict(r) if r is not None else None


_CAMEL_CACHE = {}


def _camel(table, key):
    """snake_case 列名 → camelCase 字段名（与前端/Prisma 输出对齐）"""
    cache = _CAMEL_CACHE.setdefault(table, {})
    if key in cache:
        return cache[key]
    parts = key.split("_")
    out = parts[0] + "".join(p.capitalize() for p in parts[1:])
    cache[key] = out
    return out


def _snake(key):
    out = []
    for ch in key:
        if ch.isupper():
            out.append("_")
            out.append(ch.lower())
        else:
            out.append(ch)
    return "".join(out)


def row_out(table, r):
    """DB 行 → API 输出对象（列名本身就是 camelCase；把 isActive/enabled 还原成布尔）"""
    if r is None:
        return None
    d = {}
    for k in r.keys():
        d[k] = r[k]
    # bool 字段：SQLite 里是 0/1
    for b in ("isActive", "enabled", "icpConfirmed", "ok"):
        if b in d and d[b] in (0, 1):
            d[b] = bool(d[b])
    return d


def list_rows(table, filters=None, order_by="createdAt", descending=True,
              limit=100, offset=0):
    conn = get_db()
    where = []
    params = []
    for k, v in (filters or {}).items():
        if v is None:
            continue
        col = k
        if isinstance(v, bool):
            v = 1 if v else 0
        if isinstance(v, dict) and "like" in v:
            where.append(f"{col} LIKE ?")
            params.append(f"%{v['like']}%")
        else:
            where.append(f"{col} = ?")
            params.append(v)
    cols = _columns(table)
    if order_by not in cols:
        order_by = "id" if "id" in cols else ("key" if "key" in cols else "rowid")
    order_col = order_by
    sql = f"SELECT * FROM {table}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += f" ORDER BY {order_col} {'DESC' if descending else 'ASC'} LIMIT ? OFFSET ?"
    params += [limit, offset]
    rows = [row_out(table, r) for r in conn.execute(sql, params).fetchall()]
    total = conn.execute(
        f"SELECT COUNT(*) FROM {table}" + (" WHERE " + " AND ".join(where) if where else ""),
        params[:-2],
    ).fetchone()[0]
    conn.close()
    return rows, total


def count_rows(table, filters=None):
    conn = get_db()
    where, params = [], []
    for k, v in (filters or {}).items():
        if v is None:
            continue
        col = k
        if isinstance(v, bool):
            v = 1 if v else 0
        where.append(f"{col} = ?")
        params.append(v)
    sql = f"SELECT COUNT(*) FROM {table}" + (" WHERE " + " AND ".join(where) if where else "")
    n = conn.execute(sql, params).fetchone()[0]
    conn.close()
    return n


def get_row(table, rid):
    conn = get_db()
    r = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (rid,)).fetchone()
    conn.close()
    return row_out(table, r)


def get_row_by(table, col, val):
    conn = get_db()
    r = conn.execute(f"SELECT * FROM {table} WHERE {col} = ?", (val,)).fetchone()
    conn.close()
    return row_out(table, r)


def insert_row(table, data, default_id=True):
    d = dict(data)
    if default_id and "id" not in d:
        from .common import cuid
        d["id"] = cuid("c")
    now = d.get("createdAt") or _iso()
    cols_def = TABLES[table][0]
    # 只保留表里存在的列
    existing = _columns(table)
    row = {}
    for k, v in d.items():
        col = k
        if col not in existing:
            continue
        row[col] = _to_db(v)
    if "createdAt" in existing and "createdAt" not in row:
        row["createdAt"] = now
    if "updatedAt" in existing and "updatedAt" not in row:
        row["updatedAt"] = now
    keys = ", ".join(row.keys())
    q = ", ".join("?" for _ in row)
    conn = get_db()
    conn.execute(f"INSERT INTO {table} ({keys}) VALUES ({q})", list(row.values()))
    conn.commit()
    conn.close()
    if "id" in row:
        return get_row(table, row["id"])
    if "key" in row:
        return get_row_by(table, "key", row["key"])
    return dict(row)


def update_row(table, rid, data):
    existing = _columns(table)
    row = {}
    for k, v in data.items():
        col = k
        if col not in existing or col in ("id", "createdAt"):
            continue
        row[col] = _to_db(v)
    if "updatedAt" in existing and "updatedAt" not in row:
        row["updatedAt"] = _iso()
    if not row:
        return get_row(table, rid)
    sets = ", ".join(f"{k} = ?" for k in row)
    conn = get_db()
    conn.execute(f"UPDATE {table} SET {sets} WHERE id = ?", list(row.values()) + [rid])
    conn.commit()
    conn.close()
    return get_row(table, rid)


def delete_row(table, rid):
    conn = get_db()
    cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (rid,))
    conn.commit()
    affected = cur.rowcount
    conn.close()
    return affected


def _columns(table):
    conn = get_db()
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    conn.close()
    return cols


def _to_db(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, bool):
        return 1 if v else 0
    return v


def _iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + ".000Z"
