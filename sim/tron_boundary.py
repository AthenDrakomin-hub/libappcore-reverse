#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tron_boundary.py — 「助记词 → TRON 地址 → TRC-20 transfer 交易 → 离线签名」的边界演示

背景（对应 reports/ios_version_and_trc20_boundary.md 的第二节）：
  样本 libuiopsersvc / libNetSession 里**没有**任何链上能力：
    - 无 secp256k1 / keccak256 / BIP32 / BIP44 派生代码
    - 无 TRON RPC 端点（全量 strings 只有 api.ipsw.me / api.appledb.dev）
    - 无 signTransaction / sendRawTransaction / trongrid
  样本的能力**终点**是「把钱包 App 的助记词 / seed / 私钥从 keychain 里解出来并上传」。
  从助记词到「把 U 转走」的每一段都必须由持有者离线完成——本脚本就是这一段。
  它不做网络请求，只做确定性计算，可本地复现。

用法：
  python3 sim/tron_boundary.py selftest
  python3 sim/tron_boundary.py derive  --mnemonic "abandon ability able ..."
  python3 sim/tron_boundary.py transfer --mnemonic "..." --to T... --amount 1000000
  python3 sim/tron_boundary.py transfer --privkey <64 hex> --to T... --amount 1000000

依赖：仅标准库（hashlib / hmac / struct），不依赖 ecdsa / pycryptodome。
"""

import argparse
import hashlib
import hmac
import json
import sys

# ---------------------------------------------------------------------------
# 1) Keccak-256（原始 Keccak，padding 0x01，不是 NIST SHA3 的 0x06）
# ---------------------------------------------------------------------------

MASK64 = (1 << 64) - 1
_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]
_ROT = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]


def _rotl(x, n):
    return ((x << n) | (x >> (64 - n))) & MASK64


def _keccak_f(a):
    for rnd in range(24):
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x + 4) % 5] ^ _rotl(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x][y] ^= d[x]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rotl(a[x][y], _ROT[x][y])
        for x in range(5):
            for y in range(5):
                a[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y] & MASK64)
        a[0][0] ^= _RC[rnd]
    return a


def keccak256(data: bytes) -> bytes:
    rate = 136  # 1088 bits
    a = [[0] * 5 for _ in range(5)]
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != 0:
        padded.append(0x00)
    padded[-1] |= 0x80
    for off in range(0, len(padded), rate):
        block = padded[off:off + rate]
        for i in range(rate // 8):
            lane = int.from_bytes(block[i * 8:(i + 1) * 8], "little")
            a[i % 5][i // 5] ^= lane
        _keccak_f(a)
    out = bytearray()
    for i in range(4):
        out += a[i % 5][i // 5].to_bytes(8, "little")
    return bytes(out)


# ---------------------------------------------------------------------------
# 2) secp256k1
# ---------------------------------------------------------------------------

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8


def _inv(a, m=P):
    return pow(a, m - 2, m)


def _point_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1) * _inv(2 * y1) % P
    else:
        lam = (y2 - y1) * _inv((x2 - x1) % P) % P
    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P
    return (x3, y3)


def _point_mul(k, p=(GX, GY)):
    if k % N == 0:
        return None
    r = None
    addend = p
    while k:
        if k & 1:
            r = _point_add(r, addend)
        addend = _point_add(addend, addend)
        k >>= 1
    return r


def pubkey_uncompressed(priv: int) -> bytes:
    x, y = _point_mul(priv)
    return x.to_bytes(32, "big") + y.to_bytes(32, "big")


def pubkey_compressed(priv: int) -> bytes:
    x, y = _point_mul(priv)
    return bytes([2 + (y & 1)]) + x.to_bytes(32, "big")


def _rfc6979_k(priv: int, h1: bytes) -> int:
    x = priv.to_bytes(32, "big")
    v = b"\x01" * 32
    k = b"\x00" * 32
    k = hmac.new(k, v + b"\x00" + x + h1, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    k = hmac.new(k, v + b"\x01" + x + h1, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    while True:
        v = hmac.new(k, v, hashlib.sha256).digest()
        cand = int.from_bytes(v, "big")
        if 1 <= cand < N:
            return cand
        k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()


def ecdsa_sign(priv: int, msg32: bytes):
    """返回 (r, s, recid)，s 做 low-s 归一化（BIP62），recid 为 0/1。"""
    z = int.from_bytes(msg32, "big") % N
    k = _rfc6979_k(priv, msg32)
    rx, ry = _point_mul(k)
    r = rx % N
    if r == 0:
        raise ValueError("bad k")
    s = (_inv(k, N) * (z + r * priv)) % N
    recid = (ry & 1) | (2 if rx >= N else 0)
    if s > N // 2:
        s = N - s
        recid ^= 1
    return r, s, recid & 1


def ecdsa_verify(pub_xy, msg32: bytes, r: int, s: int) -> bool:
    if not (1 <= r < N and 1 <= s < N):
        return False
    z = int.from_bytes(msg32, "big") % N
    w = _inv(s, N)
    u1 = (z * w) % N
    u2 = (r * w) % N
    p1 = _point_mul(u1)
    p2 = _point_mul(u2, pub_xy)
    p = _point_add(p1, p2)
    if p is None:
        return False
    return p[0] % N == r


# ---------------------------------------------------------------------------
# 3) Base58Check / TRON 地址
# ---------------------------------------------------------------------------

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    out = ""
    while n:
        n, rem = divmod(n, 58)
        out = _B58[rem] + out
    pad = 0
    for c in b:
        if c == 0:
            pad += 1
        else:
            break
    return "1" * pad + out


def b58encode_check(payload: bytes) -> str:
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return b58encode(payload + chk)


def b58decode_check(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    pad = len(s) - len(s.lstrip("1"))
    payload = b"\x00" * pad + raw
    body, chk = payload[:-4], payload[-4:]
    assert hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] == chk, "base58 checksum"
    return body


def tron_address_from_priv(priv: int) -> str:
    h = keccak256(pubkey_uncompressed(priv))[-20:]
    return b58encode_check(b"\x41" + h)


def tron_hex_address(addr: str) -> bytes:
    """T... base58 → 0x41 + 20B（21 字节，TRON 协议的 owner_address 格式）。"""
    body = b58decode_check(addr)
    if len(body) != 21 or body[0] != 0x41:
        raise ValueError("not a TRON address: %s" % addr)
    return body


# ---------------------------------------------------------------------------
# 4) BIP39 seed + BIP32 派生（m/44'/195'/0'/0/0）
# ---------------------------------------------------------------------------

def bip39_seed(mnemonic: str, passphrase: str = "") -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha512",
        mnemonic.encode("utf-8"),
        ("mnemonic" + passphrase).encode("utf-8"),
        2048,
    )


def bip32_master(seed: bytes):
    i = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    il, chain = int.from_bytes(i[:32], "big"), i[32:]
    if not (1 <= il < N):
        raise ValueError("invalid master key")
    return {"priv": il, "chain": chain}


def bip32_ckd_priv(node, index: int):
    if index >= 0x80000000:
        data = b"\x00" + node["priv"].to_bytes(32, "big") + index.to_bytes(4, "big")
    else:
        data = pubkey_compressed(node["priv"]) + index.to_bytes(4, "big")
    i = hmac.new(node["chain"], data, hashlib.sha512).digest()
    il = int.from_bytes(i[:32], "big")
    child = (il + node["priv"]) % N
    if il >= N or child == 0:
        raise ValueError("invalid child")
    return {"priv": child, "chain": i[32:]}


HARDENED = 0x80000000
TRON_PATH = [44 + HARDENED, 195 + HARDENED, 0 + HARDENED, 0, 0]


def derive_from_mnemonic(mnemonic: str, passphrase: str = "", path=TRON_PATH) -> int:
    node = bip32_master(bip39_seed(mnemonic, passphrase))
    for idx in path:
        node = bip32_ckd_priv(node, idx)
    return node["priv"]


# ---------------------------------------------------------------------------
# 5) 最小 protobuf 编码 + TRC-20 transfer 交易构造
# ---------------------------------------------------------------------------

def pb_varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def pb_f_varint(field: int, n: int) -> bytes:
    return pb_varint(field << 3 | 0) + pb_varint(n)


def pb_f_bytes(field: int, b: bytes) -> bytes:
    return pb_varint(field << 3 | 2) + pb_varint(len(b)) + b


TRUE_URL = b"type.googleapis.com/protocol.TriggerSmartContract"
USDT_TRC20 = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"

# 主网参考区块（构造离线交易的占位值；广播前应替换为链上实时区块头）
DEFAULT_REF_BYTES = bytes.fromhex("5c9c")
DEFAULT_REF_HASH = bytes.fromhex("0000000003d4b6a8b1a72b9a3f1bb1d6a0a0d1f9f9f2a3b4c5d6e7f8a9b0c1d2")
DEFAULT_EXPIRATION = 1735689600000
DEFAULT_TIMESTAMP = 1735686000000
DEFAULT_FEE_LIMIT = 100000000  # 100 TRX


def trc20_transfer_data(to_addr: str, amount: int) -> bytes:
    """transfer(address,uint256) 的 calldata：a9059cbb + 左补零地址 + 金额。"""
    body = b58decode_check(to_addr)
    if len(body) != 21 or body[0] != 0x41:
        raise ValueError("bad to address")
    addr20 = body[1:]
    return bytes.fromhex("a9059cbb") + addr20.rjust(32, b"\x00") + amount.to_bytes(32, "big")


def build_trc20_transfer_tx(owner: str, contract: str, to_addr: str, amount: int,
                            ref_bytes: bytes = DEFAULT_REF_BYTES,
                            ref_hash: bytes = DEFAULT_REF_HASH,
                            expiration: int = DEFAULT_EXPIRATION,
                            timestamp: int = DEFAULT_TIMESTAMP,
                            fee_limit: int = DEFAULT_FEE_LIMIT) -> dict:
    owner_raw = tron_hex_address(owner)
    contract_raw = tron_hex_address(contract)
    data = trc20_transfer_data(to_addr, amount)
    tsc = pb_f_bytes(1, owner_raw) + pb_f_bytes(2, contract_raw) + pb_f_bytes(4, data)
    any_msg = pb_f_bytes(1, TRUE_URL) + pb_f_bytes(2, tsc)
    contract_msg = pb_f_varint(1, 31) + pb_f_bytes(2, any_msg)  # 31 = TriggerSmartContract
    raw = (pb_f_bytes(1, ref_bytes) + pb_f_bytes(4, ref_hash) +
           pb_f_varint(8, expiration) + pb_f_bytes(11, contract_msg) +
           pb_f_varint(14, timestamp) + pb_f_varint(18, fee_limit))
    txid = hashlib.sha256(raw).digest()
    return {
        "raw_data": raw,
        "raw_data_hex": raw.hex(),
        "txid": txid.hex(),
        "txid_bytes": txid,
        "to": to_addr,
        "contract": contract,
        "amount": amount,
        "data_hex": data.hex(),
    }


def sign_tx(tx: dict, priv: int) -> dict:
    r, s, recid = ecdsa_sign(priv, tx["txid_bytes"])
    sig = r.to_bytes(32, "big") + s.to_bytes(32, "big") + bytes([recid])
    ok = ecdsa_verify(_point_mul(priv), tx["txid_bytes"], r, s)
    return {"signature": sig.hex(), "verified_local": ok, "recid": recid}


# ---------------------------------------------------------------------------
# 6) 自检
# ---------------------------------------------------------------------------

def selftest() -> int:
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append("%s: got %s want %s" % (name, got, want))
            print("FAIL %-34s got    %s" % (name, got))
            print("     %-34s want   %s" % ("", want))
        else:
            print("ok   %-34s %s" % (name, got))

    # 1) keccak 向量
    check("keccak256('')", keccak256(b"").hex(),
          "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
    check("keccak256('abc')", keccak256(b"abc").hex(),
          "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45")

    # 2) secp256k1：私钥 1 的公钥 = G
    check("pubkey(1).x", hex(_point_mul(1)[0]), hex(GX))
    check("pubkey(1).y", hex(_point_mul(1)[1]), hex(GY))

    # 3) 私钥 1 → ETH 地址 0x7E5F...（校验 keccak(pubkey)[-20:]）
    eth20 = keccak256(pubkey_uncompressed(1))[-20:].hex()
    check("eth(priv=1)", eth20, "7e5f4552091a69125d5dfcb7b8c2659029395bdf")

    # 4) BIP39 官方向量（"abandon ... about" + passphrase "TREZOR"）
    m = " ".join(["abandon"] * 11 + ["about"])
    check("bip39 seed (TREZOR)", bip39_seed(m, "TREZOR").hex(),
          "c55257c360c07c72029aebc1b53c05ed0362ada38ead3e3e9efa3708e53495531"
          "f09a6987599d18264c1e1c92f2cf141630c7a3c4ab7c81b2f001698e7463b04")

    # 5) BIP32 vector 1：seed = 000102...0f
    seed = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    node = bip32_master(seed)
    check("bip32 m privkey", "%064x" % node["priv"],
          "e8f32e723decf4051aefac8e2c93c9c5b214313817cdb01a1494b917c8436b35")
    check("bip32 m chaincode", node["chain"].hex(),
          "873dff81c02f525623fd1fe5167eac3a55a049de3d314bb42ee227ffed37d508")

    # 6) 地址编解码往返
    addr = tron_address_from_priv(1)
    check("tron addr roundtrip", b58decode_check(addr).hex(), (b"\x41" + bytes.fromhex(eth20)).hex())

    # 7) ECDSA 签名自验
    priv = 0x1234567890ABCDEF1234567890ABCDEF1234567890ABCDEF1234567890ABCDEF
    msg = hashlib.sha256(b"selftest").digest()
    r, s, recid = ecdsa_sign(priv, msg)
    check("ecdsa verify", ecdsa_verify(_point_mul(priv), msg, r, s), True)
    check("ecdsa low-s", s <= N // 2, True)

    # 8) 交易构造 + 签名
    tx = build_trc20_transfer_tx(addr, USDT_TRC20, "TLyqzVGLV1srkB7dToTAEqgDSfPtXRJZYH", 1_000_000)
    sg = sign_tx(tx, 1)
    check("tx raw non-empty", len(tx["raw_data"]) > 0, True)
    check("tx txid len", len(tx["txid"]), 64)
    check("tx sig len", len(sg["signature"]), 130)
    check("tx sig verified", sg["verified_local"], True)

    print("")
    if fails:
        print("selftest: FAIL (%d)" % len(fails))
        for f in fails:
            print("  -", f)
        return 1
    print("selftest: PASS (keccak256 / secp256k1 / bip39 / bip32 / address / ecdsa / trc20 tx)")
    return 0


# ---------------------------------------------------------------------------
# 7) CLI
# ---------------------------------------------------------------------------

def cmd_derive(args) -> int:
    priv = int.from_bytes(bytes.fromhex(args.privkey), "big") if args.privkey else derive_from_mnemonic(args.mnemonic, args.passphrase)
    out = {
        "path": "m/44'/195'/0'/0/0" if not args.privkey else "(raw privkey)",
        "private_key": "%064x" % priv,
        "address": tron_address_from_priv(priv),
        "hex21": tron_hex_address(tron_address_from_priv(priv)).hex(),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_transfer(args) -> int:
    priv = int.from_bytes(bytes.fromhex(args.privkey), "big") if args.privkey else derive_from_mnemonic(args.mnemonic, args.passphrase)
    owner = tron_address_from_priv(priv)
    tx = build_trc20_transfer_tx(owner, args.contract, args.to, int(args.amount))
    sg = sign_tx(tx, priv)
    out = {
        "owner": owner,
        "contract": args.contract,
        "to": args.to,
        "amount_sun": int(args.amount),
        "amount_u": int(args.amount) / 1e6,
        "raw_data_hex": tx["raw_data_hex"],
        "txid": tx["txid"],
        "signature": sg["signature"],
        "verified_local": sg["verified_local"],
        "note": "离线构造+签名完成。广播前需用链上实时 block 头替换 "
                "ref_block_bytes/ref_block_hash/expiration/timestamp，"
                "再 POST /wallet/broadcasttransaction；样本 libuiopsersvc 不含这一步。",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if sg["verified_local"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="TRON 助记词→地址→TRC-20 transfer 离线边界演示")
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("selftest")

    d = sub.add_parser("derive")
    d.add_argument("--mnemonic")
    d.add_argument("--passphrase", default="")
    d.add_argument("--privkey")
    d.set_defaults(func=cmd_derive)

    t = sub.add_parser("transfer")
    t.add_argument("--mnemonic")
    t.add_argument("--passphrase", default="")
    t.add_argument("--privkey")
    t.add_argument("--to", required=True, help="收款 TRON 地址 T...")
    t.add_argument("--amount", required=True, help="金额（sun，1 USDT = 1,000,000）")
    t.add_argument("--contract", default=USDT_TRC20, help="TRC-20 合约地址（默认 USDT）")
    t.set_defaults(func=cmd_transfer)

    args = ap.parse_args()
    if args.cmd == "selftest":
        return selftest()
    if args.cmd in ("derive", "transfer"):
        if not args.mnemonic and not args.privkey:
            ap.error("需要 --mnemonic 或 --privkey")
        return args.func(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
