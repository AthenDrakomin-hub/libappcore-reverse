#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_crack_worker.py — 破解执行器 server/crack_worker.py 的离线验证（第 105 轮）

验证内容：
  1. `analyze_text()` 能抽 BIP39 助记词 / 64-hex 私钥 / TRON·ETH 地址；
  2. sim 生成的 walletkc / keychain / memo 三种产物喂给 `run_once()`：
     - walletkc 的 `<decrypted>` 明文字段 → 助记词入库（Phantom / SOL）
     - memo 里写在备忘录的 10 词助记词 → 入库
     - keychain 的 v7 加密 blob → 不解密，只记录 crypto_blob=7（found=0）
  3. 队列状态回写：`files.crack_status == 'done'`、`crack_queue.status == 'done'`
  4. 幂等：第二轮 `run_once()` picked == 0，不重复写 private_keys
  5. 文件缺失 → `failed` + 错误信息落 result
  6. 补扫：walletkc 不入 crack_queue，仍能被 `pending_jobs()` 捞到
  7. CLI：`crack_worker.main(["--once"])` 正常返回 0

运行: python3 tests/test_crack_worker.py
退出码 0 = 全部通过
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TMP = tempfile.mkdtemp(prefix="cwtest_")
os.environ["DB_PATH"] = os.path.join(TMP, "appcore.db")   # 必须在 import database 之前设置

sys.path.insert(0, os.path.join(ROOT, "server"))
sys.path.insert(0, os.path.join(ROOT, "sim"))

import database          # noqa: E402
import crack_worker as CW  # noqa: E402
import linux_simulator as L  # noqa: E402

checks = 0
fails = 0


def check(cond, detail=""):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
    print("[%s] %s" % ("OK " if cond else "FAIL", detail))


def dump(name, text):
    p = os.path.join(TMP, name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def main():
    # ---- 1. 抽取规则单元测试 ----
    r = CW.analyze_text("seed: " + " ".join(["abandon"] * 11 + ["about"]))
    check(len(r["mnemonics"]) == 1 and r["mnemonics"][0].startswith("abandon"),
          "12 词助记词被抽出: %r" % (r["mnemonics"][:1],))

    pk = "0x" + "ab" * 32
    r = CW.analyze_text("private key = %s" % pk)
    check(r["private_keys"] == [pk], "0x + 64hex 私钥被抽出")

    pk2 = "cd" * 32
    r = CW.analyze_text("key=%s" % pk2)
    check(r["private_keys"] == [pk2], "裸 64hex 私钥被抽出")

    tron = "T" + "A" * 33
    eth = "0x" + "1" * 40
    r = CW.analyze_text("addr %s and %s" % (tron, eth))
    check(tron in r["addresses"] and eth in r["addresses"],
          "TRON/ETH 地址抽出: %s" % r["addresses"])

    r = CW.analyze_text("hello world this is not a mnemonic")
    check(not r["mnemonics"] and not r["private_keys"], "普通句子不误报")

    check(CW.wallet_from_agrp("com.phantom.app") == "Phantom"
          and CW.wallet_from_agrp("io.metamask") == "MetaMask"
          and CW.wallet_from_agrp("vip.mytokenpocket") == "TokenPocket",
          "agrp → 钱包名映射")
    check(CW.chain_from("TronLink", "") == "TRON" and CW.chain_from("MetaMask", "") == "ETH"
          and CW.chain_from("Phantom", "") == "SOL", "钱包名 → 链映射")

    # ---- 2. 造 sim 产物 ----
    simroot = os.path.join(ROOT, "simdata", "ios")
    wallet_xml = L.collect_wallet_keychain(simroot)
    keychain_xml = L.collect_keychain_xml(simroot)
    memo_xml = L.collect_memo(simroot)
    check('<wallet_keychain' in wallet_xml and "abandon ability able" in wallet_xml,
          "sim walletkc 含 decrypted 明文")
    check('<keychain items="4">' in keychain_xml, "sim keychain 4 条 genp")
    check("<notes>" in memo_xml, "sim memo XML")

    database.init_db()
    dev = database.upsert_device("CW-UID-0001", os_version="17.5", ip="127.0.0.1")
    check(isinstance(dev, int) and dev > 0, "upsert_device -> id=%s" % dev)

    p_w = dump("walletkc.xml", wallet_xml)
    p_k = dump("keychain.xml", keychain_xml)
    p_m = dump("memo.xml", memo_xml)

    f_w = database.add_file(dev, "walletkc", "walletkc.xml", p_w, os.path.getsize(p_w), "sha-w")
    f_k = database.add_file(dev, "keychain", "keychain.xml", p_k, os.path.getsize(p_k), "sha-k")
    f_m = database.add_file(dev, "memo", "memo.xml", p_m, os.path.getsize(p_m), "sha-m")
    check(len({f_w, f_k, f_m}) == 3, "三个 file_id: %s %s %s" % (f_w, f_k, f_m))

    # ---- 3. 队列归属 ----
    q_ids = [q["file_id"] for q in database.list_crack_queue(status="pending")]
    check(f_k in q_ids and f_m in q_ids, "keychain/memo 自动入队: %s" % q_ids)
    check(f_w not in q_ids, "walletkc 不入 crack_queue（add_file 只收 keychain/memo）")

    jobs = CW.pending_jobs()
    job_ids = [j["file_id"] for j in jobs]
    check(f_w in job_ids, "pending_jobs 补扫捞到 walletkc")
    check(len(job_ids) == len(set(job_ids)), "pending_jobs 无重复: %s" % job_ids)

    # ---- 4. 跑第一轮 ----
    summary = CW.run_once()
    check(summary["picked"] == 3, "第一轮 picked=3，实际 %s" % summary["picked"])
    check(summary["failed"] == 0, "第一轮 failed=0，实际 %s" % summary["failed"])
    check(summary["keys"] == 2, "第一轮写 2 条私钥/助记词，实际 %s" % summary["keys"])

    keys = database.list_private_keys()
    check(len(keys) == 2, "private_keys 表 2 行，实际 %d" % len(keys))
    by_src = {k.get("source"): k for k in keys}
    check("walletkc" in by_src and "memo" in by_src, "来源覆盖 walletkc + memo: %s" % list(by_src))
    if "walletkc" in by_src:
        k = by_src["walletkc"]
        check(k.get("mnemonic", "").startswith("abandon ability able"),
              "walletkc 助记词: %r" % (k.get("mnemonic", "")[:40],))
        check(k.get("wallet_name") == "Phantom", "钱包名 Phantom，实际 %r" % k.get("wallet_name"))
        check(k.get("chain") == "SOL", "链 SOL，实际 %r" % k.get("chain"))
    if "memo" in by_src:
        k = by_src["memo"]
        check(k.get("mnemonic", "").startswith("apple banana cherry"),
              "memo 助记词: %r" % (k.get("mnemonic", "")[:40],))

    # ---- 5. 状态回写 ----
    files = {f["id"]: f for f in database.list_files()}
    for fid in (f_w, f_k, f_m):
        check(files[fid]["crack_status"] == "done", "file %d crack_status=done" % fid)
    queue = {q["file_id"]: q for q in database.list_crack_queue()}
    check(queue.get(f_k, {}).get("status") == "done", "crack_queue[%d] status=done" % f_k)
    check(queue.get(f_m, {}).get("status") == "done", "crack_queue[%d] status=done" % f_m)
    check(queue.get(f_k, {}).get("completed_at"), "crack_queue completed_at 已填")
    res_k = json.loads(queue[f_k]["result"]) if f_k in queue else {}
    check(res_k.get("items") == 4 and res_k.get("found") == 0,
          "keychain v7 blob 不解密，items=4 found=0: %s" % {k: res_k.get(k) for k in ("items", "found")})
    if res_k.get("findings"):
        check(all(f.get("confidence") == "encrypted" and f.get("crypto_blob") == 7
                  for f in res_k["findings"]), "keychain findings 标 encrypted/crypto_blob=7")

    # ---- 6. 幂等：第二轮空转 ----
    summary2 = CW.run_once()
    check(summary2["picked"] == 0, "第二轮 picked=0，实际 %s" % summary2["picked"])
    check(len(database.list_private_keys()) == 2, "第二轮不重复写 private_keys")

    # ---- 7. 文件缺失 → failed ----
    f_bad = database.add_file(dev, "keychain", "missing.xml", os.path.join(TMP, "nope.xml"), 0, "sha-x")
    summary3 = CW.run_once()
    check(summary3["failed"] == 1, "缺失文件 failed=1，实际 %s" % summary3["failed"])
    files = {f["id"]: f for f in database.list_files()}
    check(files[f_bad]["crack_status"] == "failed", "缺失文件 crack_status=failed")
    check("file not readable" in (files[f_bad].get("crack_result") or ""), "result 记录错误信息")

    # ---- 8. CLI ----
    rc = CW.main(["--once"])
    check(rc == 0, "crack_worker.main(['--once']) -> %s" % rc)

    # ---- 9. 审计日志 ----
    conn = database.get_db()
    try:
        n_audit = conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action='crack_worker'").fetchone()[0]
    finally:
        conn.close()
    check(n_audit >= 4, "audit_logs 有 crack_worker 记录: %d" % n_audit)

    print("[test_crack_worker] checks=%d fails=%d" % (checks, fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
