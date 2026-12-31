#!/usr/bin/env python3
"""
sim/simenv.py — 构造一套"仿 iOS 沙盒"数据环境，供 1337 端口模拟器在 Linux 上跑通全部采集命令。

生成目录结构（默认 simdata/ios/）：
  var/mobile/Library/Notes/notes.sqlite                     备忘录 (ZNOTE)
  var/mobile/Library/SMS/sms.db                              短信 (message)
  var/mobile/Library/AddressBook/AddressBook.sqlitedb        通讯录 (ABPerson/ABMultiValue)
  var/mobile/Library/Caches/locationd/                       位置缓存目录 + clients.plist
  var/mobile/Containers/Data/Application/<UUID>/             应用容器（metadata.plist 标识 bundle id）
  private/var/Keychains/keychain-2.db                        钥匙串（genp + metadatakeys）
  private/var/Keychains/classkeys.json                       第1层 class_key（模拟 AKS 已解出）

keychain-2.db 的 genp.data 采用样本里的 v7 blob 布局（见 WalletKeychainExtractor::ParseWalletBlob）：
  [0..3]   version = 7 (BE)
  [4..7]   0
  [8..11]  keyclass (BE, 1..6)
  [12..15] wrapped_len (BE)
  [16..16+wrapped_len) wrapped_key = RFC3394(per_row_key, KEK=class_key)
  next 16  IV
  next 16  GCM tag
  rest     ciphertext = AES-256-GCM(per_row_key, iv, plaintext)
"""
import json
import os
import plistlib
import sqlite3
import struct
import uuid

from aesgcm import aes_key_wrap, gcm_encrypt


# ---------------------------------------------------------------------------
# 基础表结构
# ---------------------------------------------------------------------------

def _mk(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        os.remove(path)
    return sqlite3.connect(path)


def _build_notes(root):
    db = _mk(os.path.join(root, "var/mobile/Library/Notes/notes.sqlite"))
    c = db.cursor()
    c.execute("CREATE TABLE ZNOTE (Z_PK INTEGER PRIMARY KEY, ZTITLE TEXT, ZSNIPPET TEXT, ZMODIFICATIONDATE REAL)")
    rows = [
        (1, "交易所备份助记词", "apple banana cherry delta echo foxtrot golf hotel india juliet", 1700000001.0),
        (2, "银行卡信息", "6222 **** **** 1234 有效期 09/28 CVV 321", 1700000002.0),
        (3, "VPN 账号", "user=office02 pass=Summer2024!", 1700000003.0),
    ]
    c.executemany("INSERT INTO ZNOTE VALUES (?,?,?,?)", rows)
    db.commit()
    db.close()


def _build_sms(root):
    db = _mk(os.path.join(root, "var/mobile/Library/SMS/sms.db"))
    c = db.cursor()
    c.execute("CREATE TABLE message (ROWID INTEGER PRIMARY KEY, address TEXT, text TEXT, date INTEGER, "
              "is_from_me INTEGER, service TEXT)")
    rows = [
        (1, "+966500000001", "您的验证码 482913，5 分钟内有效", 1700000100, 0, "SMS"),
        (2, "+966500000002", "USDT 地址 TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE 请核对", 1700000200, 1, "iMessage"),
    ]
    c.executemany("INSERT INTO message VALUES (?,?,?,?,?,?)", rows)
    db.commit()
    db.close()


def _build_contacts(root):
    db = _mk(os.path.join(root, "var/mobile/Library/AddressBook/AddressBook.sqlitedb"))
    c = db.cursor()
    c.execute("CREATE TABLE ABPerson (ROWID INTEGER PRIMARY KEY, First TEXT, Last TEXT)")
    c.execute("CREATE TABLE ABMultiValue (UID INTEGER PRIMARY KEY, record_id INTEGER, property INTEGER, value TEXT)")
    c.executemany("INSERT INTO ABPerson VALUES (?,?,?)", [
        (1, "Ahmed", "Al-Farsi"),
        (2, "Wei", "Zhang"),
    ])
    c.executemany("INSERT INTO ABMultiValue VALUES (?,?,?,?)", [
        (1, 1, 3, "+966500000001"),
        (2, 1, 4, "ahmed@example.test"),
        (3, 2, 3, "+8613800000000"),
    ])
    db.commit()
    db.close()


def _build_location(root):
    d = os.path.join(root, "var/mobile/Library/Caches/locationd")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "clients.plist"), "wb") as f:
        plistlib.dump({"com.example.demo": {"Authorized": True, "BundleId": "com.example.demo"}}, f, fmt=plistlib.FMT_XML)
    for name in ("cache_0.db", "cache_1.db", "localcache.db"):
        with open(os.path.join(d, name), "wb") as f:
            f.write(b"SQLite format 3\x00" + os.urandom(64))


WALLET_APPS = [
    ("com.phantom.app", "Phantom"),
    ("io.metamask", "MetaMask"),
    ("vip.mytokenpocket", "TokenPocket"),
    ("com.example.demo", "Demo App"),
]


def _build_containers(root):
    base = os.path.join(root, "var/mobile/Containers/Data/Application")
    os.makedirs(base, exist_ok=True)
    made = {}
    for bundle, label in WALLET_APPS:
        cid = str(uuid.uuid5(uuid.NAMESPACE_DNS, bundle)).upper()
        cdir = os.path.join(base, cid)
        os.makedirs(os.path.join(cdir, "Documents"), exist_ok=True)
        os.makedirs(os.path.join(cdir, "Library", "Caches"), exist_ok=True)
        meta = {
            "MCMMetadataIdentifier": bundle,
            "MCMMetadataContentClass": 1,
            "MCMMetadataInfo": {"MCMMetadataIdentifier": bundle},
        }
        with open(os.path.join(cdir, ".com.apple.mobile_container_manager.metadata.plist"), "wb") as f:
            plistlib.dump(meta, f, fmt=plistlib.FMT_XML)
        # 钱包 App 的 Documents 里塞一个 keystore 文件（CollectWallet 会统计 Documents 目录大小/存在）
        with open(os.path.join(cdir, "Documents", "wallet.dat"), "wb") as f:
            f.write(b"\x00" * 128 + label.encode())
        made[bundle] = cid
    # 普通 App 也放一个 .app/Info.plist（CacheSync 扫描用）
    demo = os.path.join(base, made["com.example.demo"], ".app")
    os.makedirs(demo, exist_ok=True)
    with open(os.path.join(demo, "Info.plist"), "wb") as f:
        plistlib.dump({"CFBundleIdentifier": "com.example.demo",
                       "CFBundleShortVersionString": "1.2.3"}, f, fmt=plistlib.FMT_XML)
    return made


# ---------------------------------------------------------------------------
# keychain-2.db：genp + metadatakeys + v7 blob
# ---------------------------------------------------------------------------

WALLET_ENTRIES = [
    # agrp, acct, svce, plaintext(明文), keyclass
    ("com.phantom.app", "phantom-mnemonic", "phantom.wallet.key",
     "abandon ability able about above absent absorb abstract absurd abuse access accident", 5),
    ("io.metamask", "metamask-vault", "metamask.vault",
     '{"data":"eyJkYXRhIjoi","iv":"00000000000000000000000000000000","salt":"00112233445566778899aabbccddeeff"}', 5),
    ("com.tronlink.wallet", "tronlink-seed", "tronlink.seed",
     "tron mnemonic seed words here", 5),
    ("com.example.demo", "demo-token", "demo.service", "not-a-wallet-token", 5),
]


def _build_keychain(root, classkey_seed=b"SLB-SIM-CLASS-KEY-0000000000000000"):
    kdir = os.path.join(root, "private/var/Keychains")
    os.makedirs(kdir, exist_ok=True)
    dbpath = os.path.join(kdir, "keychain-2.db")
    if os.path.exists(dbpath):
        os.remove(dbpath)
    db = sqlite3.connect(dbpath)
    c = db.cursor()
    c.execute("CREATE TABLE genp (rowid INTEGER PRIMARY KEY, acct TEXT, agrp TEXT, svce TEXT, data BLOB)")
    c.execute("CREATE TABLE metadatakeys (rowid INTEGER PRIMARY KEY, keyclass INTEGER, key BLOB)")

    class_key = classkey_seed[:32].ljust(32, b"\x00")
    c.execute("INSERT INTO metadatakeys (keyclass, key) VALUES (?, ?)", (5, class_key))

    rows = []
    for i, (agrp, acct, svce, plain, keyclass) in enumerate(WALLET_ENTRIES, start=1):
        per_row_key = bytes([(i * 37 + j * 11) & 0xFF for j in range(32)])  # 确定性伪随机，便于对照
        wrapped = aes_key_wrap(class_key, per_row_key)                      # 40 字节
        iv = bytes([(i * 13 + j) & 0xFF for j in range(16)])
        ct, tag = gcm_encrypt(per_row_key, iv, plain.encode())
        blob = struct.pack(">III", 7, 0, keyclass)
        blob += struct.pack(">I", len(wrapped))
        blob += wrapped + iv + tag + ct
        rows.append((i, acct, agrp, svce, blob))
    c.executemany("INSERT INTO genp (rowid, acct, agrp, svce, data) VALUES (?,?,?,?,?)", rows)
    db.commit()
    db.close()

    with open(os.path.join(kdir, "classkeys.json"), "w") as f:
        json.dump({"5": class_key.hex()}, f)
    return dbpath, class_key


def build_env(root):
    """构造完整模拟环境；返回 root 路径。"""
    os.makedirs(root, exist_ok=True)
    _build_notes(root)
    _build_sms(root)
    _build_contacts(root)
    _build_location(root)
    containers = _build_containers(root)
    _build_keychain(root)
    # 额外放一个可被 filesystem 命令打包的目录
    docroot = os.path.join(root, "var/mobile/Documents")
    os.makedirs(docroot, exist_ok=True)
    with open(os.path.join(docroot, "readme.txt"), "w") as f:
        f.write("simulated iOS Documents\n")
    return {"root": root, "containers": containers}


if __name__ == "__main__":
    import sys
    tgt = sys.argv[1] if len(sys.argv) > 1 else "simdata/ios"
    info = build_env(tgt)
    print(json.dumps(info, indent=2))
