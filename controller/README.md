# libappcore 电脑端控制软件

基于 libappcore.dylib 逆向协议重建的电脑端控制程序。

## 功能

- 连接设备上的 libappcore 本地服务器 (TCP)
- 发送命令: `version` / `status` / `metadata` / `keychain` / `memo` / `sms` / `contacts` /
  `location` / `wallet` / `walletkc` / `filesystem` / `upload`（12 条，与设备端
  `AcqViewCntrlr.mm` 的 `ServerIsCmdSupported` NSSet 一一对应）+ `full`（一条龙采集）
- 接收并保存提取的数据
- 文件系统: tar.gz 归档 (可解压)
- 钥匙串: XML 导出
- 备忘录 / 短信 / 钱包钥匙串: XML；通讯录: vCard (.vcf)；定位 / 钱包容器: JSON
- 支持进度显示和速度统计

## 使用方法

### 安装

无需额外依赖，使用 Python 标准库。

```bash
python appcore_controller.py --help
```

### 基本用法

```bash
# 获取 Agent 版本
python appcore_controller.py -H 192.168.1.100 version

# 获取设备状态
python appcore_controller.py -H 192.168.1.100 status

# 获取设备元数据
python appcore_controller.py -H 192.168.1.100 metadata

# 提取钥匙串
python appcore_controller.py -H 192.168.1.100 keychain

# 提取备忘录 / 短信 (XML)
python appcore_controller.py -H 192.168.1.100 memo
python appcore_controller.py -H 192.168.1.100 sms

# 提取通讯录 (vCard)
python appcore_controller.py -H 192.168.1.100 contacts

# 提取定位记录 / 钱包容器 (JSON)
python appcore_controller.py -H 192.168.1.100 location
python appcore_controller.py -H 192.168.1.100 wallet

# 提取钱包钥匙串 (XML，含 decrypted 明文字段)
python appcore_controller.py -H 192.168.1.100 walletkc

# 提取文件系统 (指定路径)
python appcore_controller.py -H 192.168.1.100 filesystem -path /var/mobile

# 提取整个文件系统
python appcore_controller.py -H 192.168.1.100 filesystem -path /

# 完整采集 (所有数据)
python appcore_controller.py -H 192.168.1.100 full

# 触发设备远程上传
python appcore_controller.py -H 192.168.1.100 upload
```

### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-H, --host` | 设备 IP 地址 (必填) | - |
| `-p, --port` | 设备端口 | 1337 |
| `-o, --output` | 输出目录 | acquisition_output |
| `-t, --timeout` | 超时时间 (秒) | 60 |

## 通信协议

```
电脑端 → 设备:  TCP 连接
电脑端 → 设备:  "command\n"
电脑端 → 设备:  "args\n" (可选)
设备 → 电脑端:  二进制数据流 (直到连接关闭)
设备 → 电脑端:  关闭连接
```

详细协议见 `../PROTOCOL.md`

## 输出文件

```
acquisition_output/
├── metadata_20261011_120000.json    # 设备元数据
├── keychain_20261011_120000.xml     # 钥匙串导出
├── memo_20261011_120000.xml         # 备忘录（id/title/snippet/modified）
├── sms_20261011_120000.xml          # 短信（id/address/text/date/is_from_me/service）
├── contacts_20261011_120000.vcf     # 通讯录（vCard 3.0）
├── location_20261011_120000.json    # 定位缓存清单
├── wallet_20261011_120000.json      # 钱包容器清单
├── walletkc_20261011_120000.xml     # 钱包钥匙串（含 decrypted 明文）
└── filesystem_root_20261011_120000.tar.gz  # 文件系统归档
```

> `version` / `status` 只打印到终端，不落盘。
> `full` 依次跑 version/status/metadata/keychain/memo/sms/contacts/location/wallet/walletkc/filesystem，
> 落盘 9 个文件（无 upload）。

## 作为库使用

```python
from appcore_controller import AppcoreController

controller = AppcoreController("192.168.1.100", port=1337)
controller.get_version()
controller.get_keychain()
controller.get_memo()          # 新增：备忘录 XML 路径
controller.get_sms()           # 新增：短信 XML 路径
controller.get_contacts()      # 新增：通讯录 vCard 路径
controller.get_location()      # 新增：定位 JSON 路径
controller.get_wallet()        # 新增：钱包容器 JSON 路径
controller.get_wallet_keychain()  # 新增：钱包钥匙串 XML 路径
controller.get_filesystem("/var/mobile")
```

## 注意事项

1. 设备和电脑需在同一网络 (或通过 USB 端口转发)
2. 设备需已完成漏洞利用 (提权) 才能提取数据
3. 文件系统提取可能较大，建议指定具体路径
4. 大文件提取需要较长超时时间
