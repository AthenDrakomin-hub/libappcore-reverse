# 第 64 轮：FilesystemServer 三处 archive_entry 填充收口（MakeArchiveEntry / SetArchiveOwnership）

- 日期：2026-12-31
- 目标文件：`src/acquisition/FilesystemServer.cpp`（383 → 386 行）
- 新增测试：`tests/test_filesystem_server_archive_entry.py`（71 断言，全绿）
- 依赖：`<archive.h>` / `<archive_entry.h>`（libarchive 开发头）→ 库本体在 Linux 上缺头文件、无法整体编译；沿用「源码静态对拍 + 片段探针真编译真跑」模式（探针只抽两个 static helper，libarchive 符号全部最小 stub）

---

## 一、结论先行

| | 收口前 | 收口后 |
|---|---|---|
| `WriteFileToArchive` | 内联 `archive_entry_new()` + `set_pathname` + `set_size` + `set_filetype(AE_IFREG)` + `set_perm` + `set_uid` + `set_gid` + `set_mtime` + `set_atime` + `set_ctime` | `MakeArchiveEntry(path, st, AE_IFREG)` + `set_size` + `SetArchiveOwnership(entry, st)` + `set_atime` + `set_ctime` |
| `WriteDirectoryHeader` | 内联 `archive_entry_new()` + `set_pathname` + `set_filetype(AE_IFDIR)` + `set_perm` + `set_uid` + `set_gid` + `set_mtime` | `MakeArchiveEntry(path, st, AE_IFDIR)` + `SetArchiveOwnership(entry, st)` |
| `WriteSymlinkHeader` | 内联 `archive_entry_new()` + `set_pathname` + `set_filetype(AE_IFLNK)` + `set_symlink` + `set_perm` + `set_mtime` | `MakeArchiveEntry(path, st, AE_IFLNK)` + `set_symlink` |
| 新增 | — | `static struct archive_entry* MakeArchiveEntry(...)` + `static void SetArchiveOwnership(...)` |

三处的公共片段（new / pathname / filetype / perm & 07777 / mtime）逐行同形；file 与 dir 还同有 uid/gid。收口后 **全文件 `archive_entry_new(` / `archive_entry_set_pathname(` / `set_filetype(` / `set_perm(` / `set_mtime(` / `set_uid(` / `set_gid(` 各只剩 1 处（都在 helper 内）**。

---

## 二、改动明细

### 2.1 新增 helper（`WriteFileToArchive` 之前，行 125-140）

```cpp
// 新建 archive_entry 并填三处公共字段 (pathname/filetype/perm/mtime)
static struct archive_entry* MakeArchiveEntry(const std::string& path, struct stat* st,
                                              mode_t filetype) {
    struct archive_entry* entry = archive_entry_new();
    archive_entry_set_pathname(entry, path.c_str());
    archive_entry_set_filetype(entry, filetype);
    archive_entry_set_perm(entry, st->st_mode & 07777);
    archive_entry_set_mtime(entry, st->st_mtime, 0);
    return entry;
}

// 追加属主字段 (普通文件与目录头共用)
static void SetArchiveOwnership(struct archive_entry* entry, struct stat* st) {
    archive_entry_set_uid(entry, st->st_uid);
    archive_entry_set_gid(entry, st->st_gid);
}
```

- `MakeArchiveEntry` 不写 uid/gid/size/atime/ctime/symlink —— 这三类条目各不相同的字段留在调用点。
- `SetArchiveOwnership` 只在 `WriteFileToArchive` 与 `WriteDirectoryHeader` 调用；`WriteSymlinkHeader` 原实现就没有 uid/gid，不调。

### 2.2 `WriteFileToArchive` 改写（行 142-152）

```cpp
    struct archive_entry* entry = MakeArchiveEntry(path, st, AE_IFREG);
    archive_entry_set_size(entry, st->st_size);
    SetArchiveOwnership(entry, st);
    archive_entry_set_atime(entry, st->st_atime, 0);
    archive_entry_set_ctime(entry, st->st_ctime, 0);

    archive_write_header(ar, entry);
```

### 2.3 `WriteDirectoryHeader` 改写（行 176-184）

```cpp
    struct archive_entry* entry = MakeArchiveEntry(path, st, AE_IFDIR);
    SetArchiveOwnership(entry, st);
    archive_write_header(ar, entry);
    archive_entry_free(entry);
```

### 2.4 `WriteSymlinkHeader` 改写（行 191-199）

```cpp
        struct archive_entry* entry = MakeArchiveEntry(path, st, AE_IFLNK);
        archive_entry_set_symlink(entry, target);
        archive_write_header(ar, entry);
        archive_entry_free(entry);
```

### 2.5 计数与位置

| 符号 | 计数 | 说明 |
|---|---|---|
| `archive_entry_new(` | 1 | helper 内行 128 |
| `archive_entry_set_pathname(` | 1 | 行 129 |
| `archive_entry_set_filetype(` | 1 | 行 130 |
| `archive_entry_set_perm(` | 1 | 行 131 |
| `archive_entry_set_mtime(` | 1 | 行 132 |
| `archive_entry_set_uid(` / `set_gid(` | 1 / 1 | 行 138 / 139 |
| `archive_entry_set_size(` / `set_atime(` / `set_ctime(` | 1 / 1 / 1 | 调用点行 147 / 149 / 150 |
| `archive_entry_set_symlink(` | 1 | 调用点行 196 |
| `MakeArchiveEntry(` | 4 | 行 126 定义 + 行 146 / 181 / 195 调用 |
| `SetArchiveOwnership(` | 3 | 行 137 定义 + 行 148 / 182 调用 |

位置序：`MakeArchiveEntry`（行 126）< `SetArchiveOwnership`（行 137）< `WriteFileToArchive`（行 142）< `WriteDirectoryHeader`（行 176）< `WriteSymlinkHeader`（行 191）。

---

## 三、语义等价性核对

| 项 | 原行为 | 收口后 | 等价性 |
|---|---|---|---|
| 条目创建 | `archive_entry_new()` 一次 | helper 内同 | 相同 |
| pathname | `set_pathname(entry, path.c_str())` | helper 内同 | 相同 |
| filetype | 三处分别 `AE_IFREG` / `AE_IFDIR` / `AE_IFLNK` | 调用点传 `filetype` 形参 | 相同 |
| perm | `st->st_mode & 07777` | 同 | 相同（0xFFFF → 07777 掩码保留） |
| mtime | `set_mtime(entry, st->st_mtime, 0)` | 同 | 相同 |
| uid/gid | file 与 dir 两处各写一次 | `SetArchiveOwnership` 内同两句；symlink 不调 | 相同 |
| size / atime / ctime | 仅 file 写 | 留在 file 调用点，位置不变（在 `archive_write_header` 之前） | 相同 |
| symlink target | 仅 symlink 写 | 留在 symlink 调用点 | 相同 |
| setter 顺序 | file: pathname→size→filetype→perm→uid→gid→mtime→atime→ctime；dir: pathname→filetype→perm→uid→gid→mtime；symlink: pathname→filetype→symlink→perm→mtime | file: pathname→filetype→perm→mtime→size→uid→gid→atime→ctime；dir: pathname→filetype→perm→mtime→uid→gid；symlink: pathname→filetype→perm→mtime→symlink | 字段集合完全一致；各 setter 只写自己的字段，`archive_write_header` 才统一消费，字段最终值相同（顺序无副作用） |
| `archive_write_header` / `archive_entry_free` / 观察者回调 / 文件内容读取 | 原样 | 原样 | 相同 |

---

## 四、测试对拍（`tests/test_filesystem_server_archive_entry.py`，71 断言）

1. **静态对拍**（`strip_comments` / `func_body` / `func_full`）
   - 前提：include `<archive_entry.h>`、`namespace acquisition {`、`} // namespace filesystem` / `} // namespace acquisition` 收尾。
   - `MakeArchiveEntry` 形态 6 条：`archive_entry_new()`、`set_pathname(entry, path.c_str())`、`set_filetype(entry, filetype)`、`set_perm(entry, st->st_mode & 07777)`、`set_mtime(entry, st->st_mtime, 0)`、`return entry;`；反向 6 条：helper 内不含 `set_uid` / `set_gid` / `set_size` / `set_atime` / `set_ctime` / `set_symlink`。
   - `SetArchiveOwnership` 形态 3 条：`set_uid(entry, st->st_uid)`、`set_gid(entry, st->st_gid)`、uid 在 gid 之前。
   - `WriteFileToArchive`：`MakeArchiveEntry(path, st, AE_IFREG)`、保留 `set_size`、`SetArchiveOwnership(entry, st)`、保留 `set_atime`/`set_ctime`；反向 7 条（旧内联 `archive_entry_new(` 等清零）。
   - `WriteDirectoryHeader`：`MakeArchiveEntry(path, st, AE_IFDIR)`、`SetArchiveOwnership(entry, st)`；反向 7 条。
   - `WriteSymlinkHeader`：`MakeArchiveEntry(path, st, AE_IFLNK)`、保留 `set_symlink(entry, target)`、**断言不调 `SetArchiveOwnership(`**；反向 5 条。
   - 计数 13 项（见 §2.5 表）：`archive_entry_new(` 等 11 个各 1、`MakeArchiveEntry(` == 4、`SetArchiveOwnership(` == 3。
   - 位置序：`MakeArchiveEntry` < `SetArchiveOwnership` < `WriteFileToArchive` < `WriteDirectoryHeader` < `WriteSymlinkHeader`。
2. **Linux 探针**（`.slb-scratch/filesystem_server_archive_entry_probe.cpp`，g++ -std=c++17 -O0 -Wall -Wextra 真编译真跑）
   - 抽两 helper 原文；前置 libarchive 最小 stub：`AE_IFREG 0100000` / `AE_IFDIR 0040000` / `AE_IFLNK 0120000` / 自定 `struct stat`（st_size/st_mode/st_uid/st_gid/st_atime/st_mtime/st_ctime）/ 自定 `struct archive_entry`（pathname/filetype/perm/mtime/uid/gid）/ `archive_entry_new` / `set_pathname` / `set_filetype` / `set_perm` / `set_mtime` / `set_uid` / `set_gid` / `archive_entry_free`，全部记账到 `g_order[]`（1=new 2=pathname 3=filetype 4=perm 5=mtime 6=uid 7=gid 8=free）。
   - ① AE_IFREG：new 1 次、pathname 正确、filetype == AE_IFREG、perm == `0100644 & 07777`、mtime == 222、uid/gid == 0、调用序 `1,2,3,4,5`、free 1 次。
   - ② AE_IFDIR + `SetArchiveOwnership`：仅 Make 后 uid/gid == 0；Ownership 后 uid == 501 / gid == 20；调用序尾部 `6,7`。
   - ③ AE_IFLNK：不调 Ownership → uid/gid 保持 0、pathname 正确、filetype == AE_IFLNK。
   - ④ perm 掩码边界：`st_mode = 0xFFFF` → perm == `07777`。
   - ⑤ 连续两次：new 2 / free 2，两次 pathname / filetype / mtime 各自独立。
   - 运行结果：`checks=71 fails=0`（探针输出 `filesystem_server_archive_entry_probe OK`）。

---

## 五、踩坑

1. 探针里不能 include `<sys/stat.h>`（会和自定 `struct stat` 撞定义），`mode_t` / `time_t` 相关 typedef 改用自定 `*_p` 后缀（`mode_t_p` / `uid_t_p` / `gid_t_p` / `time_t_p`），避免与 glibc 头文件里的同名 typedef 冲突。
2. `MakeArchiveEntry` 签名跨两行（`struct stat* st,` 后换行 `mode_t filetype)`），静态断言用 `static struct archive_entry* MakeArchiveEntry(const std::string& path, struct stat* st,` 前缀定位，`func_body` 从该处找到 `{` 起按花括号配平。
3. symlink 调用点反向断言不要去查 `archive_entry_set_uid`（symlink 原来就没有）；本轮用 `SetArchiveOwnership(` 不在 `WriteSymlinkHeader` 体内 来钉死「symlink 不写属主」。
4. 三处 setter 顺序发生变化（file/dir 的 mtime 挪到 uid/gid 之前、file 的 size 挪到 filetype 之后），这是共享 helper 的必然结果；核对过各 setter 只写自己字段、`archive_write_header` 统一消费，字段最终值一致 —— 报告 §三 已显式记录。

---

## 六、未改项与遗留

- `TraverseAndWrite`（opendir/readdir 遍历）与 `CollectMetadata`、`GetKnownWalletPaths`、`CollectCryptoWallets` 未动（各自单处，无重复块）。
- `FilesystemServer.cpp` 剩余 `#include <archive.h>` 与 `archive_write_data` 等调用点未动。
- 其他候选文件（`DataCollector.cpp` 447 / `SockPortStrategy.cpp` 428 / `AgentKeyUnwrapper.cpp` 422 / 未巡检的 `.mm`/`.m`/`VersionSupport.cpp` / `KernelStructAccessor.cpp` 等）留待后续轮次。
- `DataCollector.cpp` 扫到的 `SqliteToXml(` 两处重试调用（行 152-165 / 176-192）形态相近但参数不同，留待细看。

---

## 七、复现命令

```bash
cd /home/slb/Desktop/libappcore-reverse
python3 tests/test_filesystem_server_archive_entry.py     # checks=71 fails=0
grep -n "archive_entry_new(\|archive_entry_set_pathname(\|MakeArchiveEntry(\|SetArchiveOwnership(" src/acquisition/FilesystemServer.cpp
# 预期：128 / 129 / 126,146,181,195 / 137,148,182
```

本轮全量回归 26 个脚本全绿（见 commit 前输出）。
