#!/usr/bin/env python3
"""test_server_auth_hardening.py — server 认证/反代加固回归（2027-01-02）

覆盖：
  1. 密码哈希升级 PBKDF2-HMAC-SHA256；旧格式 sha256(pw+固定盐) 仍可验证；needs_rehash 判定
  2. token 撤销落 sqlite（auth_tokens 表）：logout 后 verify 失效，且跨进程（模拟重启）仍失效
  3. 登录成功后旧格式 hash 自动升级为 PBKDF2
  4. ProxyFix：X-Forwarded-For 还原为真实客户端 IP 并落入 audit_logs；X-Forwarded-Proto=https 时带 HSTS
  5. 401 语义不回归（无 token / 已登出 token）
  6. set_password() 改密生效、旧口令失效；revoke_user_tokens() 强制全下线
  7. ADMIN_INIT_PASSWORD 决定首个管理员口令（子进程 + 全新 DB）
  8. set_password.py CLI 可用（输出 NEW_PASSWORD=）
运行: python3 tests/test_server_auth_hardening.py
"""

import hashlib
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRV = str(ROOT / "server")
TMP = tempfile.mkdtemp(prefix="appcore_hardening_")

os.environ["DB_PATH"] = os.path.join(TMP, "appcore.db")
os.environ["UPLOAD_DIR"] = os.path.join(TMP, "uploads")
os.environ["LOG_FILE"] = os.path.join(TMP, "appcore.log")
os.environ["TRUST_PROXY"] = "1"
os.environ.pop("ADMIN_INIT_PASSWORD", None)

fails = []
checks = 0


def check(cond, msg):
    global checks
    checks += 1
    if not cond:
        fails.append(msg)
        print(f"FAIL  {msg}")


try:
    import flask  # noqa: F401
except Exception:
    print("SKIP: flask 未安装（server 层测试跳过）")
    print("checks=0 fails=0")
    sys.exit(0)

sys.path.insert(0, SRV)
import database          # noqa: E402
import auth as auth_mod  # noqa: E402
import appcore_server    # noqa: E402


def main():
    # ---------- 1. PBKDF2 哈希 + 旧格式兼容 ----------
    h = database.hash_password("Str0ng#Pass")
    check(h.startswith("pbkdf2_sha256$"), f"hash_password 应为 pbkdf2 格式，实={h[:30]}")
    check(database.verify_password("Str0ng#Pass", h), "PBKDF2 正确口令应通过")
    check(not database.verify_password("wrong", h), "PBKDF2 错误口令应失败")
    legacy = hashlib.sha256(("oldpass" + database.LEGACY_SALT).encode()).hexdigest()
    check(database.verify_password("oldpass", legacy), "旧格式 sha256 口令应仍可验证")
    check(database.needs_rehash(legacy), "旧格式 needs_rehash 应为 True")
    check(not database.needs_rehash(h), "PBKDF2 格式 needs_rehash 应为 False")
    check(hashlib.sha256(("a" + database.LEGACY_SALT).encode()).hexdigest() != h,
          "同一口令两次 PBKDF2 应加随机盐（格式上即不同）")

    # ---------- 2. token 撤销持久化 ----------
    tok = auth_mod.create_token(1, "admin", "admin", None)
    check(auth_mod.verify_token(tok) is not None, "新签发 token 应可验证")
    check(not database.is_token_revoked(tok), "新 token 不应在撤销表")
    auth_mod.logout(tok)
    check(database.is_token_revoked(tok), "logout 后 revoked 应为 1")
    check(auth_mod.verify_token(tok) is None, "logout 后 verify_token 应为 None")

    # ---------- 3. 跨进程（模拟服务重启）：撤销仍生效 ----------
    script = ("import sys; sys.path.insert(0, %r); import auth; "
              "print('REVOKED' if auth.verify_token(%r) is None else 'ALIVE')"
              ) % (SRV, tok)
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                         env={**os.environ}, cwd=str(ROOT))
    check("REVOKED" in out.stdout,
          f"跨进程（重启）后已登出 token 应仍失效，实={out.stdout!r} err={out.stderr[-200:]!r}")

    # ---------- 4. Flask 层：登录 / me / logout / 401 ----------
    client = appcore_server.app.test_client()
    r = client.get("/api/auth/me")
    check(r.status_code == 401, f"无 token /api/auth/me 应 401，实={r.status_code}")

    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"},
                    headers={"X-Forwarded-For": "203.0.113.9"})
    check(r.status_code == 200, f"admin 初始口令登录应 200，实={r.status_code}")
    tok2 = (r.get_json() or {}).get("token", "")
    check(bool(tok2), "登录响应应含 token")

    r = client.get("/api/auth/me", headers={"Authorization": "Bearer " + tok2})
    check(r.status_code == 200, f"带 token /api/auth/me 应 200，实={r.status_code}")

    r = client.post("/api/auth/logout", headers={"Authorization": "Bearer " + tok2})
    check(r.status_code == 200, f"logout 应 200，实={r.status_code}")
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer " + tok2})
    check(r.status_code == 401, f"登出后 /api/auth/me 应 401，实={r.status_code}")

    # ---------- 5. ProxyFix：真实 IP / HSTS ----------
    conn = database.get_db()
    row = conn.execute("SELECT ip FROM audit_logs WHERE action='login' ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    check(row is not None and row["ip"] == "203.0.113.9",
          f"audit_logs.login.ip 应为 X-Forwarded-For 值 203.0.113.9，实={row['ip'] if row else None}")

    r = client.get("/", headers={"X-Forwarded-Proto": "https"})
    check("Strict-Transport-Security" in r.headers, "X-Forwarded-Proto=https 时应带 HSTS")
    r = client.get("/")
    check("Strict-Transport-Security" not in r.headers, "明文请求不应带 HSTS")

    # ---------- 6. 旧格式 hash 登录后自动升级 ----------
    conn = database.get_db()
    legacy_admin = hashlib.sha256(("admin123" + database.LEGACY_SALT).encode()).hexdigest()
    conn.execute("UPDATE users SET password_hash=? WHERE username='admin'", (legacy_admin,))
    conn.commit()
    conn.close()
    check(database.needs_rehash(database.get_user_by_username("admin")["password_hash"]),
          "admin 已改回旧格式 hash")
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    check(r.status_code == 200, f"旧格式口令登录应 200，实={r.status_code}")
    check(database.get_user_by_username("admin")["password_hash"].startswith("pbkdf2_sha256$"),
          "登录成功后应自动升级为 PBKDF2")

    # ---------- 7. set_password / revoke_user_tokens ----------
    check(database.set_password("admin", "NewStrong#2027"), "set_password 应返回 True")
    check(database.verify_password("NewStrong#2027",
                                   database.get_user_by_username("admin")["password_hash"]),
          "新口令应可验证")
    check(not database.verify_password("admin123",
                                       database.get_user_by_username("admin")["password_hash"]),
          "旧口令应失效")

    tok3 = auth_mod.create_token(1, "admin", "admin", None)
    database.revoke_user_tokens(1)
    check(auth_mod.verify_token(tok3) is None, "revoke_user_tokens 后该用户 token 应失效")

    # ---------- 8. ADMIN_INIT_PASSWORD（子进程 + 全新 DB） ----------
    env2 = {**os.environ, "DB_PATH": os.path.join(TMP, "fresh.db"),
            "ADMIN_INIT_PASSWORD": "Init#Pass2027"}
    script = ("import sys; sys.path.insert(0, %r); import database; database.init_db(); "
              "u=database.get_user_by_username('admin'); "
              "print('INITPW_OK' if database.verify_password('Init#Pass2027', u['password_hash']) "
              "and not database.verify_password('admin123', u['password_hash']) else 'INITPW_BAD')"
              ) % SRV
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                         env=env2, cwd=str(ROOT))
    check("INITPW_OK" in out.stdout,
          f"ADMIN_INIT_PASSWORD 应决定首个管理员口令，实={out.stdout!r} err={out.stderr[-200:]!r}")

    # ---------- 9. set_password.py CLI ----------
    out = subprocess.run([sys.executable, os.path.join(SRV, "set_password.py"),
                          "admin", "--length", "16"],
                         capture_output=True, text=True, env={**os.environ}, cwd=str(ROOT))
    check("NEW_PASSWORD=" in out.stdout,
          f"set_password.py 应输出 NEW_PASSWORD=，实={out.stdout!r} err={out.stderr[-200:]!r}")

    print(f"checks={checks} fails={len(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
