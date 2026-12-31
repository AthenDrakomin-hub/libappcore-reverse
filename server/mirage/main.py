#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mirage/main.py — 启动入口

用法：
  python3 -m mirage.main -p 8081
  python3 -m mirage.main --init-db          # 只初始化数据库 + seed
  python3 -m mirage.main --check            # 打印端点覆盖情况后退出
"""
import sys
import argparse

from . import db, spec, registry, seed as seed_mod


def main():
    ap = argparse.ArgumentParser(description="mirage 管理面 API 重建服务")
    ap.add_argument("-H", "--host", default="0.0.0.0")
    ap.add_argument("-p", "--port", type=int, default=8081)
    ap.add_argument("--db", default=None, help="SQLite 路径（默认 server/mirage/mirage.db）")
    ap.add_argument("--init-db", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    if args.db:
        db.DB_PATH = args.db
    db.init_db()

    if args.init_db:
        seed_mod.seed()
        print("[mirage] init 完成")
        return

    covered, missing = registry.verify_coverage()
    print(f"[mirage] 端点覆盖: {len(covered)}/{spec.TOTAL}, 缺 {len(missing)}")
    for ep in missing:
        print("  MISSING:", ep["method"], ep["path"])

    if args.check:
        return

    seed_mod.seed()
    from .app import create_app
    app = create_app()
    print(f"[mirage] 监听 http://{args.host}:{args.port}  (admin/admin123, agent01/agent123, customer01/customer123)")
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)


if __name__ == "__main__":
    main()
