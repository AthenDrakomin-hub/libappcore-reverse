// UserOffsetStore.cpp - lara.offset.%s 用户持久化偏移实现
// Darwin: NSUserDefaults 等价物 CFPreferences（kCFPreferencesAnyApplication）
// 非 Darwin（单测）: 简单文本文件 key=0xHEX，每行一条
#include "kernel/UserOffsetStore.h"
#include <cstdio>
#include <cstring>
#include <cstdlib>

#if defined(__APPLE__)
#include <CoreFoundation/CoreFoundation.h>
#endif

namespace kernel {

char UserOffsetStore::s_file_path[512] = {0};

const char* UserOffsetStore::KeyPrefix() {
    return "lara.offset.";
}

// ---- 文件 fallback ----

static bool file_get(const char* path, const char* full_key, uint64_t* out) {
    if (!path || !*path) return false;
    FILE* f = fopen(path, "r");
    if (!f) return false;
    char line[512];
    bool found = false;
    while (fgets(line, sizeof(line), f)) {
        char* eq = strchr(line, '=');
        if (!eq) continue;
        *eq = '\0';
        if (strcmp(line, full_key) != 0) continue;
        // 只认数字值：字符串键（如 lara.kernelcache_path=/var/...）不算数值命中
        char* endp = nullptr;
        unsigned long long n = strtoull(eq + 1, &endp, 0);
        if (endp == eq + 1) continue;
        *out = (uint64_t)n;
        found = true;
        break;
    }
    fclose(f);
    return found;
}

static bool file_set(const char* path, const char* full_key, uint64_t value, bool remove) {
    if (!path || !*path) return false;
    // 读全部内容到内存，覆盖写回
    char buf[4096];
    size_t len = 0;
    FILE* f = fopen(path, "r");
    if (f) {
        len = fread(buf, 1, sizeof(buf) - 1, f);
        buf[len] = '\0';
        fclose(f);
    } else {
        buf[0] = '\0';
    }

    char out[8192];
    size_t olen = 0;
    bool replaced = false;
    const char* p = buf;
    while (*p) {
        const char* nl = strchr(p, '\n');
        size_t l = nl ? (size_t)(nl - p) : strlen(p);
        char line[512];
        if (l >= sizeof(line)) l = sizeof(line) - 1;
        memcpy(line, p, l);
        line[l] = '\0';

        char key_copy[512];
        snprintf(key_copy, sizeof(key_copy), "%s", line);
        char* eq = strchr(key_copy, '=');
        if (eq) *eq = '\0';
        if (strcmp(key_copy, full_key) == 0) {
            replaced = true;
            if (!remove) {
                olen += (size_t)snprintf(out + olen, sizeof(out) - olen, "%s=0x%llx\n",
                                         full_key, (unsigned long long)value);
            }
        } else if (line[0]) {
            olen += (size_t)snprintf(out + olen, sizeof(out) - olen, "%s\n", line);
        }
        if (!nl) break;
        p = nl + 1;
    }
    if (!replaced && !remove) {
        olen += (size_t)snprintf(out + olen, sizeof(out) - olen, "%s=0x%llx\n",
                                 full_key, (unsigned long long)value);
    }

    f = fopen(path, "w");
    if (!f) return false;
    fwrite(out, 1, olen, f);
    fclose(f);
    return true;
}

// ---- 公共接口 ----

bool UserOffsetStore::Load(const char* key, uint64_t* out, uint64_t fallback) {
    if (!key || !*key) {
        if (out) *out = fallback;
        return false;
    }
    char full_key[256];
    snprintf(full_key, sizeof(full_key), "%s%s", KeyPrefix(), key);
    return LoadRaw(full_key, out, fallback);
}

bool UserOffsetStore::LoadRaw(const char* full_key, uint64_t* out, uint64_t fallback) {
    if (!full_key || !*full_key) {
        if (out) *out = fallback;
        return false;
    }

#if defined(__APPLE__)
    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,
                                                  kCFStringEncodingUTF8);
    if (cfKey) {
        CFPropertyListRef val = CFPreferencesCopyAppValue(cfKey, kCFPreferencesAnyApplication);
        CFRelease(cfKey);
        if (val) {
            bool ok = false;
            if (CFGetTypeID(val) == CFNumberGetTypeID()) {
                long long n = 0;
                CFNumberGetValue((CFNumberRef)val, kCFNumberLongLongType, &n);
                if (out) *out = (uint64_t)n;
                ok = true;
            } else if (CFGetTypeID(val) == CFStringGetTypeID()) {
                char s[64] = {0};
                if (CFStringGetCString((CFStringRef)val, s, sizeof(s), kCFStringEncodingUTF8)) {
                    // 只认数字字符串：路径类字符串键（lara.kernelcache_path）不算数值命中
                    char* endp = nullptr;
                    unsigned long long n = strtoull(s, &endp, 0);
                    if (endp != s) {
                        if (out) *out = (uint64_t)n;
                        ok = true;
                    }
                }
            }
            CFRelease(val);
            if (ok) return true;
        }
    }
#endif

    uint64_t v = 0;
    if (file_get(s_file_path, full_key, &v)) {
        if (out) *out = v;
        return true;
    }
    if (out) *out = fallback;
    return false;
}

bool UserOffsetStore::Save(const char* key, uint64_t value) {
    if (!key || !*key) return false;
    char full_key[256];
    snprintf(full_key, sizeof(full_key), "%s%s", KeyPrefix(), key);
    return SaveRaw(full_key, value);
}

bool UserOffsetStore::SaveRaw(const char* full_key, uint64_t value) {
    if (!full_key || !*full_key) return false;

#if defined(__APPLE__)
    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,
                                                  kCFStringEncodingUTF8);
    long long n = (long long)value;
    CFNumberRef cfVal = CFNumberCreate(kCFAllocatorDefault, kCFNumberLongLongType, &n);
    if (cfKey && cfVal) {
        CFPreferencesSetAppValue(cfKey, cfVal, kCFPreferencesAnyApplication);
        CFPreferencesAppSynchronize(kCFPreferencesAnyApplication);
        CFRelease(cfKey);
        CFRelease(cfVal);
        return true;
    }
    if (cfKey) CFRelease(cfKey);
    if (cfVal) CFRelease(cfVal);
#endif

    return file_set(s_file_path, full_key, value, false);
}

bool UserOffsetStore::Remove(const char* key) {
    if (!key || !*key) return false;
    char full_key[256];
    snprintf(full_key, sizeof(full_key), "%s%s", KeyPrefix(), key);
    return RemoveRaw(full_key);
}

bool UserOffsetStore::RemoveRaw(const char* full_key) {
    if (!full_key || !*full_key) return false;

#if defined(__APPLE__)
    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,
                                                  kCFStringEncodingUTF8);
    if (cfKey) {
        CFPreferencesSetAppValue(cfKey, nullptr, kCFPreferencesAnyApplication);
        CFPreferencesAppSynchronize(kCFPreferencesAnyApplication);
        CFRelease(cfKey);
        return true;
    }
#endif

    return file_set(s_file_path, full_key, 0, true);
}

bool UserOffsetStore::Has(const char* key) {
    uint64_t v = 0;
    return Load(key, &v, 0);
}

int UserOffsetStore::LoadAll(const char* const* names, int count,
                             uint64_t* out_values, bool* out_found) {
    if (!names || count <= 0) return 0;
    int hit = 0;
    for (int i = 0; i < count; i++) {
        const char* n = names[i];
        if (!n) continue;
        uint64_t v = 0;
        bool ok = Load(n, &v, 0);
        if (out_values) out_values[i] = v;
        if (out_found) out_found[i] = ok;
        if (ok) hit++;
    }
    return hit;
}

// 与 XpfPatchfinder::XpfOffsetField / IOffsetProvider 19 字段同序
static const char* const kOffsetFieldNames[] = {
    "off_proc_p_proc_ro",
    "off_proc_ro_p_ucred",
    "off_proc_ro_pr_task",
    "off_proc_p_pid",
    "off_proc_p_list_le_next",
    "off_ucred_cr_uid",
    "off_ucred_cr_ruid",
    "off_ucred_cr_svuid",
    "off_ucred_cr_gid",
    "off_ucred_cr_groups",
    "off_label_l_perpolicy_sandbox",
    "off_label_l_perpolicy_amfi",
    "off_task_itk_space",
    "off_task_map",
    "off_ipc_port_ip_kobject",
    "off_ipc_port_ip_rights",
    "off_ipc_port_ip_nsrequest",
    "off_vm_map_hdr",
    "off_vm_map_entry_links_next",
};

const char* const* UserOffsetStore::OffsetNames(int* count) {
    if (count) *count = (int)(sizeof(kOffsetFieldNames) / sizeof(kOffsetFieldNames[0]));
    return kOffsetFieldNames;
}

// ---- lara.* 全局键（样本 :1301-1308）----------------------------------------
// 顺序: kernprocoff / allprocoff / rootvnodeoff / kernproc_size /
//       mac_proc_enforce_off / t1sz_boot
static const char* const kLaraGlobalNames[6] = {
    "lara.kernprocoff",
    "lara.allprocoff",
    "lara.rootvnodeoff",
    "lara.kernproc_size",
    "lara.mac_proc_enforce_off",
    "lara.t1sz_boot",
};

const char* const* UserOffsetStore::LaraGlobalNames(int* count) {
    if (count) *count = 6;
    return kLaraGlobalNames;
}

int UserOffsetStore::LoadLaraGlobals(LaraGlobals* out) {
    if (!out) return 0;
    int hit = 0;
    uint64_t v = 0;

    out->has_kernprocoff = LoadRaw(kLaraGlobalNames[0], &v, 0);
    out->kernprocoff = v;
    if (out->has_kernprocoff) hit++;

    v = 0;
    out->has_allprocoff = LoadRaw(kLaraGlobalNames[1], &v, 0);
    out->allprocoff = v;
    if (out->has_allprocoff) hit++;

    v = 0;
    out->has_rootvnodeoff = LoadRaw(kLaraGlobalNames[2], &v, 0);
    out->rootvnodeoff = v;
    if (out->has_rootvnodeoff) hit++;

    v = 0;
    out->has_kernproc_size = LoadRaw(kLaraGlobalNames[3], &v, 0);
    out->kernproc_size = v;
    if (out->has_kernproc_size) hit++;

    v = 0;
    out->has_mac_proc_enforce_off = LoadRaw(kLaraGlobalNames[4], &v, 0);
    out->mac_proc_enforce_off = v;
    if (out->has_mac_proc_enforce_off) hit++;

    v = 0;
    out->has_t1sz_boot = LoadRaw(kLaraGlobalNames[5], &v, 0);
    out->t1sz_boot = v;
    if (out->has_t1sz_boot) hit++;

    return hit;
}

int UserOffsetStore::SaveLaraGlobals(const LaraGlobals& in) {
    int saved = 0;
    if (in.has_kernprocoff && SaveRaw(kLaraGlobalNames[0], in.kernprocoff)) saved++;
    if (in.has_allprocoff && SaveRaw(kLaraGlobalNames[1], in.allprocoff)) saved++;
    if (in.has_rootvnodeoff && SaveRaw(kLaraGlobalNames[2], in.rootvnodeoff)) saved++;
    if (in.has_kernproc_size && SaveRaw(kLaraGlobalNames[3], in.kernproc_size)) saved++;
    if (in.has_mac_proc_enforce_off && SaveRaw(kLaraGlobalNames[4], in.mac_proc_enforce_off)) saved++;
    if (in.has_t1sz_boot && SaveRaw(kLaraGlobalNames[5], in.t1sz_boot)) saved++;
    return saved;
}

// ---- 字符串键（样本 :1304 lara.kernelcache_path）----------------------------
// 非 Darwin 文件：key=value（value 原样，不按 0x 解析）
static bool file_get_str(const char* path, const char* full_key,
                         char* out, size_t out_size) {
    if (!path || !*path || !full_key || !*full_key) return false;
    FILE* f = fopen(path, "r");
    if (!f) return false;
    char line[1024];
    bool found = false;
    while (fgets(line, sizeof(line), f)) {
        char* nl = strchr(line, '\n');
        if (nl) *nl = '\0';
        char* eq = strchr(line, '=');
        if (!eq) continue;
        *eq = '\0';
        if (strcmp(line, full_key) != 0) continue;
        if (out && out_size) snprintf(out, out_size, "%s", eq + 1);
        found = true;
        break;
    }
    fclose(f);
    return found;
}

static bool file_set_str(const char* path, const char* full_key,
                         const char* value, bool remove) {
    if (!path || !*path || !full_key || !*full_key) return false;
    char buf[4096];
    size_t len = 0;
    FILE* f = fopen(path, "r");
    if (f) {
        len = fread(buf, 1, sizeof(buf) - 1, f);
        buf[len] = '\0';
        fclose(f);
    } else {
        buf[0] = '\0';
    }

    char out[8192];
    size_t olen = 0;
    bool replaced = false;
    const char* p = buf;
    while (*p) {
        const char* nl = strchr(p, '\n');
        size_t l = nl ? (size_t)(nl - p) : strlen(p);
        char line[1024];
        if (l >= sizeof(line)) l = sizeof(line) - 1;
        memcpy(line, p, l);
        line[l] = '\0';

        char key_copy[1024];
        snprintf(key_copy, sizeof(key_copy), "%s", line);
        char* eq = strchr(key_copy, '=');
        if (eq) *eq = '\0';
        if (strcmp(key_copy, full_key) == 0) {
            replaced = true;
            if (!remove && value) {
                olen += (size_t)snprintf(out + olen, sizeof(out) - olen, "%s=%s\n",
                                         full_key, value);
            }
        } else if (line[0]) {
            olen += (size_t)snprintf(out + olen, sizeof(out) - olen, "%s\n", line);
        }
        if (!nl) break;
        p = nl + 1;
    }
    if (!replaced && !remove && value) {
        olen += (size_t)snprintf(out + olen, sizeof(out) - olen, "%s=%s\n", full_key, value);
    }

    f = fopen(path, "w");
    if (!f) return false;
    fwrite(out, 1, olen, f);
    fclose(f);
    return true;
}

bool UserOffsetStore::LoadStringRaw(const char* full_key, char* out, size_t out_size) {
    if (!full_key || !*full_key) return false;
#if defined(__APPLE__)
    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,
                                                  kCFStringEncodingUTF8);
    if (cfKey) {
        CFPropertyListRef val = CFPreferencesCopyAppValue(cfKey, kCFPreferencesAnyApplication);
        CFRelease(cfKey);
        if (val) {
            bool ok = false;
            if (CFGetTypeID(val) == CFStringGetTypeID()) {
                char s[1024] = {0};
                if (CFStringGetCString((CFStringRef)val, s, sizeof(s), kCFStringEncodingUTF8)) {
                    if (out && out_size) snprintf(out, out_size, "%s", s);
                    ok = true;
                }
            }
            CFRelease(val);
            return ok;
        }
    }
#endif
    return file_get_str(s_file_path, full_key, out, out_size);
}

bool UserOffsetStore::SaveStringRaw(const char* full_key, const char* value) {
    if (!full_key || !*full_key) return false;
    if (!value) return RemoveStringRaw(full_key);
#if defined(__APPLE__)
    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,
                                                  kCFStringEncodingUTF8);
    CFStringRef cfVal = CFStringCreateWithCString(kCFAllocatorDefault, value,
                                                  kCFStringEncodingUTF8);
    if (cfKey && cfVal) {
        CFPreferencesSetAppValue(cfKey, cfVal, kCFPreferencesAnyApplication);
        CFPreferencesAppSynchronize(kCFPreferencesAnyApplication);
        CFRelease(cfKey);
        CFRelease(cfVal);
        return true;
    }
    if (cfKey) CFRelease(cfKey);
    if (cfVal) CFRelease(cfVal);
#endif
    return file_set_str(s_file_path, full_key, value, false);
}

bool UserOffsetStore::RemoveStringRaw(const char* full_key) {
    if (!full_key || !*full_key) return false;
#if defined(__APPLE__)
    CFStringRef cfKey = CFStringCreateWithCString(kCFAllocatorDefault, full_key,
                                                  kCFStringEncodingUTF8);
    if (cfKey) {
        CFPreferencesSetAppValue(cfKey, nullptr, kCFPreferencesAnyApplication);
        CFPreferencesAppSynchronize(kCFPreferencesAnyApplication);
        CFRelease(cfKey);
        return true;
    }
#endif
    return file_set_str(s_file_path, full_key, nullptr, true);
}

// ---- 其余 lara.* / 样本偏移键（:1307-1311，无 lara. 前缀）--------------------
static const char* const kExtraGlobalNames[4] = {
    "t1sz_boot",          // :1307
    "smr_base",           // :1309
    "sizeof_ipc_entry",   // :1310
    "pac_mask",           // :1311
};

const char* const* UserOffsetStore::ExtraGlobalNames(int* count) {
    if (count) *count = 4;
    return kExtraGlobalNames;
}

int UserOffsetStore::LoadExtraGlobals(ExtraGlobals* out) {
    if (!out) return 0;
    int hit = 0;
    uint64_t v = 0;

    out->has_t1sz_boot = LoadRaw(kExtraGlobalNames[0], &v, 0);
    out->t1sz_boot = v;
    if (out->has_t1sz_boot) hit++;

    v = 0;
    out->has_smr_base = LoadRaw(kExtraGlobalNames[1], &v, 0);
    out->smr_base = v;
    if (out->has_smr_base) hit++;

    v = 0;
    out->has_sizeof_ipc_entry = LoadRaw(kExtraGlobalNames[2], &v, 0);
    out->sizeof_ipc_entry = v;
    if (out->has_sizeof_ipc_entry) hit++;

    v = 0;
    out->has_pac_mask = LoadRaw(kExtraGlobalNames[3], &v, 0);
    out->pac_mask = v;
    if (out->has_pac_mask) hit++;

    return hit;
}

int UserOffsetStore::SaveExtraGlobals(const ExtraGlobals& in) {
    int saved = 0;
    if (in.has_t1sz_boot && SaveRaw(kExtraGlobalNames[0], in.t1sz_boot)) saved++;
    if (in.has_smr_base && SaveRaw(kExtraGlobalNames[1], in.smr_base)) saved++;
    if (in.has_sizeof_ipc_entry && SaveRaw(kExtraGlobalNames[2], in.sizeof_ipc_entry)) saved++;
    if (in.has_pac_mask && SaveRaw(kExtraGlobalNames[3], in.pac_mask)) saved++;
    return saved;
}

void UserOffsetStore::SetFilePathForTesting(const char* path) {
    if (path) {
        snprintf(s_file_path, sizeof(s_file_path), "%s", path);
    } else {
        s_file_path[0] = '\0';
    }
}

const char* UserOffsetStore::FilePathForTesting() {
    return s_file_path;
}

} // namespace kernel
