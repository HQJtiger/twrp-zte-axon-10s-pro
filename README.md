# TWRP 3.7.1 for ZTE Axon 10S Pro (P865A02 / A2020SP)

SM8250 (kona) / msm-4.19 平台的自制 TWRP。镜像为 boot 镜像形式（recovery-as-boot）：内核与 dtb 取自原厂 Android 10 `boot_a`，ramdisk 为 TWRP 3.7.1_12-p865a02 构建产物，`fastboot flash boot_a` 刷入。

## 真机验证状态

| 镜像 | 大小 | MD5 | 状态 |
|---|---|---|---|
| `twrp-p865a02-full.img` | 65,933,312 B | `ae2c2ef32e141833590d749c2ecffe85` | 真机 `fastboot flash boot_a` 后能进入 TWRP 界面；但电脑端**无任何 USB 枚举**（adb / fastboot 都看不到设备） |
| `twrp-p865a02-adbfix2.img` | 65,835,008 B | `8ddd836e7540658360a85a94355117aaf` | 修复 USB 后的版本（见下），**待真机确认** |

原版下载：https://aka.doubaocdn.com/s/gEKCWgchCm
USB 修复版下载：https://aka.doubaocdn.com/s/0x4vuFPmY7

## 已确认的坑

### 1. `fastboot boot` 被 ABL 拒绝
```
fastboot boot twrp-p865a02-full.img
Sending 'boot.img' (64388 KB)                      OKAY [  1.387s]
Booting                                            FAILED (remote: 'Failed to load/authenticate boot image: Load Error')
```
ZTE 的 ABL 不接受这个 boot 镜像（mainline 内核镜像同样被拒）。只能 `fastboot flash boot_a` 后重启。

### 2. 原版镜像 USB 不枚举（`sys.usb.configfs=0`）
TWRP 3.7.1 生成的 ramdisk `system/etc/init/hw/init.rc` 在 `on early-init` 里执行：

```
setprop sys.usb.configfs 0
```

这会让 USB 走旧式 `/sys/class/android_usb/android0` sysfs。kona / msm-4.19 内核已经移除该驱动，只支持 **configfs USB gadget**，于是：
- configfs gadget（`/config/usb_gadget/g1`、`ffs.adb`、UDC 绑定）完全不会被创建；
- adbd 不会被正确拉起；
- 设备在电脑上没有任何 USB 枚举。

修复（见 `tools/patch_twrp2.py`）：把该行改为 `setprop sys.usb.configfs 1`，并显式补一行：

```
setprop sys.usb.controller a600000.dwc3
```

（cmdline 里 `androidboot.usbcontroller=a600000.dwc3` 不一定被 TWRP 的 init 转成 `sys.usb.controller`，显式写死更稳。）

之后走 `init.rc` 已有的 configfs 分支：`mount configfs none /config` → 建 `usb_gadget/g1`、`ffs.adb` → `on fs && ro.debuggable=1` 设 `sys.usb.config adb` → 启动 adbd → `sys.usb.ffs.ready=1` → 绑 UDC → 枚举 `18d1:d001`（TWRP adb）。

### 3. 改 ramdisk 必须保持 cpio newc 格式正确
自写 cpio 重打包时注意：
- newc magic 是 **6 字符** `070701`（不是 8 字符补零），后面 13 个字段各 8 位十六进制；
- 每个条目（name 后、data 后）按整体偏移 4 字节对齐；
- 末尾 TRAILER 之后补零到 512 字节边界；
- 原 ramdisk 是 gzip（`mtime=0` 可复现打包）。

`tools/patch_twrp2.py` 里带 roundtrip 自检：用原 cpio 解析→重序列化必须与原文件逐字节一致，才继续 patch。

## 刷入 / 恢复

```bash
# 进 fastboot 后（当前 slot a）
fastboot flash boot_a twrp-p865a02-adbfix2.img
fastboot reboot
```

- 刷前备份原厂 boot_a（原厂 `boot_a.img` 100,663,296 B，md5 `56497f5f5f467147cd0a9f9dc79d3379`）。
- 本机实测 slot b 起不来回落到 fastboot；改完要恢复时刷回原厂 `boot_a.img` 即可。
- `recovery_a/recovery_b` 分区存在（各 0x6400000）但未使用，也没有备份。

### 进不了 fastboot 时的 9008 路径
设备崩溃进 9008 crash-dump（VID `19d2:0112`，QUSB_BULK）时可用 EDL Sahara 命令复位，随后抓 Android 启动后 adb 上线的极短窗口（约 15 秒）执行 `adb reboot bootloader`：

1. Windows 上用 pyusb（需把 libusb-1.0.dll 目录加入 `PATH`）：
   - `dev.reset()`
   - `dev.write(1, struct.pack("<II", 7, 8))`  # SAHARA RESET_REQ
2. 轮询 `adb devices`，一出现就 `adb reboot bootloader`；
3. 约 20 秒后 `fastboot devices` 可见设备。

## 仓库内容

- `tools/bootimg.py` — Android boot image v0/v1/v2 dump / pack（复用模板镜像的地址字段，只换 kernel / ramdisk / dtb）
- `tools/patch_twrp2.py` — 解 gzip+cpio ramdisk → 修改 `system/etc/init/hw/init.rc`（configfs USB 修复）→ 校验 → 重打包 cpio.gz
- 预编译镜像见上方下载链接（GitHub 仓库不直接存放 66 MB 二进制）

## 重打包步骤

```bash
# 1) 从原版镜像解出 kernel / ramdisk / dtb（脚本见 tools/）
python tools/bootimg.py dump twrp-p865a02-full.img
# 2) 解出 ramdisk 得 twrp-ramdisk.cpio
# 3) patch
python tools/patch_twrp2.py twrp-ramdisk.cpio twrp-ramdisk-adbfix2.cpio.gz
# 4) 重打包（kernel/dtb 必须显式传，否则包成空 kernel）
python tools/bootimg.py pack twrp-p865a02-full.img twrp-p865a02-adbfix2.img \
    --kernel twrp-kernel.bin --ramdisk twrp-ramdisk-adbfix2.cpio.gz --dtb twrp-dtb.bin
```

原版镜像关键 header：`header_version=2`，`page_size=4096`，`kernel_addr=0x8000`，`ramdisk_addr=0x1000000`，`dtb_addr=0x1f00000`；cmdline 含 `swiotlb=2048 ... androidboot.usbcontroller=a600000.dwc3 androidboot.selinux=permissive twrpfastboot=1 buildvariant=eng`。
