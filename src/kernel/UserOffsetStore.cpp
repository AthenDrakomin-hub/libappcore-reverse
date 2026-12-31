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

// 第 58 轮：Load / Save / Remove 三处重复的 `snprintf(full_key, sizeof(full_key), "%s%s",
//   KeyPrefix(), key)` 收口。语义逐项不变（调用方均已判 key 非空）。
static void FormatKey(const char* key, char* out, size_t out_size) {
    snprintf(out, out_size, "%s%s", UserOffsetStore::KeyPrefix(), key);
}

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
    FormatKey(key, full_key, sizeof(full_key));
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
    FormatKey(key, full_key, sizeof(full_key));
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
    FormatKey(key, full_key, sizeof(full_key));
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

// ---- 样本全部 80 个 off_* 偏移键（第 16 轮）---------------------------------
// 顺序 = 样本 libuiopsersvc strings 出现顺序：
//   :1312-1335（#0-#23，24 项）+ :1365-1420（#24-#79，56 项）
// 全部原串，一字不改。
static const char* const kSampleOffsetNames[] = {
    // ---- :1312-1335（thread / proc / ucred / task / vm_object）----
    "off_thread_t_tro",                    // #0
    "off_thread_ro_tro_proc",              // #1
    "off_thread_ro_tro_task",              // #2
    "off_thread_ctid",                     // #3
    "off_thread_options",                  // #4
    "off_thread_mutex_lck_mtx_data",       // #5
    "off_thread_machine_kstackptr",        // #6
    "off_thread_machine_jop_pid",          // #7
    "off_thread_machine_rop_pid",          // #8
    "off_thread_guard_exc_info_code",      // #9
    "off_thread_ast",                      // #10
    "off_thread_task_threads_next",        // #11
    "off_proc_p_proc_ro",                  // #12
    "off_proc_p_pid",                      // #13
    "off_proc_p_fd",                       // #14
    "off_proc_p_flag",                     // #15
    "off_proc_p_textvp",                   // #16
    "off_proc_p_name",                     // #17
    "off_proc_ro_pr_task",                 // #18
    "off_ucred_cr_label",                  // #19
    "off_task_itk_space",                  // #20
    "off_task_threads_next",               // #21
    "off_task_task_exc_guard",             // #22
    "off_vm_object_ref_count",             // #23
    // ---- :1365-1420（inpcb / socket / protosw / kalloc / thread / proc /
    //                  filedesc / fileglob / vnode / mount / namecache /
    //                  arm_saved_state / ipc / arm_kernel_saved_state /
    //                  vm_map / vm_object / vm_named_entry / label）----
    "off_inpcb_inp_list_le_next",          // #24
    "off_inpcb_inp_pcbinfo",               // #25
    "off_inpcb_inp_socket",                // #26
    "off_inpcb_inp_depend6_inp6_icmp6filt",// #27
    "off_inpcb_inp_depend6_inp6_chksum",   // #28
    "off_inpcbinfo_ipi_zone",              // #29
    "off_socket_so_usecount",              // #30
    "off_socket_so_proto",                 // #31
    "off_socket_so_background_thread",     // #32
    "off_protosw_pr_input",                // #33
    "off_kalloc_type_view_kt_zv_zv_name",  // #34
    "off_thread_machine_upcb",             // #35
    "off_thread_machine_contextdata",      // #36
    "off_thread_mach_exc_info_code",       // #37
    "off_thread_mach_exc_info_os_reason",  // #38
    "off_thread_mach_exc_info_exception_type", // #39
    "off_proc_p_list_le_next",             // #40
    "off_proc_p_list_le_prev",             // #41
    "off_proc_ro_p_ucred",                 // #42
    "off_task_map",                        // #43
    "off_filedesc_fd_ofiles",              // #44
    "off_filedesc_fd_cdir",                // #45
    "off_fileproc_fp_glob",                // #46
    "off_fileglob_fg_data",                // #47
    "off_fileglob_fg_flag",                // #48
    "off_vnode_v_ncchildren_tqh_first",    // #49
    "off_vnode_v_nclinks_lh_first",        // #50
    "off_vnode_v_parent",                  // #51
    "off_vnode_v_data",                    // #52
    "off_vnode_v_name",                    // #53
    "off_vnode_v_usecount",                // #54
    "off_vnode_v_iocount",                 // #55
    "off_vnode_v_writecount",              // #56
    "off_vnode_v_flag",                    // #57
    "off_vnode_v_mount",                   // #58
    "off_mount_mnt_flag",                  // #59
    "off_namecache_nc_vp",                 // #60
    "off_namecache_nc_child_tqe_next",     // #61
    "off_arm_saved_state64_lr",            // #62
    "off_arm_saved_state64_pc",            // #63
    "off_arm_saved_state_uss_ss_64",       // #64
    "off_ipc_space_is_table",              // #65
    "off_ipc_entry_ie_object",             // #66
    "off_ipc_port_ip_kobject",             // #65/#66 之后的 #67
    "off_arm_kernel_saved_state_sp",       // #68
    "off_vm_map_hdr",                      // #69
    "off_vm_map_header_nentries",          // #70
    "off_vm_map_entry_links_next",         // #71
    "off_vm_map_entry_vme_object_or_delta",// #72
    "off_vm_map_entry_vme_alias",          // #73
    "off_vm_map_header_links_next",        // #74
    "off_vm_object_vo_un1_vou_size",       // #75
    "off_vm_named_entry_backing_copy",     // #76
    "off_vm_named_entry_size",             // #77
    "off_label_l_perpolicy_amfi",          // #78
    "off_label_l_perpolicy_sandbox",       // #79
};

const char* const* UserOffsetStore::SampleOffsetNames(int* count) {
    if (count) *count = (int)(sizeof(kSampleOffsetNames) / sizeof(kSampleOffsetNames[0]));
    return kSampleOffsetNames;
}

int UserOffsetStore::LoadSampleOffsets(uint64_t* out_values, bool* out_found) {
    int n = (int)(sizeof(kSampleOffsetNames) / sizeof(kSampleOffsetNames[0]));
    return LoadAll(kSampleOffsetNames, n, out_values, out_found);
}

int UserOffsetStore::SaveSampleOffsets(const uint64_t* values, const bool* has) {
    if (!values) return 0;
    int n = (int)(sizeof(kSampleOffsetNames) / sizeof(kSampleOffsetNames[0]));
    int saved = 0;
    for (int i = 0; i < n; i++) {
        if (!has || has[i]) {
            if (Save(kSampleOffsetNames[i], values[i])) saved++;
        }
    }
    return saved;
}

// ---- 19 字段 → 80 项样本同名键（第 17 轮）-----------------------------------
// 与 XpfOffsetField 同序（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）。
// nullptr = 第 13 轮按语义造的名，样本里没有同名键（7 项）。
static const char* const kFieldSampleNames[19] = {
    "off_proc_p_proc_ro",                // kXpfProcProcRO
    "off_proc_ro_p_ucred",               // kXpfProcROUcred
    "off_proc_ro_pr_task",               // kXpfProcROTask
    "off_proc_p_pid",                    // kXpfProcPid
    "off_proc_p_list_le_next",           // kXpfProcListNext
    nullptr,                             // kXpfUcredUID      （样本无 off_ucred_cr_uid）
    nullptr,                             // kXpfUcredRUID     （样本无 off_ucred_cr_ruid）
    nullptr,                             // kXpfUcredSVUID    （样本无 off_ucred_cr_svuid）
    nullptr,                             // kXpfUcredGID      （样本无 off_ucred_cr_gid）
    nullptr,                             // kXpfUcredGroups   （样本无 off_ucred_cr_groups）
    "off_label_l_perpolicy_sandbox",     // kXpfLabelSandbox
    "off_label_l_perpolicy_amfi",        // kXpfLabelAMFI
    "off_task_itk_space",                // kXpfTaskItkSpace
    "off_task_map",                      // kXpfTaskVMMap
    "off_ipc_port_ip_kobject",           // kXpfIpcPortKObject
    nullptr,                             // kXpfIpcPortRights     （样本无 off_ipc_port_ip_rights）
    nullptr,                             // kXpfIpcPortNSRequests （样本无 off_ipc_port_ip_nsrequest）
    "off_vm_map_hdr",                    // kXpfVMMapHdr
    "off_vm_map_entry_links_next",       // kXpfVMMapEntryLink
};

const char* UserOffsetStore::FieldSampleName(int field_index) {
    if (field_index < 0 || field_index >= 19) return nullptr;
    return kFieldSampleNames[field_index];
}

// ---- 样本里其余 3 个 lara 串（不是偏移键，第 17 轮）-------------------------
// 顺序 = 样本行号序。原串，一字不改。
//   :1154 lara.log
//   :2228 com.lara.keychain
//   :2646 lara.keychainaks
static const char* const kLaraAuxKeys[3] = {
    "lara.log",            // :1154
    "com.lara.keychain",   // :2228
    "lara.keychainaks",    // :2646
};

const char* const* UserOffsetStore::LaraAuxKeys(int* count) {
    if (count) *count = (int)(sizeof(kLaraAuxKeys) / sizeof(kLaraAuxKeys[0]));
    return kLaraAuxKeys;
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

// 第 58 轮：LoadLaraGlobals / LoadExtraGlobals 共 10 段同形
//   「LoadRaw 一次 → 写 has_* + 值 + 计数」收口；v 在 helper 内每次重建为 0，语义同原 `v = 0;`
static void LoadOneRaw(const char* name, uint64_t* field, bool* has_flag, int* hit) {
    uint64_t v = 0;
    *has_flag = UserOffsetStore::LoadRaw(name, &v, 0);
    *field = v;
    if (*has_flag) (*hit)++;
}

// 第 58 轮：SaveLaraGlobals / SaveExtraGlobals 共 10 段同形
//   「has_* 为真且 SaveRaw 成功 → 计数」收口
static void SaveOneRaw(const char* name, uint64_t value, bool has_flag, int* saved) {
    if (has_flag && UserOffsetStore::SaveRaw(name, value)) (*saved)++;
}

int UserOffsetStore::LoadLaraGlobals(LaraGlobals* out) {
    if (!out) return 0;
    int hit = 0;

    LoadOneRaw(kLaraGlobalNames[0], &out->kernprocoff, &out->has_kernprocoff, &hit);
    LoadOneRaw(kLaraGlobalNames[1], &out->allprocoff, &out->has_allprocoff, &hit);
    LoadOneRaw(kLaraGlobalNames[2], &out->rootvnodeoff, &out->has_rootvnodeoff, &hit);
    LoadOneRaw(kLaraGlobalNames[3], &out->kernproc_size, &out->has_kernproc_size, &hit);
    LoadOneRaw(kLaraGlobalNames[4], &out->mac_proc_enforce_off, &out->has_mac_proc_enforce_off, &hit);
    LoadOneRaw(kLaraGlobalNames[5], &out->t1sz_boot, &out->has_t1sz_boot, &hit);

    return hit;
}

int UserOffsetStore::SaveLaraGlobals(const LaraGlobals& in) {
    int saved = 0;
    SaveOneRaw(kLaraGlobalNames[0], in.kernprocoff, in.has_kernprocoff, &saved);
    SaveOneRaw(kLaraGlobalNames[1], in.allprocoff, in.has_allprocoff, &saved);
    SaveOneRaw(kLaraGlobalNames[2], in.rootvnodeoff, in.has_rootvnodeoff, &saved);
    SaveOneRaw(kLaraGlobalNames[3], in.kernproc_size, in.has_kernproc_size, &saved);
    SaveOneRaw(kLaraGlobalNames[4], in.mac_proc_enforce_off, in.has_mac_proc_enforce_off, &saved);
    SaveOneRaw(kLaraGlobalNames[5], in.t1sz_boot, in.has_t1sz_boot, &saved);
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

    LoadOneRaw(kExtraGlobalNames[0], &out->t1sz_boot, &out->has_t1sz_boot, &hit);
    LoadOneRaw(kExtraGlobalNames[1], &out->smr_base, &out->has_smr_base, &hit);
    LoadOneRaw(kExtraGlobalNames[2], &out->sizeof_ipc_entry, &out->has_sizeof_ipc_entry, &hit);
    LoadOneRaw(kExtraGlobalNames[3], &out->pac_mask, &out->has_pac_mask, &hit);

    return hit;
}

int UserOffsetStore::SaveExtraGlobals(const ExtraGlobals& in) {
    int saved = 0;
    SaveOneRaw(kExtraGlobalNames[0], in.t1sz_boot, in.has_t1sz_boot, &saved);
    SaveOneRaw(kExtraGlobalNames[1], in.smr_base, in.has_smr_base, &saved);
    SaveOneRaw(kExtraGlobalNames[2], in.sizeof_ipc_entry, in.has_sizeof_ipc_entry, &saved);
    SaveOneRaw(kExtraGlobalNames[3], in.pac_mask, in.has_pac_mask, &saved);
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
