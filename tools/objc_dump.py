#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
objc_dump.py —— 从 iOS Mach-O（arm64 / arm64e）提取 Objective-C class-dump：
  __objc_classlist -> class_t -> class_ro_t -> name/methods/protocols/ivars/properties
  支持：LC_DYLD_CHAINED_FIXUPS（dxc / rebase / bind）、相对 method_list（method_list_is_small）、
        __objc_catlist 分类、__objc_methtype 类型编码。
用途：把对面 dylib 的 ObjC 源码结构（类名/父类/方法名/签名/属性/ivar/协议）原样还原出来，
     作为「以对面源码为主」的复刻基准。

用法:
  python3 tools/objc_dump.py samples/unpacked/Payload/OPEN.app/Frameworks/libNetSession.dylib
  python3 tools/objc_dump.py --all samples/unpacked/Payload/OPEN.app --out recovered
  python3 tools/objc_dump.py --text libNetSession.dylib   # 只打印，不写文件
"""
import argparse
import os
import struct
import sys

LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
LC_DYLD_CHAINED_FIXUPS = 0x80000034
LC_DYLD_INFO_ONLY = 0x80000022

MH_MAGIC_64 = 0xFEEDFACF


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def i32(b, o):
    return struct.unpack_from("<i", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


class MachO:
    def __init__(self, path):
        self.path = path
        self.d = open(path, "rb").read()
        self.fat_arch = None
        if len(self.d) >= 8 and self.d[:4] in (b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca",
                                               b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca"):
            self.d, self.fat_arch = self._pick_fat_slice(self.d)
        magic = u32(self.d, 0)
        if magic != MH_MAGIC_64:
            raise ValueError("not 64-bit little-endian Mach-O: %s (magic=0x%x)" % (path, magic))
        self.segments = []   # (name, vmaddr, vmsize, fileoff, filesize)
        self.sections = []   # (seg, sect, addr, size, offset)
        self.fixups = {}     # vmaddr -> ('rebase', target_vmaddr) | ('bind', symbol_name, addend)
        self._parse_load_commands()

    @staticmethod
    def _pick_fat_slice(d):
        """universal(fat) 二进制：取 arm64e 切片（cputype=0x0100000c, cpusubtype=2），
        没有则取第一个切片。返回 (slice_bytes, (cputype, cpusubtype, offset, size))。"""
        be = struct.unpack_from(">I", d, 0)[0]
        if d[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            end, magic = ">", be
        else:
            end, magic = "<", struct.unpack_from("<I", d, 0)[0]
        is64 = magic in (0xCAFEBABF, 0xBFBAFECA)
        n = struct.unpack_from(end + "I", d, 4)[0]
        cands = []
        for i in range(n):
            if is64:
                o = 8 + i * 32
                cputype, cpusub, off, size = struct.unpack_from(end + "IIQQ", d, o)
            else:
                o = 8 + i * 20
                cputype, cpusub, off, size = struct.unpack_from(end + "IIII", d, o)
            cands.append((cputype, cpusub, off, size))
        pick = None
        for (ct, cs, off, size) in cands:
            if (ct & 0xFFFFFFFF) == 0x0100000C and (cs & 0xFFFFFF) == 2:
                pick = (ct, cs, off, size)
                break
        if pick is None and cands:
            pick = cands[0]
        if not pick:
            raise ValueError("empty fat binary")
        ct, cs, off, size = pick
        return d[off:off + size], (ct, cs, off, size)

    # ---------------- load commands ----------------
    def _parse_load_commands(self):
        d = self.d
        ncmds = u32(d, 16)
        off = 32
        for _ in range(ncmds):
            cmd, cmdsize = struct.unpack_from("<II", d, off)
            if cmd == LC_SEGMENT_64:
                segname = d[off + 8:off + 24].rstrip(b"\0").decode("latin1")
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", d, off + 24)
                nsects = u32(d, off + 64)
                self.segments.append((segname, vmaddr, vmsize, fileoff, filesize))
                o = off + 72
                for _j in range(nsects):
                    sn = d[o:o + 16].rstrip(b"\0").decode("latin1")
                    sg = d[o + 16:o + 32].rstrip(b"\0").decode("latin1")
                    addr, size = struct.unpack_from("<QQ", d, o + 32)
                    soff = u32(d, o + 48)
                    self.sections.append((sg, sn, addr, size, soff))
                    o += 80
            elif cmd == LC_DYLD_CHAINED_FIXUPS:
                dataoff, datasize = struct.unpack_from("<II", d, off + 8)
                self._parse_chained_fixups(dataoff, datasize)
            off += cmdsize

    # ---------------- chained fixups ----------------
    def _parse_chained_fixups(self, dataoff, datasize):
        d = self.d
        base = dataoff
        fx = d[dataoff:dataoff + datasize]
        (fixups_version, starts_offset, imports_offset, symbols_offset,
         imports_count, imports_format, symbols_format) = struct.unpack_from("<IIIIIII", fx, 0)
        # imports: names
        import_names = []
        for i in range(imports_count):
            if imports_format == 1:        # DYLD_CHAINED_IMPORT (4 bytes)
                v = u32(fx, imports_offset + i * 4)
                name_off = (v >> 9) & 0x7FFFFF
                import_names.append(self._fx_cstr(fx, symbols_offset + name_off))
            elif imports_format == 2:      # DYLD_CHAINED_IMPORT_ADDEND (8 bytes)
                v = u32(fx, imports_offset + i * 8)
                name_off = (v >> 9) & 0x7FFFFF
                import_names.append(self._fx_cstr(fx, symbols_offset + name_off))
            elif imports_format == 3:      # DYLD_CHAINED_IMPORT_ADDEND64 (16 bytes)
                v = u64(fx, imports_offset + i * 16)
                name_off = (v >> 32) & 0xFFFFFFFF
                import_names.append(self._fx_cstr(fx, symbols_offset + name_off))
            else:
                import_names.append("<import%d:fmt%d>" % (i, imports_format))
        # starts in image
        seg_count = u32(fx, starts_offset)
        seg_info = [u32(fx, starts_offset + 4 + i * 4) for i in range(seg_count)]
        image_base = 0
        for (sname, vmaddr, vmsize, fileoff, filesize) in self.segments:
            if sname == "__TEXT":
                image_base = vmaddr
                break
        for si, info_off in enumerate(seg_info):
            if info_off == 0:
                continue
            so = starts_offset + info_off
            size, page_size, pointer_format = struct.unpack_from("<IHH", fx, so)
            # arm64e 链式指针 next 以 8 字节为单位（其余 64 位格式为 4 字节）——
            # ATHelper.dylib（pfmt=12/USERLAND24）此前只解出 8 个 fixup，superclass 全成 bad-cstr，根因在此
            stride = 8 if pointer_format in (1, 7, 9, 12) else 4
            segment_offset = u64(fx, so + 8)
            max_valid = u32(fx, so + 16)
            page_count = struct.unpack_from("<H", fx, so + 20)[0]
            for pi in range(page_count):
                page_start = struct.unpack_from("<H", fx, so + 22 + pi * 2)[0]
                if page_start == 0xFFFF:
                    continue
                addr = segment_offset + pi * page_size + page_start
                # chained_fixups 的 segment_offset 对非 0 基镜像(OPEN: __TEXT vmaddr=0x100000000)
                # 是相对 image base 的偏移，需要补上 image_base 才能落到段表地址空间
                if self.vm_to_off_raw(addr) is None and image_base:
                    cand = image_base + addr
                    if self.vm_to_off_raw(cand) is not None:
                        addr = cand
                while True:
                    v = self._read_vm_u64(addr)
                    if v is None:
                        break
                    if pointer_format in (2, 6):     # PTR_64 / PTR_64_OFFSET
                        bind = (v >> 63) & 1
                        nxt = (v >> 51) & 0xFFF
                        if bind:
                            ordinal = v & 0xFFFFFF
                            addend = (v >> 24) & 0xFF
                            nm = import_names[ordinal] if ordinal < len(import_names) else "<ord%d>" % ordinal
                            self.fixups[addr] = ("bind", nm, addend)
                        else:
                            target = v & 0xFFFFFFFFF
                            high8 = (v >> 36) & 0xFF
                            if pointer_format == 6 and image_base:
                                # PTR_64_OFFSET: target 是相对 image base 的偏移
                                target = image_base + target
                            self.fixups[addr] = ("rebase", (high8 << 56) | target)
                    elif pointer_format in (1,):     # PTR_32（本工具只需 64 位，不跟链）
                        break
                    elif pointer_format in (7, 9, 12):  # ARM64E / ARM64E_KERNEL / ARM64E_USERLAND24
                        bind = (v >> 62) & 1
                        is_auth = (v >> 63) & 1
                        nxt = (v >> 51) & 0x7FF
                        if bind:
                            ordinal = v & 0xFFFFFF
                            nm = import_names[ordinal] if ordinal < len(import_names) else "<ord%d>" % ordinal
                            self.fixups[addr] = ("bind", nm, 0)
                        else:
                            target = v & 0xFFFFFFFFF
                            if image_base and self.vm_to_off_raw(target) is None:
                                target = image_base + target
                            self.fixups[addr] = ("rebase", target)
                    else:
                        break
                    if nxt == 0:
                        break
                    addr += nxt * stride

    @staticmethod
    def _fx_cstr(fx, off):
        if off >= len(fx):
            return "<oob>"
        end = fx.find(b"\0", off)
        if end < 0:
            end = len(fx)
        return fx[off:end].decode("utf-8", "replace")

    # ---------------- vm <-> file ----------------
    def vm_to_off_raw(self, addr):
        for (name, vmaddr, vmsize, fileoff, filesize) in self.segments:
            if vmaddr <= addr < vmaddr + filesize:
                return fileoff + (addr - vmaddr)
        return None

    def norm(self, addr):
        """样本段表 vmaddr 是 0 基，但 fixups / 段内指针可能带 image base(0x100000000)，
        这里把地址归一到段表使用的 0 基 VM 地址。"""
        if addr is None:
            return None
        if not addr:
            return 0
        if self.vm_to_off_raw(addr) is not None:
            return addr
        if addr >= (1 << 32):
            low = addr & 0xFFFFFFFF
            if self.vm_to_off_raw(low) is not None:
                return low
            # 极少数镜像 image base 不是 2^32 的整数倍：拿 __TEXT vmaddr 做推断
            for (name, vmaddr, vmsize, fileoff, filesize) in self.segments:
                if name == "__TEXT" and vmaddr:
                    cand = addr - (vmaddr & ~0xFFFFFFFF)
                    if self.vm_to_off_raw(cand) is not None:
                        return cand
        return addr

    def vm_to_off(self, addr):
        return self.vm_to_off_raw(self.norm(addr))

    def _read_vm_u64(self, addr):
        o = self.vm_to_off(addr)
        if o is None or o + 8 > len(self.d):
            return None
        return u64(self.d, o)

    def read(self, addr, n):
        o = self.vm_to_off(addr)
        if o is None:
            return b""
        return self.d[o:o + n]

    def cstr(self, addr):
        o = self.vm_to_off(addr)
        if o is None:
            return "<bad-cstr@0x%x>" % addr
        end = self.d.find(b"\0", o)
        if end < 0:
            end = min(len(self.d), o + 256)
        return self.d[o:end].decode("utf-8", "replace")

    # ---------------- pointer resolution ----------------
    def ptr(self, addr):
        """读一个 8 字节指针并应用 chained fixups 解析。返回 (kind, value)。
        kind = 'rebase' -> value 为归一化后的 vmaddr；'bind' -> value 为符号名；'raw' 未命中 fixups。"""
        addr = self.norm(addr)
        if addr in self.fixups:
            k = self.fixups[addr][0]
            v = self.fixups[addr][1]
            return (k, self.norm(v) if k == "rebase" else v)
        v = self._read_vm_u64(addr)
        if v is None:
            return ("null", 0)
        return ("raw", self.norm(v))

    def ptr_addr(self, addr):
        """返回 rebase 之后的 vmaddr（bind/无效返回 None）。"""
        k, v = self.ptr(addr)
        if k == "rebase":
            return v
        if k == "raw" and v:
            return v
        return None

    def _wa(self, addr):
        """安全取指针：返回归一化后的 vmaddr，失败返回 0。"""
        try:
            r = self.ptr_addr(addr)
        except Exception:
            return 0
        return r or 0

    def str_at_ptrfield(self, addr):
        """解引用一层指针取 C 字符串（若指向 selref 再解一层）。"""
        k, v = self.ptr(addr)
        if k == "bind":
            return "<bind:%s>" % v
        if not v:
            return ""
        s = self.cstr(v)
        if s and not s.startswith("<bad") and all(32 <= ord(c) < 127 for c in s[:w] if False) or s:
            # 检查是否像 selector 字符串；若不像，可能是指向 selref 的指针 -> 再解一层
            if len(s) >= 1 and (s[0] == "-" or s[0] == "+" or s[0] == "@" or s[0] == ":" or s[0].isalpha() or s[0] == "_"):
                return s
            v2 = self._read_vm_u64(v)
            if v2:
                return self.cstr(v2)
            return s
        return s

    def selname(self, addr):
        """方法 entry 的 name 字段：可能是直接 C 字符串指针，也可能指向 __objc_selrefs。"""
        k, v = self.ptr(addr)
        if k == "bind":
            return "<bind:%s>" % v
        if not v:
            return ""
        s = self.cstr(v)
        # 看 v 附近内容是否像 C 字符串（selector 字符集）
        if s and all(32 <= ord(c) < 127 for c in s if c != "\0") and len(s) < 200 and " " not in s:
            return s
        # 否则 v 是 selref：里面存的是字符串指针（可能再 fixups）
        k2, v2 = self.ptr(v)
        if k2 in ("rebase", "raw") and v2:
            return self.cstr(v2)
        return s

    # ---------------- objc structures ----------------
    def dump(self):
        text_secs = {s[1]: s for s in self.sections}
        classes = []

        def classlist_values(secname):
            sec = None
            for (sg, sn, addr, size, soff) in self.sections:
                if sn == secname:
                    sec = (addr, size)
                    break
            if not sec:
                return []
            addr, size = sec
            n = size // 8
            out = []
            for i in range(n):
                a = self.ptr_addr(addr + i * 8)
                if a:
                    out.append(a)
            return out

        for cls_addr in classlist_values("__objc_classlist"):
            info = self._read_class(cls_addr)
            if info:
                classes.append(info)
        cats = []
        for cat_addr in classlist_values("__objc_catlist"):
            info = self._read_category(cat_addr)
            if info:
                cats.append(info)
        return classes, cats

    def _read_methods(self, lst_addr):
        """返回 [(kind:'+'/'-', sel, types, imp)]，已处理 relative method list。"""
        if not lst_addr:
            return []
        hdr = self.read(lst_addr, 8)
        if len(hdr) < 8:
            return []
        entsize_flags, count = struct.unpack_from("<II", hdr, 0)
        if count == 0 or count > 20000:
            return []
        small = bool(entsize_flags & 0x80000000)  # method_list_t relative
        entsize = entsize_flags & 0xFFFF
        out = []
        if small:
            # 相对方法列表：name/types 偏移相对 entry 自身地址；
            # name 一般直接指向 __objc_methname 字符串，也可能指向 __objc_selrefs 槽位（再解一层）。
            step = entsize if entsize else 12
            for i in range(count):
                ea = lst_addr + 8 + i * step
                rawm = self.read(ea, 12)
                if len(rawm) < 12:
                    break
                name_off, types_off, imp_off = struct.unpack_from("<iii", rawm, 0)
                # 相对方法列表：每个偏移相对「该字段自身地址」
                #   name @ ea+0, types @ ea+4, imp @ ea+8
                sel = self._resolve_sel(ea + name_off) if name_off else ""

                t = self.cstr(ea + 4 + types_off) if types_off else ""
                imp = ea + 8 + imp_off
                out.append(("-", sel, t, imp))
        else:
            for i in range(count):
                ea = lst_addr + 8 + i * 24
                raw = self.read(ea, 24)
                if len(raw) < 24:
                    break
                sel = self.selname(ea)
                t = self._ptr_str(ea + 8)
                imp = self._wa(ea + 16)
                out.append(("-", sel, t, imp))
        # 第一个字符一般是类型编码的 kind（"v16@0:8" 之类）
        fixed = []
        for (kind, sel, t, imp) in out:
            k2 = kind
            if t.startswith("@"):
                # 从 sel 不判断；用 imp 做不到；method type 编码首字符：v/i/@ 等
                pass
            fixed.append((k2, sel, t, imp))
        return fixed

    def _resolve_sel(self, addr):
        """相对方法列表的 name 目标地址：可能是 C 字符串本身，也可能是 selref 槽位。"""
        s = self.cstr(addr)
        if s and not s.startswith("<bad") and self._printable_sel(s):
            return s
        p = self.ptr_addr(addr)
        if p:
            s2 = self.cstr(p)
            if s2 and not s2.startswith("<bad"):
                return s2
        return s

    @staticmethod
    def _printable_sel(s):
        if not s:
            return False
        if any(ord(c) < 32 or ord(c) > 126 for c in s):
            return False
        return len(s) < 300 and " " not in s

    def _ptr_str(self, addr):
        k, v = self.ptr(addr)
        if k == "bind":
            return "<bind:%s>" % v
        if not v:
            return ""
        return self.cstr(v)

    def _read_class(self, cls_addr):
        raw = self.read(cls_addr, 40)
        if len(raw) < 40:
            return None
        isa = self._wa(cls_addr)
        superclass = self._wa(cls_addr + 8)
        data = self._wa(cls_addr + 32)
        data_addr = data & ~0x7
        if not data_addr:
            return None
        ro = self.read(data_addr, 72)
        if len(ro) < 72:
            return None
        (flags, instanceStart, instanceSize, reserved_, ivarLayout, name_ptr,
         baseMethods, baseProtocols, ivars, weakIvarLayout, baseProperties) = struct.unpack_from("<IIIIQQQQQQQ", ro, 0)
        # class_ro_t 内的指针同样受 chained fixups 影响，必须用 ptr_addr 归一化
        name_ptr = self._wa(data_addr + 24) or name_ptr
        baseMethods = self._wa(data_addr + 32) or baseMethods
        baseProtocols = self._wa(data_addr + 40) or baseProtocols
        ivars = self._wa(data_addr + 48) or ivars
        baseProperties = self._wa(data_addr + 64) or baseProperties
        name = self.cstr(name_ptr) if name_ptr else "?"
        super_name = ""
        if superclass:
            sup = superclass
            if sup:
                sdata = self._wa(sup + 32)
                if sdata:
                    sro = sdata & ~0x7
                    sname = self._wa(sro + 24)
                    if sname:
                        super_name = self.cstr(sname)
        if not super_name:
            # 父类是外部符号（bind）时 _wa 返回 0：用 fixups bind 符号名还原（ATHelper/AFNetworking 这类）
            k_sup, v_sup = self.ptr(cls_addr + 8)
            if k_sup == "bind":
                nm = v_sup
                for pref in ("_OBJC_CLASS_$_", "OBJC_CLASS_$_", "_OBJC_METACLASS_$_", "OBJC_METACLASS_$_"):
                    if nm.startswith(pref):
                        nm = nm[len(pref):]
                        break
                super_name = nm
        # class methods: metaclass isa -> its class_ro_t.baseMethods
        class_methods = []
        if isa:
            meta_data = self._wa(isa + 32)
            if meta_data:
                mro = meta_data & ~0x7
                mbase = self._wa(mro + 32)
                if mbase:
                    for (k, sel, t, imp) in self._read_methods(mbase):
                        class_methods.append(("+", sel, t, imp))
        inst_methods = [("-", sel, t, imp) for (k, sel, t, imp) in self._read_methods(baseMethods)]
        protocols = self._read_protocols(baseProtocols)
        props = self._read_properties(baseProperties)
        ivar_list = self._read_ivars(ivars)
        return {
            "addr": cls_addr, "name": name, "super": super_name or "NSObject",
            "methods": class_methods + inst_methods,
            "ivars": ivar_list, "props": props, "protocols": protocols,
        }

    def _read_protocols(self, addr):
        if not addr:
            return []
        raw = self.read(addr, 8)
        if len(raw) < 8:
            return []
        count = u64(raw, 0)
        if count > 500:
            return []
        out = []
        for i in range(count):
            p = self.ptr_addr(addr + 8 + i * 8)
            if not p:
                continue
            nm_ptr = self._wa(p + 8) or self._read_vm_u64(p + 8)
            if nm_ptr:
                s = self.cstr(nm_ptr)
                if s.startswith("<bad"):
                    # 带 image base(0x100000000) 的协议名指针：剥低 32 位再试
                    s2 = self.cstr(nm_ptr & 0xFFFFFFFF)
                    if not s2.startswith("<bad"):
                        s = s2
                out.append(s)
        return out

    def _read_properties(self, addr):
        if not addr:
            return []
        raw = self.read(addr, 8)
        if len(raw) < 8:
            return []
        entsize, count = struct.unpack_from("<II", raw, 0)
        if count > 2000:
            return []
        out = []
        for i in range(count):
            ea = addr + 8 + i * entsize if entsize else addr + 8 + i * 16
            k1, v1 = self.ptr(ea)
            k2, v2 = self.ptr(ea + 8)
            if k1 == "bind" or k2 == "bind":
                continue
            nm = self.cstr(v1) if v1 else ""
            at = self.cstr(v2) if v2 else ""
            if nm:
                out.append((nm, at))
        return out

    def _read_ivars(self, addr):
        if not addr:
            return []
        raw = self.read(addr, 8)
        if len(raw) < 8:
            return []
        entsize, count = struct.unpack_from("<II", raw, 0)
        if count > 2000:
            return []
        out = []
        # ivar_t: offset_ptr(8), name_ptr(8), type_ptr(8), alignment_raw u32, size u32 -> 32 bytes (align 4)
        for i in range(count):
            ea = addr + 8 + i * (entsize if entsize else 32)
            raw2 = self.read(ea, 24)
            if len(raw2) < 24:
                break
            offp = self._wa(ea)
            namep = self._wa(ea + 8)
            typep = self._wa(ea + 16)
            nm = self.cstr(namep) if namep else ""
            ty = self.cstr(typep) if typep else ""
            size = u32(self.read(ea + 28, 4), 0) if len(self.read(ea + 28, 4)) == 4 else 0
            if nm:
                out.append((nm, ty, size))
        return out

    def _read_category(self, cat_addr):
        raw = self.read(cat_addr, 48)
        if len(raw) < 48:
            return None
        namep = self._wa(cat_addr)
        clsp = self._wa(cat_addr + 8)
        imeth = self._wa(cat_addr + 16)
        cmeth = self._wa(cat_addr + 24)
        protos = self._wa(cat_addr + 32)
        props = self._wa(cat_addr + 40)
        name = self.cstr(namep) if namep else ""
        cls = clsp
        cls_name = ""
        if cls:
            data = self._wa(cls + 32)
            if data:
                sname = self._wa((data & ~0x7) + 24)
                if sname:
                    cls_name = self.cstr(sname)
        if not cls_name:
            # category_t.cls 也可能通过 bind 指向外部类符号 _OBJC_CLASS_$_NSURLSession
            k, v = self.ptr(cat_addr + 8)
            if k == "bind":
                cls_name = v
                if cls_name.startswith("_OBJC_CLASS_$_"):
                    cls_name = cls_name[len("_OBJC_CLASS_$_"):]
                elif cls_name.startswith("OBJC_CLASS_$_"):
                    cls_name = cls_name[len("OBJC_CLASS_$_"):]
        return {
            "name": name, "cls": cls_name,
            "methods": [("+", s, t, i) for (_, s, t, i) in self._read_methods(cmeth)] +
                       [("-", s, t, i) for (_, s, t, i) in self._read_methods(imeth)],
            "props": self._read_properties(props),
        }


def render_h(m, classes, cats, name):
    L = []
    L.append("// %s — Objective-C 源码结构还原（tools/objc_dump.py 自 __objc_classlist 解析）" % name)
    L.append("// classes=%d categories=%d" % (len(classes), len(cats)))
    L.append("")
    for c in classes:
        hdr = "@interface %s" % c["name"]
        if c["super"] and c["super"] != c["name"]:
            hdr += " : %s" % c["super"]
        if c["protocols"]:
            hdr += " <%s>" % ", ".join(c["protocols"])
        L.append(hdr)
        if c["ivars"]:
            L.append("{")
            for (nm, ty, sz) in c["ivars"]:
                L.append("    %s;   // %s (%d bytes)" % (nm, ty, sz))
            L.append("}")
        for (nm, at) in c["props"]:
            L.append("@property %s %s;" % (at, nm))
        for (kind, sel, t, imp) in c["methods"]:
            L.append("%s (%s)%s;   // imp=0x%x types=%s" % (kind, "id", sel, imp or 0, t))
        L.append("@end")
        L.append("")
    for cat in cats:
        L.append("@interface %s (%s)" % (cat["cls"], cat["name"]))
        for (nm, at) in cat["props"]:
            L.append("@property %s %s;" % (at, nm))
        for (kind, sel, t, imp) in cat["methods"]:
            L.append("%s (%s)%s;   // imp=0x%x" % (kind, "id", sel, imp or 0))
        L.append("@end")
        L.append("")
    return "\n".join(L) + "\n"


def dump_one(path, outdir=None, quiet=False):
    m = MachO(path)
    classes, cats = m.dump()
    name = os.path.basename(path)
    text = render_h(m, classes, cats, name)
    if getattr(m, "fat_arch", None):
        ct, cs, off, size = m.fat_arch
        text = ("// universal(fat) 二进制，本文件仅解析切片 cputype=0x%x cpusubtype=0x%x off=0x%x size=0x%x\n"
                % (ct, cs, off, size)) + text
    if outdir:
        os.makedirs(outdir, exist_ok=True)
        o = os.path.join(outdir, name + ".h")
        with open(o, "w") as f:
            f.write(text)
    if not quiet:
        print("== %s: %d classes, %d categories" % (name, len(classes), len(cats)))
        for c in classes:
            print("   @%s : %s  (%d methods, %d props, %d ivars)" %
                  (c["name"], c["super"], len(c["methods"]), len(c["props"]), len(c["ivars"])))
        for cat in cats:
            print("   @%s (%s)  (%d methods)" % (cat["cls"], cat["name"], len(cat["methods"])))
    return classes, cats, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--all", metavar="ROOT", help="递归扫描 root 下所有 Mach-O 并全量 dump")
    ap.add_argument("--out", default=None, help="输出 .h 目录")
    ap.add_argument("--text", action="store_true", help="打印 .h 文本")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    targets = list(a.paths)
    if a.all:
        for root, _dirs, files in os.walk(a.all):
            for fn in files:
                p = os.path.join(root, fn)
                try:
                    with open(p, "rb") as f:
                        mg = f.read(4)
                        if mg in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf",
                                  b"\xbe\xba\xfe\xca", b"\xbf\xba\xfe\xca"):
                            targets.append(p)
                except OSError:
                    pass
    for p in targets:
        try:
            classes, cats, text = dump_one(p, a.out, a.quiet)
            if a.text:
                print(text)
        except Exception as e:  # noqa
            print("!! %s: %s" % (p, e), file=sys.stderr)


if __name__ == "__main__":
    main()
