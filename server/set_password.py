#!/usr/bin/env python3
"""set_password.py —— 改密 CLI（PBKDF2），同时可强制该用户全部已签发 token 下线

用法（服务器上，用 systemd 的 EnvironmentFile 提供 DB_PATH）：
  set -a; . /opt/appcore/.env; set +a
  /opt/appcore/venv/bin/python /opt/appcore/set_password.py admin
      → 不改参数就生成 24 位随机强口令，打印到终端（只显示一次）
  /opt/appcore/venv/bin/python /opt/appcore/set_password.py admin 'My#StrongPass2027'
  /opt/appcore/venv/bin/python /opt/appcore/set_password.py admin --revoke-tokens
      → 改密并撤销该用户所有已签发 token（改密后自动下线）

本地：
  DB_PATH=/path/appcore.db python server/set_password.py admin
"""

import os
import sys
import argparse
import secrets
import string

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import database  # noqa: E402

ALPHABET = string.ascii_letters + string.digits + "!@#$%^&*-_=+"


def gen_password(n: int = 24) -> str:
    # 保证四类字符都出现
    while True:
        pw = "".join(secrets.choice(ALPHABET) for _ in range(n))
        if (any(c.islower() for c in pw) and any(c.isupper() for c in pw)
                and any(c.isdigit() for c in pw)
                and any(not c.isalnum() for c in pw)):
            return pw


def main():
    ap = argparse.ArgumentParser(description="appcore 改密 CLI")
    ap.add_argument("username")
    ap.add_argument("password", nargs="?", default=None, help="不给 → 自动生成 24 位随机口令")
    ap.add_argument("--length", type=int, default=24)
    ap.add_argument("--revoke-tokens", action="store_true", help="撤销该用户全部已签发 token")
    ap.add_argument("--quiet", action="store_true", help="不打印口令（只提示已改）")
    args = ap.parse_args()

    user = database.get_user_by_username(args.username)
    if not user:
        print(f"[!] 用户不存在: {args.username}")
        sys.exit(2)

    pw = args.password or gen_password(args.length)
    if len(pw) < 8:
        print("[!] 口令太短（至少 8 位）")
        sys.exit(2)

    ok = database.set_password(args.username, pw)
    if not ok:
        print("[!] 改密失败（UPDATE 影响 0 行）")
        sys.exit(1)

    if args.revoke_tokens:
        database.revoke_user_tokens(user["id"])
        print(f"[+] 已撤销 {args.username} 的全部已签发 token")

    print(f"[+] 已改密: {args.username}")
    if not args.quiet:
        print(f"    NEW_PASSWORD={pw}")
    print(f"    DB_PATH={database.DB_PATH}")
    print("    提示: 之前登录的会话是否失效取决于是否加了 --revoke-tokens")


if __name__ == "__main__":
    main()
