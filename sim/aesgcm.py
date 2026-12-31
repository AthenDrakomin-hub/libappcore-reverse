"""
sim/aesgcm.py — 纯 Python 的 AES-256 / AES-ECB / AES-GCM / RFC 3394 Key Unwrap

用途：Linux 侧没有 CommonCrypto，本文件用纯 Python 复刻
  - src/permissions/WalletKeychainExtractor.mm 的 WalletAESKeyUnwrap (RFC 3394)
  - 同一文件的 WalletGCMDecrypt (AES-256-GCM)
  - src/acquisition/KeychainServer.cpp 的 aes_key_unwrap / DecryptBlobV5Plus
用来端到端验证样本 keychain blob 的三层解密链路。

对应 iOS 侧实现：
  第1层: class_key   = AKS unwrap(metadatakeys[keyclass])      [AgentKeyUnwrapper]
  第2层: per_row_key = AES Key Unwrap(RFC3394) with class_key
  第3层: plaintext   = AES-256-GCM(per_row_key, iv, tag, ciphertext)
"""

# ---------------------------------------------------------------------------
# GF(2^8) 工具
# ---------------------------------------------------------------------------

def _gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _init_tables():
    inv = [0] * 256
    for x in range(1, 256):
        for y in range(1, 256):
            if _gmul(x, y) == 1:
                inv[x] = y
                break
    sbox = [0] * 256
    for x in range(256):
        b = inv[x]
        s = b
        for _ in range(4):
            b = ((b << 1) | (b >> 7)) & 0xFF
            s ^= b
        sbox[x] = s ^ 0x63
    inv_sbox = [0] * 256
    for i, v in enumerate(sbox):
        inv_sbox[v] = i
    return sbox, inv_sbox


SBOX, INV_SBOX = _init_tables()
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D]


# ---------------------------------------------------------------------------
# AES block（key 24/32 字节；16 字节也支持）
# ---------------------------------------------------------------------------

class AES:
    def __init__(self, key: bytes):
        if len(key) not in (16, 24, 32):
            raise ValueError("AES key must be 16/24/32 bytes")
        self.nk = len(key) // 4
        self.nr = self.nk + 6
        self.rk = self._expand(key)

    def _expand(self, key: bytes):
        nk, nr = self.nk, self.nr
        w = [list(key[i * 4:(i + 1) * 4]) for i in range(nk)]
        for i in range(nk, 4 * (nr + 1)):
            t = list(w[i - 1])
            if i % nk == 0:
                t = t[1:] + t[:1]
                t = [SBOX[b] for b in t]
                t[0] ^= RCON[i // nk - 1]
            elif nk > 6 and i % nk == 4:
                t = [SBOX[b] for b in t]
            w.append([w[i - nk][j] ^ t[j] for j in range(4)])
        rk = []
        for r in range(nr + 1):
            blk = []
            for c in range(4):
                blk += w[r * 4 + c]
            rk.append(blk)
        return rk

    @staticmethod
    def _add_round_key(s, rk):
        for i in range(16):
            s[i] ^= rk[i]

    @staticmethod
    def _sub_bytes(s, box=SBOX):
        for i in range(16):
            s[i] = box[s[i]]

    @staticmethod
    def _shift_rows(s):
        # state 列主序: s[c*4 + r]
        for r in range(1, 4):
            row = [s[c * 4 + r] for c in range(4)]
            row = row[r:] + row[:r]
            for c in range(4):
                s[c * 4 + r] = row[c]

    @staticmethod
    def _inv_shift_rows(s):
        for r in range(1, 4):
            row = [s[c * 4 + r] for c in range(4)]
            row = row[-r:] + row[:-r]
            for c in range(4):
                s[c * 4 + r] = row[c]

    @staticmethod
    def _mix_columns(s):
        for c in range(4):
            a = s[c * 4:c * 4 + 4]
            s[c * 4 + 0] = _gmul(a[0], 2) ^ _gmul(a[1], 3) ^ a[2] ^ a[3]
            s[c * 4 + 1] = a[0] ^ _gmul(a[1], 2) ^ _gmul(a[2], 3) ^ a[3]
            s[c * 4 + 2] = a[0] ^ a[1] ^ _gmul(a[2], 2) ^ _gmul(a[3], 3)
            s[c * 4 + 3] = _gmul(a[0], 3) ^ a[1] ^ a[2] ^ _gmul(a[3], 2)

    @staticmethod
    def _inv_mix_columns(s):
        for c in range(4):
            a = s[c * 4:c * 4 + 4]
            s[c * 4 + 0] = _gmul(a[0], 14) ^ _gmul(a[1], 11) ^ _gmul(a[2], 13) ^ _gmul(a[3], 9)
            s[c * 4 + 1] = _gmul(a[0], 9) ^ _gmul(a[1], 14) ^ _gmul(a[2], 11) ^ _gmul(a[3], 13)
            s[c * 4 + 2] = _gmul(a[0], 13) ^ _gmul(a[1], 9) ^ _gmul(a[2], 14) ^ _gmul(a[3], 11)
            s[c * 4 + 3] = _gmul(a[0], 11) ^ _gmul(a[1], 13) ^ _gmul(a[2], 9) ^ _gmul(a[3], 14)

    def encrypt_block(self, block: bytes) -> bytes:
        s = list(block)
        self._add_round_key(s, self.rk[0])
        for r in range(1, self.nr):
            self._sub_bytes(s)
            self._shift_rows(s)
            self._mix_columns(s)
            self._add_round_key(s, self.rk[r])
        self._sub_bytes(s)
        self._shift_rows(s)
        self._add_round_key(s, self.rk[self.nr])
        return bytes(s)

    def decrypt_block(self, block: bytes) -> bytes:
        s = list(block)
        self._add_round_key(s, self.rk[self.nr])
        for r in range(self.nr - 1, 0, -1):
            self._inv_shift_rows(s)
            self._sub_bytes(s, INV_SBOX)
            self._add_round_key(s, self.rk[r])
            self._inv_mix_columns(s)
        self._inv_shift_rows(s)
        self._sub_bytes(s, INV_SBOX)
        self._add_round_key(s, self.rk[0])
        return bytes(s)


# ---------------------------------------------------------------------------
# RFC 3394 AES Key Wrap / Unwrap（对应 WalletAESKeyUnwrap / aes_key_unwrap）
# ---------------------------------------------------------------------------

def aes_key_unwrap(kek: bytes, wrapped: bytes) -> bytes:
    """RFC 3394 unwrap；失败抛 ValueError（完整性校验不通过）。"""
    if len(wrapped) < 16 or len(wrapped) % 8 != 0:
        raise ValueError("bad wrapped length")
    n = len(wrapped) // 8 - 1
    aes = AES(kek)
    a = int.from_bytes(wrapped[:8], "big")
    r = [int.from_bytes(wrapped[8 + i * 8:16 + i * 8], "big") for i in range(n)]
    for j in range(5, -1, -1):
        for i in range(n, 0, -1):
            t = n * j + i
            b = aes.decrypt_block(((a ^ t).to_bytes(8, "big") + r[i - 1].to_bytes(8, "big")))
            a = int.from_bytes(b[:8], "big")
            r[i - 1] = int.from_bytes(b[8:], "big")
    if a != 0xA6A6A6A6A6A6A6A6:
        raise ValueError("integrity check failed (A=%016x)" % a)
    return b"".join(x.to_bytes(8, "big") for x in r)


def aes_key_wrap(kek: bytes, plaintext: bytes) -> bytes:
    """RFC 3394 wrap；plaintext 长度须为 8 的倍数且 >= 16。"""
    if len(plaintext) < 16 or len(plaintext) % 8 != 0:
        raise ValueError("plaintext must be multiple of 8 and >= 16")
    n = len(plaintext) // 8
    aes = AES(kek)
    a = 0xA6A6A6A6A6A6A6A6
    r = [int.from_bytes(plaintext[i * 8:(i + 1) * 8], "big") for i in range(n)]
    for j in range(6):
        for i in range(1, n + 1):
            b = aes.encrypt_block(((a.to_bytes(8, "big") + r[i - 1].to_bytes(8, "big"))))
            t = n * j + i
            a = int.from_bytes(b[:8], "big") ^ t
            r[i - 1] = int.from_bytes(b[8:], "big")
    return a.to_bytes(8, "big") + b"".join(x.to_bytes(8, "big") for x in r)


# ---------------------------------------------------------------------------
# AES-GCM（128-bit tag，对应 CCCryptorGCM）
# ---------------------------------------------------------------------------

def _gf128_mul(x: int, y: int) -> int:
    z = 0
    v = y
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= v
        if v & 1:
            v = (v >> 1) ^ (0xE1 << 120)
        else:
            v >>= 1
    return z


def _ghash(h: int, data: bytes) -> int:
    y = 0
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        if len(blk) < 16:
            blk = blk + b"\x00" * (16 - len(blk))
        y = _gf128_mul(y ^ int.from_bytes(blk, "big"), h)
    return y


def _gctr(aes: AES, icb: bytes, data: bytes) -> bytes:
    out = bytearray()
    counter = int.from_bytes(icb, "big")
    for i in range(0, len(data), 16):
        ks = aes.encrypt_block(counter.to_bytes(16, "big"))
        blk = data[i:i + 16]
        out += bytes(a ^ b for a, b in zip(blk, ks))
        counter = (counter & ~0xFFFFFFFF) | ((counter + 1) & 0xFFFFFFFF)
    return bytes(out)


def gcm_encrypt(key: bytes, iv: bytes, plaintext: bytes, aad: bytes = b"") -> tuple:
    """返回 (ciphertext, tag16)。iv 长度按样本为 16 字节。"""
    aes = AES(key)
    h = int.from_bytes(aes.encrypt_block(b"\x00" * 16), "big")
    if len(iv) == 12:
        j0 = iv + b"\x00\x00\x00\x01"
    else:
        s = iv + b"\x00" * ((16 - len(iv) % 16) % 16) + b"\x00" * 8 + (len(iv) * 8).to_bytes(8, "big")
        j0 = _ghash(h, s).to_bytes(16, "big")
    ct = _gctr(aes, ((int.from_bytes(j0, "big") + 1).to_bytes(16, "big")), plaintext)
    pad = (16 - len(aad) % 16) % 16
    pad2 = (16 - len(ct) % 16) % 16
    lens = (len(aad) * 8).to_bytes(8, "big") + (len(ct) * 8).to_bytes(8, "big")
    s = _ghash(h, aad + b"\x00" * pad + ct + b"\x00" * pad2 + lens)
    tag = bytes(a ^ b for a, b in zip(s.to_bytes(16, "big"), aes.encrypt_block(j0)))
    return ct, tag


def gcm_decrypt(key: bytes, iv: bytes, tag: bytes, ciphertext: bytes, aad: bytes = b"") -> bytes:
    aes = AES(key)
    h = int.from_bytes(aes.encrypt_block(b"\x00" * 16), "big")
    if len(iv) == 12:
        j0 = iv + b"\x00\x00\x00\x01"
    else:
        s = iv + b"\x00" * ((16 - len(iv) % 16) % 16) + b"\x00" * 8 + (len(iv) * 8).to_bytes(8, "big")
        j0 = _ghash(h, s).to_bytes(16, "big")
    pad = (16 - len(aad) % 16) % 16
    pad2 = (16 - len(ciphertext) % 16) % 16
    lens = (len(aad) * 8).to_bytes(8, "big") + (len(ciphertext) * 8).to_bytes(8, "big")
    s = _ghash(h, aad + b"\x00" * pad + ciphertext + b"\x00" * pad2 + lens)
    calc_tag = bytes(a ^ b for a, b in zip(s.to_bytes(16, "big"), aes.encrypt_block(j0)))
    if calc_tag != tag:
        raise ValueError("GCM tag mismatch")
    return _gctr(aes, ((int.from_bytes(j0, "big") + 1).to_bytes(16, "big")), ciphertext)


# ---------------------------------------------------------------------------
# 自检向量（FIPS-197 / RFC 3394 / NIST GCM）
# ---------------------------------------------------------------------------

def selftest() -> bool:
    # FIPS-197 AES-256 向量
    k = bytes.fromhex("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f")
    p = bytes.fromhex("00112233445566778899aabbccddeeff")
    c = AES(k).encrypt_block(p)
    assert c.hex() == "8ea2b7ca516745bfeafc49904b496089", c.hex()
    assert AES(k).decrypt_block(c) == p

    # RFC 3394 测试向量 2（KEK 192-bit）
    kek = bytes.fromhex("000102030405060708090A0B0C0D0E0F1011121314151617")
    keydata = bytes.fromhex("00112233445566778899AABBCCDDEEFF")
    wrap = bytes.fromhex("96778B25AE6CA435F92B5B97C050AED2468AB8A17AD84E5D")  # RFC 3394 §4.2
    got = aes_key_wrap(kek, keydata)
    assert got.hex().upper() == wrap.hex().upper(), got.hex()
    assert aes_key_unwrap(kek, got) == keydata

    # NIST GCM 测试用例 13（key 256, iv 12, 空 aad）——验证 GHASH/CTR 实现
    k = bytes.fromhex("0000000000000000000000000000000000000000000000000000000000000000")
    pt = bytes.fromhex("00000000000000000000000000000000")
    ct, tag = gcm_encrypt(k, b"\x00" * 12, pt)
    assert ct.hex() == "cea7403d4d606b6e074ec5d3baf39d18", ct.hex()
    assert tag.hex() == "d0d1c8a799996bf0265b98b5d48ab919", tag.hex()
    assert gcm_decrypt(k, b"\x00" * 12, tag, ct) == pt
    return True


if __name__ == "__main__":
    selftest()
    print("aesgcm selftest OK (FIPS-197 / RFC3394 / NIST GCM)")
