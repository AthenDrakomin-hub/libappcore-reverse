// UserOffsetStore.h - lara.offset.%s 用户持久化偏移（样本 libuiopsersvc 的 user-set 偏移机制）
// 样本字符串证据（.slb-scratch/strings/Frameworks_libuiopsersvc.framework_libuiopsersvc.txt）:
//   :1421  lara.offset.%s                                  ← 键名前缀
//   :1425  (offs) (user-set) %s = 0x%x (default: 0x%x)     ← 32 位项
//   :1426  (offs) (user-set) %s = 0x%llx (default: 0x%llx) ← 64 位项
//   :1427  (offs) saved all offsets
//   :1437  (offs) loaded user-saved offsets above
//   :1301-1308  lara.kernprocoff / lara.allprocoff / lara.rootvnodeoff / lara.kernelcache_path /
//               lara.kernproc_size / lara.mac_proc_enforce_off / lara.t1sz_boot
//
// 用途: iOS 17 / 18 / 26 没有硬编码偏移表，除 libxpf 运行时解析外，样本还允许把
//       「手工量出来的偏移」用 lara.offset.<name> 存进 NSUserDefaults，下次启动直接读回。
#pragma once
#include <cstdint>
#include <cstddef>

namespace kernel {

class UserOffsetStore {
public:
    // 键名前缀（样本 :1421）
    static const char* KeyPrefix();          // "lara.offset."

    // 读取 <key>（传入裸名，如 "off_proc_p_proc_ro"），命中返回 true 并写 out
    // 未命中把 out 置为 fallback 并返回 false
    static bool Load(const char* key, uint64_t* out, uint64_t fallback);

    // 写入 / 删除
    static bool Save(const char* key, uint64_t value);
    static bool Remove(const char* key);
    static bool Has(const char* key);

    // 批量读取（按 names 顺序写 out_values / out_found），返回命中数
    static int LoadAll(const char* const* names, int count,
                       uint64_t* out_values, bool* out_found);

    // 已知的 19 个 IOffsetProvider 字段名（与 off_* 字符串一一对应）
    //   顺序与 XpfPatchfinder::XpfOffsetField 一致
    static const char* const* OffsetNames(int* count);

    // ---- 裸键读写（不带 lara.offset. 前缀，直接给完整键名）------------------
    // 样本 libuiopsersvc 的 7 个 lara.* 全局键（:1301-1308）：
    //   lara.kernprocoff / lara.allprocoff / lara.rootvnodeoff / lara.kernelcache_path
    //   lara.kernproc_size / lara.mac_proc_enforce_off / lara.t1sz_boot
    static bool LoadRaw(const char* full_key, uint64_t* out, uint64_t fallback);
    static bool SaveRaw(const char* full_key, uint64_t value);
    static bool RemoveRaw(const char* full_key);

    // ---- lara.* 全局键（:1301-1308）------------------------------------------
    // 数值型 6 项（lara.kernelcache_path 是字符串路径，不进数值结构）
    struct LaraGlobals {
        uint64_t kernprocoff = 0;           // lara.kernprocoff
        uint64_t allprocoff = 0;            // lara.allprocoff
        uint64_t rootvnodeoff = 0;          // lara.rootvnodeoff
        uint64_t kernproc_size = 0;         // lara.kernproc_size
        uint64_t mac_proc_enforce_off = 0;  // lara.mac_proc_enforce_off
        uint64_t t1sz_boot = 0;             // lara.t1sz_boot
        bool has_kernprocoff = false;
        bool has_allprocoff = false;
        bool has_rootvnodeoff = false;
        bool has_kernproc_size = false;
        bool has_mac_proc_enforce_off = false;
        bool has_t1sz_boot = false;
    };

    // 6 个 lara.* 数值键名（顺序与 LaraGlobals 的 6 个数值字段一致）
    static const char* const* LaraGlobalNames(int* count);

    // 读取全部 6 个 lara.* 数值键，返回命中个数（out 的 has_* 逐项标出）
    static int LoadLaraGlobals(LaraGlobals* out);

    // 写入全部「has_* 为 true」的键，返回写入个数
    static int SaveLaraGlobals(const LaraGlobals& in);

    // ---- 样本全部 80 个 off_* 偏移键（第 16 轮）-------------------------------
    //   来源: libuiopsersvc 字符串两段
    //     :1312-1335（24 项）off_thread_* / off_proc_* / off_ucred_* / off_task_* / off_vm_object_ref_count
    //     :1365-1420（56 项）off_inpcb_* / off_socket_* / off_protosw_* / off_kalloc_* /
    //                         off_thread_machine_* / off_proc_p_list_le_prev / off_filedesc_* /
    //                         off_fileglob_* / off_vnode_* / off_mount_* / off_namecache_* /
    //                         off_arm_saved_state* / off_ipc_* / off_vm_map_* / off_label_*
    //   与上面 19 个 IOffsetProvider 字段名是两套表：
    //     - kOffsetFieldNames 的 19 项是 IOffsetProvider 19 字段（与 xpf 19 字段同序），
    //       其中有 7 项在样本里没有同名键（off_ucred_cr_uid/ruid/svuid/gid/groups、
    //       off_ipc_port_ip_rights/off_ipc_port_ip_nsrequest —— 第 13 轮按语义造的名）；
    //     - 本表 80 项是样本原串（一字不改），落地到 lara.offset.<name>。
    static const char* const* SampleOffsetNames(int* count);   // 80，样本出现顺序

    // 19 个 IOffsetProvider 字段 → 80 项样本表里的同名键名（第 17 轮）
    //   field_index 取 XpfOffsetField（kXpfProcProcRO=0 … kXpfVMMapEntryLink=18）
    //   其中 12 项在样本里有同名键（返回样本原串），7 项是语义造名 → 返回 nullptr
    //   （7 项: off_ucred_cr_uid/ruid/svuid/gid/groups、off_ipc_port_ip_rights/nsrequest）
    static const char* FieldSampleName(int field_index);

    // 样本里其余 3 个 lara 串（不是偏移键，原样常量，顺序 = 样本行号序，第 17 轮）
    //   :1154 lara.log / :2228 com.lara.keychain / :2646 lara.keychainaks
    static const char* const* LaraAuxKeys(int* count);

    // 批量读写「80 项样本偏移键」（自动加 lara.offset. 前缀）
    //   out_values / out_found 可为 nullptr；返回命中数
    static int LoadSampleOffsets(uint64_t* out_values, bool* out_found);
    //   values / has 至少 values 非空；只写 has[i] 为 true 的项；返回写入数
    static int SaveSampleOffsets(const uint64_t* values, const bool* has);

    // ---- 字符串键（样本 libuiopsersvc :1304 lara.kernelcache_path）----------
    //   lara.kernelcache_path 的值是路径字符串（不是数值），单独一套读写；
    //   非 Darwin 仍是 key=value 文本行，Darwin 走 CFPreferences（CFString）。
    static bool LoadStringRaw(const char* full_key, char* out, size_t out_size);
    static bool SaveStringRaw(const char* full_key, const char* value);
    static bool RemoveStringRaw(const char* full_key);

    // ---- 其余 lara.* / 样本偏移键（:1307-1311）-------------------------------
    // 样本里这 4 个键没有 lara. 前缀，原样使用：
    //   t1sz_boot        （:1307，与 lara.t1sz_boot 并存：裸键=本次运行解析值，lara.=用户覆盖）
    //   smr_base         （:1309）
    //   sizeof_ipc_entry （:1310）
    //   pac_mask         （:1311）
    struct ExtraGlobals {
        uint64_t t1sz_boot = 0;         // t1sz_boot
        uint64_t smr_base = 0;          // smr_base
        uint64_t sizeof_ipc_entry = 0;  // sizeof_ipc_entry
        uint64_t pac_mask = 0;          // pac_mask
        bool has_t1sz_boot = false;
        bool has_smr_base = false;
        bool has_sizeof_ipc_entry = false;
        bool has_pac_mask = false;
    };
    static const char* const* ExtraGlobalNames(int* count);   // 4 个
    static int LoadExtraGlobals(ExtraGlobals* out);           // 返回命中数
    static int SaveExtraGlobals(const ExtraGlobals& in);      // 只写 has_* 为 true 的

    // ---- 非 Darwin 平台的落地实现（供 Linux 单测用）----
    // 设为 nullptr 关闭文件存储（默认）；Darwin 上走 CFPreferences（NSUserDefaults）
    static void SetFilePathForTesting(const char* path);
    static const char* FilePathForTesting();

private:
    static char s_file_path[512];
};

} // namespace kernel
