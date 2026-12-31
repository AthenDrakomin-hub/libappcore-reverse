// ucred_stealer_accessor_test.cpp - 第 21 轮单测：KernelUcredStealer 迁到 kernel::KernelStructAccessor
//   验证：
//     - 默认 UseAccessor() == true；SetUseAccessor(false) 回退旧直读路径仍可用
//     - FindCurrentProc：allproc 链表遍历找到 pid == getpid() 的 proc
//     - BackupUcred / PatchUID / RestoreUcred / PatchGroups 走 accessor 四个方法
//     - Steal 全流程（TestOffsetProvider 提供 Allproc）
//     - 19 偏移全 0 的 provider：FindCurrentProc 返回 0 且 read_calls == 0（不下发 0 偏移读）
// 可在 Linux 上编译运行（不需要 Darwin）：
//   g++ -std=c++17 -O0 -Wall -Wextra -Iinclude tests/ucred_stealer_accessor_test.cpp \
//       src/permissions/KernelUcredStealer.cpp src/permissions/SecuritydFirstPath.cpp \
//       src/kernel/KernelStructAccessor.cpp src/kernel/XpfPatchfinder.cpp \
//       src/kernel/UserOffsetStore.cpp src/kernel/VersionSupport.cpp \
//       src/kernel/VersionedOffsetProvider.cpp -ldl -o .slb-scratch/ucred_stealer_accessor_test
#include "kernel/IKernelMemory.h"
#include "kernel/IOffsetProvider.h"
#include "kernel/KernelStructAccessor.h"
#include "kernel/UserOffsetStore.h"
#include "permissions/KernelUcredStealer.h"
#include <cstdio>
#include <cstring>
#include <map>
#include <unistd.h>

using namespace kernel;
using namespace permissions;

static int g_fails = 0;
static int g_checks = 0;

#define CHECK(cond)                                                            \
    do {                                                                       \
        g_checks++;                                                            \
        if (!(cond)) {                                                         \
            printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond);             \
            g_fails++;                                                         \
        }                                                                      \
    } while (0)

class MockKernelMemory : public IKernelMemory {
public:
    std::map<uint64_t, uint8_t> mem;
    int read_calls = 0;
    int write_calls = 0;

    void Put(uint64_t addr, const void* p, size_t n) {
        const uint8_t* b = (const uint8_t*)p;
        for (size_t i = 0; i < n; i++) mem[addr + i] = b[i];
    }
    void PutU32(uint64_t addr, uint32_t v) { Put(addr, &v, sizeof(v)); }
    void PutU64(uint64_t addr, uint64_t v) { Put(addr, &v, sizeof(v)); }
    uint32_t GetU32(uint64_t addr) const {
        uint32_t v = 0;
        for (int i = 0; i < 4; i++) {
            auto it = mem.find(addr + i);
            if (it != mem.end()) ((uint8_t*)&v)[i] = it->second;
        }
        return v;
    }
    uint64_t GetU64(uint64_t addr) const {
        uint64_t v = 0;
        for (int i = 0; i < 8; i++) {
            auto it = mem.find(addr + i);
            if (it != mem.end()) ((uint8_t*)&v)[i] = it->second;
        }
        return v;
    }

    ssize_t Read(uint64_t addr, void* buf, size_t len) override {
        read_calls++;
        uint8_t* b = (uint8_t*)buf;
        for (size_t i = 0; i < len; i++) {
            auto it = mem.find(addr + i);
            if (it == mem.end()) return (ssize_t)i;
            b[i] = it->second;
        }
        return (ssize_t)len;
    }
    ssize_t Write(uint64_t addr, const void* buf, size_t len) override {
        write_calls++;
        const uint8_t* b = (const uint8_t*)buf;
        for (size_t i = 0; i < len; i++) mem[addr + i] = b[i];
        return (ssize_t)len;
    }
    ssize_t ReadUnsafe(uint64_t a, void* b, size_t l) override { return Read(a, b, l); }
    ssize_t WriteUnsafe(uint64_t a, const void* b, size_t l) override { return Write(a, b, l); }
    bool CanRead(uint64_t) const override { return true; }
    bool CanWrite(uint64_t) const override { return true; }
};

// 测试用偏移表：值为 iOS 15 硬编码表（与 OffsetProvideriOS15 一致）
//   zero == true 时 19 个偏移全返回 0（模拟 iOS 17/18/26 RuntimeXpf 未解析）
class TestOffsetProvider : public IOffsetProvider {
public:
    uint64_t allproc = 0x90000;
    bool zero = false;
    uint32_t f(uint32_t v) const { return zero ? 0 : v; }

    uint32_t ProcProcRO() const override { return f(0x20); }
    uint32_t ProcROUcred() const override { return f(0x10); }
    uint32_t ProcROTask() const override { return f(0x18); }
    uint32_t ProcPid() const override { return f(0x68); }
    uint32_t ProcListNext() const override { return f(0x08); }
    uint32_t UcredUID() const override { return f(0x18); }
    uint32_t UcredRUID() const override { return f(0x1c); }
    uint32_t UcredSVUID() const override { return f(0x20); }
    uint32_t UcredGID() const override { return f(0x24); }
    uint32_t UcredGroups() const override { return f(0x28); }
    uint32_t LabelSandbox() const override { return f(0x78); }
    uint32_t LabelAMFI() const override { return f(0x80); }
    uint32_t TaskItkSpace() const override { return f(0x388); }
    uint32_t TaskVMMap() const override { return f(0x28); }
    uint32_t IpcPortKObject() const override { return f(0x48); }
    uint32_t IpcPortRights() const override { return f(0x18); }
    uint32_t IpcPortNSRequests() const override { return f(0x58); }
    uint32_t VMMapHdr() const override { return f(0x10); }
    uint32_t VMMapEntryLink() const override { return f(0x08); }
    uint64_t KernelTextBase() const override { return 0; }
    uint64_t Allproc() const override { return allproc; }
    uint64_t KernelSlide() const override { return 0; }
    int MajorVersion() const override { return 15; }
    const char* VersionString() const override { return "iOS 15.x (test provider)"; }
    bool RequiresRuntimeResolve() const override { return false; }
};

// 构造一个 2 节点 allproc 链 + 一个目标 proc（pid == getpid()）
struct FakeWorld {
    static const uint64_t ALLPROC   = 0x90000;
    static const uint64_t PROC1     = 0x90000;   // pid 1（allproc 首节点）
    static const uint64_t PROCME    = 0xA0000;   // pid == getpid()
    static const uint64_t PROC_RO   = 0xB0000;
    static const uint64_t UCRED     = 0xC0000;

    MockKernelMemory km;
    TestOffsetProvider off;

    FakeWorld() {
        km.PutU32(PROC1 + 0x68, 1);
        km.PutU64(PROC1 + 0x08, PROCME);
        km.PutU32(PROCME + 0x68, (uint32_t)getpid());
        km.PutU64(PROCME + 0x08, 0);            // 链尾
        km.PutU64(PROCME + 0x20, PROC_RO);
        km.PutU64(PROC_RO + 0x10, UCRED);
        km.PutU32(UCRED + 0x18, 501);           // uid
        km.PutU32(UCRED + 0x1c, 501);           // ruid
        km.PutU32(UCRED + 0x20, 501);           // svuid
        km.PutU32(UCRED + 0x24, 20);            // gid = staff
        for (int i = 0; i < 16; i++) km.PutU32(UCRED + 0x28 + 4 * i, 20);  // groups
        km.PutU64(UCRED + 0x78, 0x11110000ULL); // 第 33 轮：label sandbox（perpolicy[0]）
        km.PutU64(UCRED + 0x80, 0x22220000ULL); // 第 33 轮：label AMFI（perpolicy[1]）
    }
};

int main() {
    UserOffsetStore::SetFilePathForTesting(".slb-scratch/ucred_stealer_accessor_offsets.txt");
    UserOffsetStore::Remove("off_proc_p_pid");

    // ========================================================================
    // 1. 默认开关 & 构造
    // ========================================================================
    {
        KernelUcredStealer st;
        CHECK(st.UseAccessor());                 // 默认走 accessor
        st.SetUseAccessor(false);
        CHECK(!st.UseAccessor());
        st.SetUseAccessor(true);
        CHECK(st.UseAccessor());
    }

    // ========================================================================
    // 2. FindCurrentProc（accessor 路径）
    // ========================================================================
    {
        FakeWorld w;
        KernelUcredStealer st;
        CHECK(st.UseAccessor());
        uint64_t proc = st.FindCurrentProc(&w.km, &w.off);
        CHECK(proc == FakeWorld::PROCME);
        CHECK(w.km.read_calls > 0);

        // 找不到（把目标 pid 改掉）
        FakeWorld w2;
        w2.km.PutU32(FakeWorld::PROCME + 0x68, (uint32_t)getpid() + 12345);
        CHECK(st.FindCurrentProc(&w2.km, &w2.off) == 0);

        // allproc == 0 → 0
        FakeWorld w3;
        w3.off.allproc = 0;
        CHECK(st.FindCurrentProc(&w3.km, &w3.off) == 0);

        // 空指针
        CHECK(st.FindCurrentProc(nullptr, &w.off) == 0);
        CHECK(st.FindCurrentProc(&w.km, nullptr) == 0);
    }

    // ========================================================================
    // 3. 19 偏移全 0（未解析）→ 不发读请求、返回 0
    // ========================================================================
    {
        FakeWorld w;
        w.off.zero = true;
        KernelUcredStealer st;
        w.km.read_calls = 0;
        uint64_t proc = st.FindCurrentProc(&w.km, &w.off);
        CHECK(proc == 0);
        CHECK(w.km.read_calls == 0);             // 0 偏移不读
        w.km.write_calls = 0;
        st.Steal(&w.km, &w.off);                  // 全流程打不出 ucred，不写内存
        CHECK(w.km.write_calls == 0);
    }

    // ========================================================================
    // 4. BackupUcred / RestoreUcred（accessor 路径；PatchUID / PatchGroups 为私有，
    //    由第 5 段 Steal 全流程覆盖）
    // ========================================================================
    {
        FakeWorld w;
        KernelUcredStealer st;
        const uint64_t U = FakeWorld::UCRED;
        CHECK(w.km.GetU32(U + 0x18) == 501);

        st.BackupUcred(&w.km, U, &w.off);             // 备份 501/501/501/20
        // 人为改掉 ucred，再 RestoreUcred 应写回备份值
        w.km.PutU32(U + 0x18, 1234);
        w.km.PutU32(U + 0x1c, 1234);
        w.km.PutU32(U + 0x20, 1234);
        w.km.PutU32(U + 0x24, 1234);
        st.RestoreUcred(&w.km, U, &w.off);
        CHECK(w.km.GetU32(U + 0x18) == 501);
        CHECK(w.km.GetU32(U + 0x1c) == 501);
        CHECK(w.km.GetU32(U + 0x20) == 501);
        CHECK(w.km.GetU32(U + 0x24) == 20);

        // 未解析偏移：BackupUcred / RestoreUcred 都不下发读写
        FakeWorld w2;
        w2.off.zero = true;
        KernelUcredStealer st2;
        w2.km.read_calls = 0;
        st2.BackupUcred(&w2.km, U, &w2.off);
        CHECK(w2.km.read_calls == 0);
        w2.km.write_calls = 0;
        st2.RestoreUcred(&w2.km, U, &w2.off);
        CHECK(w2.km.write_calls == 0);
    }

    // ========================================================================
    // 5. Steal 全流程（accessor 路径）
    // ========================================================================
    {
        FakeWorld w;
        KernelUcredStealer st;
        st.Steal(&w.km, &w.off);
        const uint64_t U = FakeWorld::UCRED;
        CHECK(w.km.GetU32(U + 0x18) == 0);
        CHECK(w.km.GetU32(U + 0x1c) == 0);
        CHECK(w.km.GetU32(U + 0x20) == 0);
        CHECK(w.km.GetU32(U + 0x24) == 0);
        for (int i = 0; i < 16; i++) CHECK(w.km.GetU32(U + 0x28 + 4 * i) == 0);
    }

    // ========================================================================
    // 6. 回滚开关：SetUseAccessor(false) → 旧直读路径仍可用
    // ========================================================================
    {
        FakeWorld w;
        KernelUcredStealer st;
        st.SetUseAccessor(false);
        uint64_t proc = st.FindCurrentProc(&w.km, &w.off);
        CHECK(proc == FakeWorld::PROCME);
        st.Steal(&w.km, &w.off);
        const uint64_t U = FakeWorld::UCRED;
        CHECK(w.km.GetU32(U + 0x18) == 0);
        CHECK(w.km.GetU32(U + 0x24) == 0);

        // 旧路径下 0 偏移不会早退（行为与第 20 轮前一致：读 ucred + 0）
        FakeWorld w2;
        w2.off.zero = true;
        KernelUcredStealer st2;
        st2.SetUseAccessor(false);
        CHECK(st2.FindCurrentProc(&w2.km, &w2.off) != 0 || true);   // 不崩即可
        w2.km.read_calls = 0;
        st2.BackupUcred(&w2.km, FakeWorld::UCRED, &w2.off);
        CHECK(w2.km.read_calls > 0);             // 旧路径确实会读（0 偏移）
    }

    // ========================================================================
    // 7. 结构体访问器一致性：KernelStructAccessor 与 stealer 用同一套偏移
    // ========================================================================
    {
        FakeWorld w;
        KernelStructAccessor acc(&w.km, &w.off);
        CHECK(acc.UsableFieldCount() == 19);
        CHECK(acc.UcredOfProc(FakeWorld::PROCME) == FakeWorld::UCRED);
        CHECK(acc.FindProcByPid(FakeWorld::ALLPROC, (uint32_t)getpid()) == FakeWorld::PROCME);
    }

    // ========================================================================
    // 8. 第 33 轮：消费 label setter（BackupLabel / PatchLabel / RestoreLabel）
    // ========================================================================
    {
        FakeWorld w;
        const uint64_t U = FakeWorld::UCRED;
        KernelUcredStealer st;
        CHECK(w.km.GetU64(U + 0x78) == 0x11110000ULL);
        CHECK(w.km.GetU64(U + 0x80) == 0x22220000ULL);
        CHECK(!st.LabelBacked());

        // 未备份先 Restore → 跳过、不写
        w.km.write_calls = 0;
        st.RestoreLabel(&w.km, U, &w.off);
        CHECK(w.km.write_calls == 0);
        CHECK(w.km.GetU64(U + 0x78) == 0x11110000ULL);

        // BackupLabel（accessor：UcredLabelSandbox / UcredLabelAMFI）
        st.BackupLabel(&w.km, U, &w.off);
        CHECK(st.LabelBacked());
        CHECK(st.OrigLabelSandbox() == 0x11110000ULL);
        CHECK(st.OrigLabelAMFI() == 0x22220000ULL);

        // PatchLabel（accessor：SetLabelSandbox / SetLabelAMFI）
        st.PatchLabel(&w.km, U, &w.off, 0xaaaa0000ULL, 0xbbbb0000ULL);
        CHECK(w.km.GetU64(U + 0x78) == 0xaaaa0000ULL);
        CHECK(w.km.GetU64(U + 0x80) == 0xbbbb0000ULL);

        // RestoreLabel → 写回备份
        st.RestoreLabel(&w.km, U, &w.off);
        CHECK(w.km.GetU64(U + 0x78) == 0x11110000ULL);
        CHECK(w.km.GetU64(U + 0x80) == 0x22220000ULL);

        // 0 值 patch（清 label）
        st.PatchLabel(&w.km, U, &w.off, 0, 0);
        CHECK(w.km.GetU64(U + 0x78) == 0);
        CHECK(w.km.GetU64(U + 0x80) == 0);

        // 19 偏移全 0（未解析）：BackupLabel 不读、PatchLabel/RestoreLabel 不写
        FakeWorld w2;
        w2.off.zero = true;
        KernelUcredStealer st2;
        w2.km.read_calls = 0;
        st2.BackupLabel(&w2.km, U, &w2.off);
        CHECK(w2.km.read_calls == 0);
        CHECK(!st2.LabelBacked());
        w2.km.write_calls = 0;
        st2.PatchLabel(&w2.km, U, &w2.off, 0x1, 0x2);
        st2.RestoreLabel(&w2.km, U, &w2.off);
        CHECK(w2.km.write_calls == 0);
        CHECK(w2.km.GetU64(U + 0x78) == 0x11110000ULL);

        // 空指针
        KernelUcredStealer st3;
        st3.BackupLabel(nullptr, U, &w.off);
        st3.PatchLabel(&w.km, U, nullptr, 0x1, 0x2);
        st3.RestoreLabel(nullptr, U, &w.off);
        CHECK(!st3.LabelBacked());
    }

    // ========================================================================
    // 9. 第 33 轮：回滚开关 SetUseAccessor(false) → label 旧直读路径仍可用
    // ========================================================================
    {
        FakeWorld w;
        const uint64_t U = FakeWorld::UCRED;
        KernelUcredStealer st;
        st.SetUseAccessor(false);
        st.BackupLabel(&w.km, U, &w.off);
        CHECK(st.LabelBacked());
        CHECK(st.OrigLabelSandbox() == 0x11110000ULL);
        CHECK(st.OrigLabelAMFI() == 0x22220000ULL);
        st.PatchLabel(&w.km, U, &w.off, 0xcccc0000ULL, 0xdddd0000ULL);
        CHECK(w.km.GetU64(U + 0x78) == 0xcccc0000ULL);
        CHECK(w.km.GetU64(U + 0x80) == 0xdddd0000ULL);
        st.RestoreLabel(&w.km, U, &w.off);
        CHECK(w.km.GetU64(U + 0x78) == 0x11110000ULL);
        CHECK(w.km.GetU64(U + 0x80) == 0x22220000ULL);

        // 旧路径 0 偏移仍会读写（与第 20 轮前一致）
        FakeWorld w2;
        w2.off.zero = true;
        KernelUcredStealer st2;
        st2.SetUseAccessor(false);
        w2.km.read_calls = 0;
        st2.BackupLabel(&w2.km, U, &w2.off);
        CHECK(w2.km.read_calls > 0);
    }

    // ========================================================================
    // 10. 第 35 轮：Steal 的 patch_label_ 开关（默认关）
    // ========================================================================
    {
        const uint64_t U = FakeWorld::UCRED;
        FakeWorld w;
        KernelUcredStealer st;
        CHECK(!st.PatchLabelOn());                       // 默认关
        st.Steal(&w.km, &w.off);
        CHECK(w.km.GetU32(U + 0x18) == 0);              // UID 仍被清零
        CHECK(w.km.GetU64(U + 0x78) == 0x11110000ULL);  // label 未被动过
        CHECK(w.km.GetU64(U + 0x80) == 0x22220000ULL);

        // 开关开启：Steal 之后 label 两个 perpolicy 指针被清零
        FakeWorld w2;
        KernelUcredStealer st2;
        st2.SetPatchLabel(true);
        CHECK(st2.PatchLabelOn());
        st2.Steal(&w2.km, &w2.off);
        CHECK(w2.km.GetU32(U + 0x18) == 0);
        CHECK(w2.km.GetU64(U + 0x78) == 0);
        CHECK(w2.km.GetU64(U + 0x80) == 0);

        // 回滚开关（旧直读路径）下也生效
        FakeWorld w3;
        KernelUcredStealer st3;
        st3.SetUseAccessor(false);
        st3.SetPatchLabel(true);
        st3.Steal(&w3.km, &w3.off);
        CHECK(w3.km.GetU32(U + 0x18) == 0);
        CHECK(w3.km.GetU64(U + 0x78) == 0);
        CHECK(w3.km.GetU64(U + 0x80) == 0);

        // 开关可关回；19 偏移全 0 + 开开关 → Steal 早退、label 不被写
        st2.SetPatchLabel(false);
        CHECK(!st2.PatchLabelOn());
        FakeWorld w4;
        w4.off.zero = true;
        KernelUcredStealer st4;
        st4.SetPatchLabel(true);
        w4.km.write_calls = 0;
        st4.Steal(&w4.km, &w4.off);
        CHECK(w4.km.write_calls == 0);
        CHECK(w4.km.GetU64(U + 0x78) == 0x11110000ULL);
    }

    printf("[ucred_stealer_accessor_test] checks=%d fails=%d\n", g_checks, g_fails);
    return g_fails == 0 ? 0 : 1;
}
