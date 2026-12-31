#!/usr/bin/env python3
"""
tests/test_1337_simulator.py — 1337 端口协议端到端测试（Linux 可运行）

起 sim/linux_simulator.py 的 serve 子进程（真实 TCP 1337 风格的协议），再起一个本地
HTTP 接收端，用原始 socket 把 12 个命令逐个打一遍并断言响应。

运行：
    python3 tests/test_1337_simulator.py
退出码 0 = 全部通过。
"""
import io
import json
import os
import socket
import subprocess
import sys
import tarfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SIM = os.path.join(ROOT, "sim", "linux_simulator.py")
WORK = os.path.join(ROOT, ".slb-scratch", "simtest")
os.makedirs(WORK, exist_ok=True)

RECEIVED = []


class _Recv(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(n) if n else b""
        RECEIVED.append({"path": self.path, "size": len(body), "head": body[:80]})
        payload = json.dumps({"status": "ok", "file_id": "t-%d" % len(RECEIVED), "size": len(body)}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *a):
        pass


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait_port(port, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=0.5)
            s.close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def send_cmd(port, cmd, *args, timeout=15.0):
    """发一行命令（以及可选参数行），读完全部响应。"""
    s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    s.settimeout(timeout)
    payload = cmd.encode() + b"\n"
    for a in args:
        payload += a.encode() + b"\n"
    s.sendall(payload)
    buf = bytearray()
    while True:
        try:
            chunk = s.recv(65536)
        except socket.timeout:
            break
        if not chunk:
            break
        buf += chunk
    s.close()
    return bytes(buf)


def main():
    root = os.path.join(WORK, "ios")
    subprocess.run([sys.executable, SIM, "init", "--root", root], check=True,
                   stdout=subprocess.DEVNULL)

    http_srv = ThreadingHTTPServer(("127.0.0.1", 0), _Recv)
    threading.Thread(target=http_srv.serve_forever, daemon=True).start()
    upload_base = "http://127.0.0.1:%d" % http_srv.server_address[1]

    port = free_port()
    proc = subprocess.Popen([sys.executable, SIM, "serve", "--root", root, "--port", str(port),
                             "--host", "127.0.0.1", "--upload-base", upload_base],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print("[%s] %-12s %s" % ("OK " if cond else "FAIL", name, detail))
        ok = ok and bool(cond)

    try:
        if not wait_port(port):
            print("simulator not listening")
            return 1

        r = send_cmd(port, "status").decode()
        check("status", r == "exploited offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27", r)

        r = send_cmd(port, "version").decode()
        check("version", r == "2.6.1 offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27", r)

        r = send_cmd(port, "metadata")
        meta = json.loads(r)
        check("metadata", meta.get("exploited") is True and meta.get("os_version") == "15.4.1",
              "os=%s product=%s" % (meta.get("os_version"), meta.get("product")))

        r = send_cmd(port, "memo").decode()
        check("memo", "<notes>" in r and "<note>" in r and "助记词" in r, "%d bytes" % len(r))

        r = send_cmd(port, "sms").decode()
        check("sms", "<messages>" in r and "482913" in r, "%d bytes" % len(r))

        r = send_cmd(port, "contacts").decode()
        check("contacts", r.startswith("BEGIN:VCARD") and "Al-Farsi" in r, "%d bytes" % len(r))

        r = send_cmd(port, "location")
        loc = json.loads(r)
        check("location", loc["records"] >= 3 and loc["plist"] is not None,
              "records=%d" % loc["records"])

        r = send_cmd(port, "wallet")
        wj = json.loads(r)
        bundles = sorted(x["bundle"] for x in wj["wallets"])
        check("wallet", "com.phantom.app" in bundles and "io.metamask" in bundles, str(bundles))

        r = send_cmd(port, "walletkc").decode()
        check("walletkc", '<wallet_keychain total="4" wallet="3" decrypted="3">' in r
              and "abandon ability able" in r and "<wallet>Phantom</wallet>" in r,
              r.splitlines()[1] if r.count("\n") else r[:80])

        r = send_cmd(port, "keychain").decode()
        check("keychain", '<keychain items="4">' in r and "phantom-mnemonic" in r,
              "%d bytes" % len(r))

        raw = send_cmd(port, "filesystem", "/var/mobile/Documents")
        try:
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
                names = tf.getnames()
            check("filesystem", any("readme.txt" in n for n in names),
                  "%d bytes names=%s" % (len(raw), names))
        except Exception as e:
            check("filesystem", False, "tar error: %r" % (e,))

        r = send_cmd(port, "upload", "")
        up = json.loads(r)
        check("upload", up["status"] == "ok" and len(up["uploaded"]) == 7,
              "uploaded=%s" % up["uploaded"])
        check("upload.http", len(RECEIVED) == 7,
              "receiver got %d POST: %s" % (len(RECEIVED), [x["path"] for x in RECEIVED]))

        r = send_cmd(port, "bogus_command")
        check("unsupported", r == b"", "closed with %d bytes" % len(r))

        # 单类型上传
        RECEIVED.clear()
        r = send_cmd(port, "upload", "memo")
        up = json.loads(r)
        check("upload.memo", up["uploaded"] == ["memo"] and len(RECEIVED) == 1,
              str(up.get("uploaded")))

        # ---- 第 28 轮：--profile 按 iOS 主版本切三段取值 ----
        # 表驱动解析（不起进程）
        sys.path.insert(0, os.path.join(ROOT, "sim"))
        import linux_simulator as _L
        check("profile.resolve", _L.resolve_offset_profile("17.4") == "17"
              and _L.resolve_offset_profile("iOS 18.2") == "18"
              and _L.resolve_offset_profile("26") == "26"
              and _L.resolve_offset_profile("15.4.1") == "15"
              and _L.resolve_offset_profile(None) == "15"
              and _L.resolve_offset_profile("99.1") == "15",
              "17.4→%s iOS18.2→%s 26→%s None→%s 99.1→%s" % (
                  _L.resolve_offset_profile("17.4"), _L.resolve_offset_profile("iOS 18.2"),
                  _L.resolve_offset_profile("26"), _L.resolve_offset_profile(None),
                  _L.resolve_offset_profile("99.1")))
        check("profile.line15", _L.offset_status_line("16.7") == "offsets=19/19 sample=0/80 runtime=0 samplegroups=0/27",
              _L.offset_status_line("16.7"))
        check("profile.line17", _L.offset_status_line("17") == "offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27",
              _L.offset_status_line("17"))
        check("profile.line26", _L.offset_status_line("26.1") == "offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27",
              _L.offset_status_line("26.1"))

        # ---- 第 32 轮：metadata 的 os_version / os_build 跟着 --profile 的主版本走 ----
        check("profile.os15", _L.resolve_os_version(None) == "15.4.1"
              and _L.resolve_os_build(None) == "19E258"
              and _L.resolve_os_version("15.4.1") == "15.4.1",
              "default=%s/%s" % (_L.resolve_os_version(None), _L.resolve_os_build(None)))
        check("profile.os17", _L.resolve_os_version("17.4") == "17.4"
              and _L.resolve_os_build("17.4") == "21E219"
              and _L.resolve_os_version("iOS 17") == "17.4",
              "17.4→%s/%s" % (_L.resolve_os_version("17.4"), _L.resolve_os_build("17.4")))
        check("profile.os18", _L.resolve_os_version("18.2") == "18.2"
              and _L.resolve_os_version("iOS 18") == "18.2",
              "18.2→%s" % _L.resolve_os_version("18.2"))
        check("profile.os26", _L.resolve_os_version("26") == "26.0"
              and _L.resolve_os_version("26.1") == "26.0",
              "26→%s" % _L.resolve_os_version("26"))
        check("profile.os_unknown", _L.resolve_os_version("99.1") == "15.4.1"
              and _L.resolve_os_version("") == "15.4.1",
              "99.1→%s" % _L.resolve_os_version("99.1"))
        check("profile.os_table", len(_L.OS_VERSION_TABLE) == 9
              and set(_L.OS_VERSION_TABLE) == {"11", "12", "13", "14", "15", "16",
                                               "17", "18", "26"},
              "keys=%s" % sorted(_L.OS_VERSION_TABLE))
        check("profile.meta_default", json.loads(_L.collect_metadata(root)).get("os_version") == "15.4.1",
              _L.collect_metadata(root)[:60])
        check("profile.meta_17", json.loads(_L.collect_metadata(root, "17.4")).get("os_version") == "17.4",
              _L.collect_metadata(root, "17.4")[:60])

        # ---- 第 34 轮：metadata 的 product / hardware 也跟着 --profile 的主版本走 ----
        check("profile.dev15", _L.resolve_device_profile(None) == ("iPhone13,4", "D54pAP")
              and _L.resolve_product(None) == "iPhone13,4"
              and _L.resolve_hardware(None) == "D54pAP",
              "%s/%s" % (_L.resolve_product(None), _L.resolve_hardware(None)))
        check("profile.dev17", _L.resolve_device_profile("17.4") == ("iPhone15,2", "D73AP")
              and _L.resolve_device_profile("iOS 17") == ("iPhone15,2", "D73AP"),
              "%s/%s" % (_L.resolve_product("17.4"), _L.resolve_hardware("17.4")))
        check("profile.dev18", _L.resolve_device_profile("18.2") == ("iPhone15,4", "D37AP"),
              "%s/%s" % (_L.resolve_product("18.2"), _L.resolve_hardware("18.2")))
        check("profile.dev26", _L.resolve_device_profile("26") == ("iPhone16,1", "D83AP"),
              "%s/%s" % (_L.resolve_product("26"), _L.resolve_hardware("26")))
        check("profile.dev_unknown", _L.resolve_device_profile("99.1") == ("iPhone13,4", "D54pAP"),
              str(_L.resolve_device_profile("99.1")))
        check("profile.dev_table", len(_L.DEVICE_PROFILE_TABLE) == 9
              and set(_L.DEVICE_PROFILE_TABLE) == set(_L.OS_VERSION_TABLE),
              "keys=%s" % sorted(_L.DEVICE_PROFILE_TABLE))
        check("profile.dev_all_products", all(
            v[0].startswith("iPhone") and v[1].endswith("AP")
            for v in _L.DEVICE_PROFILE_TABLE.values()),
            str(sorted(_L.DEVICE_PROFILE_TABLE.values())))
        check("profile.meta_dev17", json.loads(_L.collect_metadata(root, "17.4")).get("product") == "iPhone15,2"
              and json.loads(_L.collect_metadata(root, "17.4")).get("hardware") == "D73AP",
              _L.collect_metadata(root, "17.4")[:80])

        # ---- 第 37 轮：metadata 的 udid / serial 也跟着 --profile 的主版本走 ----
        check("profile.ud15", _L.resolve_udid_serial(None) == ("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF")
              and _L.resolve_udid(None) == "00008101-001A2B3C4D5E6F70"
              and _L.resolve_serial(None) == "F2LZX0ABCDEF",
              "%s/%s" % (_L.resolve_udid(None), _L.resolve_serial(None)))
        check("profile.ud17", _L.resolve_udid_serial("17.4") == ("00008110-0017A2B3C4D5E6FC", "F2LXK0AB17A7")
              and _L.resolve_udid_serial("iOS 17") == ("00008110-0017A2B3C4D5E6FC", "F2LXK0AB17A7"),
              "%s/%s" % (_L.resolve_udid("17.4"), _L.resolve_serial("17.4")))
        check("profile.ud18", _L.resolve_udid("18.2") == "00008120-0018A2B3C4D5E6FD"
              and _L.resolve_serial("18.2") == "F2LXK0AB18A8",
              "%s/%s" % (_L.resolve_udid("18.2"), _L.resolve_serial("18.2")))
        check("profile.ud26", _L.resolve_udid("26") == "00008130-0026A2B3C4D5E6FE"
              and _L.resolve_serial("26.1") == "F2LXK0AB26A9",
              "%s/%s" % (_L.resolve_udid("26"), _L.resolve_serial("26")))
        check("profile.ud_unknown", _L.resolve_udid_serial("99.1") == ("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF")
              and _L.resolve_udid_serial("") == ("00008101-001A2B3C4D5E6F70", "F2LZX0ABCDEF"),
              str(_L.resolve_udid_serial("99.1")))
        check("profile.ud_table", len(_L.UDID_SERIAL_TABLE) == 9
              and set(_L.UDID_SERIAL_TABLE) == set(_L.OS_VERSION_TABLE)
              and set(_L.UDID_SERIAL_TABLE) == set(_L.DEVICE_PROFILE_TABLE),
              "keys=%s" % sorted(_L.UDID_SERIAL_TABLE))
        check("profile.ud_all_shape", all(
            len(v[0]) == 25 and v[0][8] == "-" and len(v[1]) == 12
            and all(c in "0123456789ABCDEF-" for c in v[0])
            for v in _L.UDID_SERIAL_TABLE.values()),
            str(sorted(_L.UDID_SERIAL_TABLE.values())))
        check("profile.ud_all_unique", len({v[0] for v in _L.UDID_SERIAL_TABLE.values()}) == 9
              and len({v[1] for v in _L.UDID_SERIAL_TABLE.values()}) == 9,
              "udid=%d serial=%d" % (len({v[0] for v in _L.UDID_SERIAL_TABLE.values()}),
                                     len({v[1] for v in _L.UDID_SERIAL_TABLE.values()})))
        _m17 = json.loads(_L.collect_metadata(root, "17.4"))
        check("profile.meta_ud17", _m17.get("udid") == "00008110-0017A2B3C4D5E6FC"
              and _m17.get("serial") == "F2LXK0AB17A7",
              "%s/%s" % (_m17.get("udid"), _m17.get("serial")))
        _m15 = json.loads(_L.collect_metadata(root))
        check("profile.meta_ud15", _m15.get("udid") == "00008101-001A2B3C4D5E6F70"
              and _m15.get("serial") == "F2LZX0ABCDEF",
              "%s/%s" % (_m15.get("udid"), _m15.get("serial")))

        # ---- 第 38 轮：metadata 的 device_name 也跟着 --profile 的主版本走 ----
        check("profile.dn15", _L.resolve_device_name(None) == "iPhone 12 Pro Max"
              and _L.resolve_device_name("15.4.1") == "iPhone 12 Pro Max",
              _L.resolve_device_name(None))
        check("profile.dn17", _L.resolve_device_name("17.4") == "iPhone 14 Pro"
              and _L.resolve_device_name("iOS 17") == "iPhone 14 Pro",
              _L.resolve_device_name("17.4"))
        check("profile.dn18", _L.resolve_device_name("18.2") == "iPhone 15",
              _L.resolve_device_name("18.2"))
        check("profile.dn26", _L.resolve_device_name("26") == "iPhone 15 Pro"
              and _L.resolve_device_name("26.1") == "iPhone 15 Pro",
              _L.resolve_device_name("26"))
        check("profile.dn_unknown", _L.resolve_device_name("99.1") == "iPhone 12 Pro Max"
              and _L.resolve_device_name("") == "iPhone 12 Pro Max",
              _L.resolve_device_name("99.1"))
        check("profile.dn_table", len(_L.DEVICE_NAME_TABLE) == 9
              and set(_L.DEVICE_NAME_TABLE) == set(_L.OS_VERSION_TABLE)
              and set(_L.DEVICE_NAME_TABLE) == set(_L.DEVICE_PROFILE_TABLE),
              "keys=%s" % sorted(_L.DEVICE_NAME_TABLE))
        check("profile.dn_all_shape", all(
            v.startswith("iPhone ") and 5 <= len(v) <= 20 and v.strip() == v
            for v in _L.DEVICE_NAME_TABLE.values()),
            str(sorted(_L.DEVICE_NAME_TABLE.values())))
        check("profile.dn_all_unique", len(set(_L.DEVICE_NAME_TABLE.values())) == 9,
              "uniq=%d" % len(set(_L.DEVICE_NAME_TABLE.values())))
        _m17dn = json.loads(_L.collect_metadata(root, "17.4"))
        check("profile.meta_dn17", _m17dn.get("device_name") == "iPhone 14 Pro",
              str(_m17dn.get("device_name")))
        _m15dn = json.loads(_L.collect_metadata(root))
        check("profile.meta_dn15", _m15dn.get("device_name") == "iPhone 12 Pro Max",
              str(_m15dn.get("device_name")))

        # 端到端：另起一个 --profile 17.4 的 serve，status / version 应走 RuntimeXpf 档
        port2 = free_port()
        proc2 = subprocess.Popen([sys.executable, SIM, "serve", "--root", root, "--port", str(port2),
                                  "--host", "127.0.0.1", "--profile", "17.4"],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            if wait_port(port2):
                r = send_cmd(port2, "status").decode()
                check("profile17.status", r == "exploited offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27", r)
                r = send_cmd(port2, "version").decode()
                check("profile17.version", r == "2.6.1 offsets=0/19 sample=0/80 runtime=1 samplegroups=0/27", r)
                r = send_cmd(port2, "metadata")
                m2 = json.loads(r)
                check("profile17.metadata", m2.get("os_version") == "17.4"
                      and m2.get("os_build") == "21E219" and m2.get("exploited") is True,
                      "os=%s build=%s" % (m2.get("os_version"), m2.get("os_build")))
                check("profile17.device", m2.get("product") == "iPhone15,2"
                      and m2.get("hardware") == "D73AP",
                      "product=%s hardware=%s" % (m2.get("product"), m2.get("hardware")))
                check("profile17.udid", m2.get("udid") == "00008110-0017A2B3C4D5E6FC"
                      and m2.get("serial") == "F2LXK0AB17A7",
                      "udid=%s serial=%s" % (m2.get("udid"), m2.get("serial")))
                check("profile17.device_name", m2.get("device_name") == "iPhone 14 Pro",
                      str(m2.get("device_name")))
            else:
                check("profile17.status", False, "simulator(profile=17.4) not listening")
        finally:
            proc2.terminate()
            try:
                proc2.wait(timeout=3)
            except Exception:
                proc2.kill()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        http_srv.shutdown()

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
