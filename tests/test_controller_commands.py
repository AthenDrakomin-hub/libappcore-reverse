#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_controller_commands.py — 控制端 12 条设备命令全覆盖（第 105 轮）

验证三件事：
  1. `AppcoreProtocol` 的 CMD_* 常量 == 设备端 `ServerIsCmdSupported` 的 12 条命令；
  2. `controller/appcore_controller.py` 的 argparse 子命令 == 12 条设备命令 ∪ {full} = 13；
  3. 起 `sim/linux_simulator.py serve`（真实 TCP 协议），用 `AppcoreController` 实连，
     把 6 条新增拉取方法（memo/sms/contacts/location/wallet/walletkc）与 full_acquisition
     逐个跑通，断言落盘文件内容与设备端产物一致。

运行: python3 tests/test_controller_commands.py
退出码 0 = 全部通过
"""
import json
import os
import re
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SIM = os.path.join(ROOT, "sim", "linux_simulator.py")
CTRL = os.path.join(ROOT, "controller", "appcore_controller.py")
ACQ = os.path.join(ROOT, "src", "server", "AcqViewCntrlr.mm")
WORK = os.path.join(ROOT, ".slb-scratch", "ctrlcmd_test")
os.makedirs(WORK, exist_ok=True)

sys.path.insert(0, os.path.join(ROOT, "controller"))
import appcore_controller as C  # noqa: E402

DEVICE_CMDS = {
    "version", "status", "metadata", "keychain", "memo", "sms",
    "contacts", "location", "wallet", "walletkc", "filesystem", "upload",
}
NEW_METHODS = ["get_memo", "get_sms", "get_contacts", "get_location",
               "get_wallet", "get_wallet_keychain"]

checks = 0
fails = 0


def check(cond, detail=""):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
    print("[%s] %s" % ("OK " if cond else "FAIL", detail))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait_port(port, timeout=8.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=0.5)
            s.close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def main():
    # ---- 1. 协议常量 vs 设备端命令集 ----
    consts = {v for k, v in vars(C.AppcoreProtocol).items() if k.startswith("CMD_")}
    check(consts == DEVICE_CMDS, "CMD_* 常量 == 12 条设备命令: %s" % sorted(consts))

    acq = read(ACQ)
    m = re.search(r"ServerIsCmdSupported.*?NSSet\* supported = \[NSSet setWithArray:@\[(.*?)\]\]", acq, re.S)
    device_set = set(re.findall(r'@"([^"]+)"', m.group(1))) if m else set()
    check(device_set == DEVICE_CMDS,
          "AcqViewCntrlr.mm ServerIsCmdSupported == 12 命令: %s" % sorted(device_set))
    check(consts == device_set, "协议常量与设备端 NSSet 集合相等")

    # ---- 2. 控制器方法与子命令覆盖 ----
    ctrl_src = read(CTRL)
    for meth in NEW_METHODS:
        check(("def %s(self)" % meth) in ctrl_src, "AppcoreController 有方法 %s" % meth)

    adds = set(re.findall(r'subparsers\.add_parser\("(\w+)"', ctrl_src))
    check(adds == DEVICE_CMDS | {"full"},
          "argparse 子命令 == 12 设备命令 ∪ {full}: %s" % sorted(adds))

    # full_acquisition 覆盖 12 条命令
    full_body = ctrl_src.split("def full_acquisition", 1)[1].split("def main(", 1)[0]
    for meth in ("get_version", "get_status", "get_metadata", "get_keychain", "get_memo",
                 "get_sms", "get_contacts", "get_location", "get_wallet",
                 "get_wallet_keychain", "get_filesystem"):
        check(("self.%s(" % meth) in full_body, "full_acquisition 调用 self.%s" % meth)

    # ---- 3. 起 sim，实连 6 条新命令 ----
    root = os.path.join(WORK, "ios")
    subprocess.run([sys.executable, SIM, "init", "--root", root], check=True,
                   stdout=subprocess.DEVNULL)
    port = free_port()
    proc = subprocess.Popen(
        [sys.executable, SIM, "serve", "--root", root, "--port", str(port), "--host", "127.0.0.1"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        if not wait_port(port):
            check(False, "simulator not listening on %d" % port)
            return 1

        outdir = os.path.join(WORK, "out_single")
        ctl = C.AppcoreController("127.0.0.1", port, output_dir=outdir)

        p = ctl.get_memo()
        check(os.path.exists(p) and "<notes>" in read(p) and "<note>" in read(p),
              "memo -> %s (%d bytes)" % (os.path.basename(p), os.path.getsize(p) if os.path.exists(p) else 0))

        p = ctl.get_sms()
        check(os.path.exists(p) and "<messages>" in read(p) and "<message>" in read(p),
              "sms -> %s (%d bytes)" % (os.path.basename(p), os.path.getsize(p) if os.path.exists(p) else 0))

        p = ctl.get_contacts()
        txt = read(p) if os.path.exists(p) else ""
        check("BEGIN:VCARD" in txt and "END:VCARD" in txt,
              "contacts -> %s (%d bytes)" % (os.path.basename(p), len(txt)))

        p = ctl.get_location()
        txt = read(p) if os.path.exists(p) else "{}"
        try:
            loc = json.loads(txt)
        except Exception:
            loc = {}
        check(isinstance(loc, dict) and int(loc.get("records", 0) or 0) >= 3,
              "location -> %s records=%s" % (os.path.basename(p), loc.get("records")))

        p = ctl.get_wallet()
        txt = read(p) if os.path.exists(p) else "{}"
        try:
            wj = json.loads(txt)
        except Exception:
            wj = {}
        bundles = sorted(x.get("bundle", "") for x in (wj.get("wallets") or []))
        check("com.phantom.app" in bundles and "io.metamask" in bundles,
              "wallet -> %s bundles=%s" % (os.path.basename(p), bundles))

        p = ctl.get_wallet_keychain()
        txt = read(p) if os.path.exists(p) else ""
        check('<wallet_keychain' in txt and "<decrypted" in txt and "abandon ability able" in txt,
              "walletkc -> %s (%d bytes)" % (os.path.basename(p), len(txt)))

        # ---- 4. full_acquisition：11 个落盘文件（version/status 不落盘） ----
        fulldir = os.path.join(WORK, "out_full")
        ctl2 = C.AppcoreController("127.0.0.1", port, output_dir=fulldir)
        ctl2.full_acquisition()
        names = sorted(os.listdir(fulldir))
        check(len(names) >= 9, "full_acquisition 落盘文件数 %d: %s" % (len(names), names))
        for prefix in ("metadata_", "keychain_", "memo_", "sms_", "contacts_",
                       "location_", "wallet_", "walletkc_", "filesystem_"):
            check(any(n.startswith(prefix) for n in names), "full 输出含 %s*" % prefix)

        # ---- 5. 子命令 CLI 冒烟（-H/-p 走 version） ----
        r = subprocess.run([sys.executable, CTRL, "-H", "127.0.0.1", "-p", str(port),
                            "-o", os.path.join(WORK, "out_cli"), "version"],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "2.6.1" in (r.stdout or ""),
              "CLI version 子命令 rc=%s out=%r" % (r.returncode, (r.stdout or "")[-80:]))
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            proc.kill()

    print("[test_controller_commands] checks=%d fails=%d" % (checks, fails))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
