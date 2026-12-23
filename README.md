# TWRP 3.7.1 for ZTE Axon 10S Pro (P865A02 / A2020SP)

SM8250 (kona) / msm-4.19 平台的自制 TWRP 3.7.1_12-p865a02-1。ramdisk 为 TWRP 构建产物，内核与 dtb 取自原厂 Android 10 `boot_a`。

## 关于刷入分区（重要修正）

实测本机 `fastboot getvar` 存在 **独立的 `recovery_a` / `recovery_b` 分区**（各 `0x6400000` = 100 MiB），且原厂 `boot_a.img` 的 ramdisk 仅 929 KB（纯 Android 启动 ramdisk），说明**原厂不是 recovery-as-boot**。

最初 `BoardConfig.mk` 里的 `BOARD_USES_RECOVERY_AS_BOOT := true` / `TARGET_NO_RECOVERY := true` 参考了同平台 kona 设备树，**不适用于本机的分区布局**：把镜像刷到 `boot_a` 会顶掉安卓/Ubuntu 的启动内核。

推荐最终形态：
- `boot_a` 保持原厂 Android `boot_a.img`（或 Linux 内核）；
- TWRP 刷到 `recovery_a`：`fastboot flash recovery_a twrp-p865a02-adbfix2.img`，再 `fastboot reboot recovery`（或 Android 下 `adb reboot recovery`）；
- `boot_a` 需要临时测试某镜像时仍优先临时验证，确认成功后再写分区。

## 真机验证状态

| 镜像 | 大小 | MD5 | 状态 |
|---|---|---|---|
| `twrp-p865a02-full.img` | 65,933,312 B | `ae2c2ef32e141833590d749c2ecffe85` | 真机 `flash boot_a` 后**能进入 TWRP 界面**；但电脑端**无任何 USB 枚举** |
| `twrp-p865a02-adbfix2.img` | 65,835,008 B | `8ddd836e7540658360a85a94355117aaf` | 修复 USB configfs 后的版本（cpio 格式已做逐字节 roundtrip 自检），**待真机确认** |

原版下载：https://aka.doubaocdn.com/s/gEKCWgchCm
USB 修复版下载：https://aka.doubaocdn.com/s/0x4vuFPmY7

### 完整源码/日志/prebuilt 包（14 MB）
含 `device/zte/p865a02/prebuilt/{kernel,dtb.img}`、2 个 build patch、USB configfs 建议 patch、`build.sh`、tools、原始 README、`docs/`、`logs/`（build-1..9、repo-sync 等全部构建日志）。
下载：https://aka.doubaocdn.com/s/6P1VEORPth （14,050,833 B，MD5 `6a10c911e30ee7f6be26f148e631d201`）

## 已确认的坑

### 1. `fastboot boot` 被 ABL 拒绝
```
fastboot boot twrp-p865a02-full.img
Sending 'boot.img' (64388 KB)                      OKAY [  1.387s]
Booting                                            FAILED (remote: 'Failed to load/authenticate boot image: Load Error')
```
ZTE 的 ABL 不接受这个 boot 镜像（mainline 内核镜像同样被拒），只能写分区后引导。

### 2. 原版镜像 USB 不枚举（`sys.usb.configfs=0`）
TWRP 3.7.1 的 ramdisk `system/etc/init/hw/init.rc`（由 `bootable/recovery/etc/init.rc` 生成）在 `on early-init` 里执行：

```
setprop sys.usb.configfs 0
```

这会让 USB 走旧式 `/sys/class/android_usb/android0` sysfs。kona / msm-4.19 内核已移除该驱动，只支持 **configfs USB gadget**，于是 configfs gadget（`/config/usb_gadget/g1`、`ffs.adb`、UDC 绑定）完全不会创建，adbd 不拉起，电脑上看不到任何 USB 设备。

修复（`tools/patch_twrp2.py` / `patches/0001-recovery-init-enable-usb-configfs.patch`）：

```
setprop sys.usb.configfs 1
setprop sys.usb.controller a600000.dwc3
```

之后走 `init.rc` 已有的 configfs 分支：`mount configfs none /config` → 建 `usb_gadget/g1`、`ffs.adb` → `on fs && ro.debuggable=1` 设 `sys.usb.config adb` → 启动 adbd → `sys.usb.ffs.ready=1` → 绑 UDC → 枚举 `18d1:d001`。

源码树重编方式：在 `src/bootable/recovery` 下 `git apply -p1 < patches/0001-recovery-init-enable-usb-configfs.patch` 后重新 `m bootimage`。

### 3. 改 ramdisk 必须保持 cpio newc 格式正确
自写 cpio 重打包时踩过一次导致 ramdisk 无法启动的错：newc magic 是 **6 字符** `070701`（不是 8 字符 `00070701`），后接 13 个 8 位十六进制字段；name 后和 data 后按 4 字节对齐；末尾 TRAILER 后补零到 512 字节边界。
`tools/patch_twrp2.py` 带自检：先用原 cpio 解析→重序列化必须逐字节一致，才继续 patch。

## 刷入 / 恢复

```bash
# 推荐：刷到独立 recovery_a（刷前先备份原厂 recovery_a！）
# 在 Android root 下：dd if=/dev/block/by-name/recovery_a of=/data/local/tmp/recovery_a.img
# 然后 pull 到电脑备份
fastboot flash recovery_a twrp-p865a02-adbfix2.img
fastboot reboot recovery

# 如果临时刷到 boot_a 测试：
fastboot flash boot_a twrp-p865a02-adbfix2.img
fastboot reboot
# 恢复原厂 boot：
fastboot flash boot_a boot_a.img
fastboot set_active a
```

- 原厂 `boot_a.img` 100,663,296 B，md5 `56497f5f5f467147cd0a9f9dc79d3379`；`dtbo_a` md5 `64fabd6d8943fff79eb61fd195e31d12`；`vbmeta_a` md5 `cc8dadd41201c2d60ab52263763b4649`。

### 进不了 fastboot 时的 9008 / crash-dump 路径
设备在 9008 crash-dump（VID `19d2:0112`，QUSB_BULK）时用 pyusb（需把 libusb-1.0.dll 目录加入 `PATH`）：
1. `dev.reset()`
2. `dev.write(1, struct.pack("<II", 7, 8))`（SAHARA RESET_REQ）
3. 若 `boot_a` 是带 adb 的系统，设备重启后 adb 上线约 15 秒窗口内立刻 `adb reboot bootloader`；若 `boot_a` 是坏镜像无法启动 adb，则需长按电源 15s + 音量下/电源键进 fastboot。

## 构建环境

- lunch 目标：`twrp_p865a02-eng`（`vendorsetup.sh` 也声明了 `userdebug`）
- 命令：`source build/envsetup.sh && lunch twrp_p865a02-eng && m -j12 bootimage`（封装在 `build.sh`）
- 构建输出：`$OUT_DIR/target/product/p865a02/boot.img`
- `build_patches/` 下两个补丁用于 8GB RAM 构建机防 OOM 与跳过 license metadata/NOTICE 生成（不影响功能）。

## 未验证/已知限制

- FBE /data 解密：ramdisk 未包含 ZTE/QCOM vendor keymaster/keymint blob，加密 /data 很可能无法直接解密；
- super 动态分区自动挂载、by-name slot 链接需实机确认；
- 触摸（Synaptics TCM）在 TWRP 界面下可用性待确认。
