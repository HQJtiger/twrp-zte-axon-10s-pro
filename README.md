# TWRP 3.7.1 for ZTE Axon 10S Pro (P865A02 / A2020SP)

SM8250（kona）/ msm-4.19 平台自制 TWRP **3.7.1_12-p865a02-1**。

目前仓库提供两种形态：**推荐「独立 `recovery.img`（刷入 `recovery_a/b`）」**，它已真机验证从 recovery 分区正常引导并可用 ADB，且不改动日常 Android 的 `boot_a`；旧的 **boot-as-recovery（刷入 `boot_a`）** 仅作为历史/备用方案保留。

---

## ✅ 当前推荐：独立 recovery.img（已真机验证通过）

- 镜像文件名：`twrp-p865a02-recovery.img`
- 大小：**67,670,016 B**（约 64.54 MiB，`recovery_a`/`recovery_b` 分区容量均为 **104,857,600 B = 100 MiB**）
- MD5：`df5f4a560c70c74397d9b25496beae2e`
- SHA256：`6a5abe3a8fe92750cf7d71b0e692534f20a91e1df65225d9c8a5a35878416606`
- 下载地址：https://aka.doubaocdn.com/s/IxMSb9SfIF

### 真机验证状态（2026-12-24）

已刷入 `recovery_a` 和 `recovery_b` 实测：
- `fastboot reboot recovery` 能从 **recovery 分区**正常进入 TWRP 图形界面（`ro.product.name=twrp_p865a02`，版本 `3.7.1_12-p865a02-1`）；
- 触摸正常；电脑端 USB ADB 正常上线（`PID_D001`，序列号 `320104717457`）；
- `/dev/block/bootdevice` 软链接正确指向 `/dev/block/platform/soc/1d84000.ufshc`；
- **`boot_a` 保持原厂/正常 Android**，刷回正常 `boot_a` 后 `sys.boot_completed=1` 正常进桌面。

### 刷入与进入方法

前置条件：Bootloader 已解锁；本机 `vbmeta` flags=3（disable-verity / disable-verification），镜像无需 AVB 签名。

```bash
# 1. 手机进入 fastboot 后，刷入 recovery_a（需要双槽都可进可再刷 recovery_b）
fastboot flash recovery_a twrp-p865a02-recovery.img
fastboot flash recovery_b twrp-p865a02-recovery.img   # 可选

# 2. 清理 misc 中残留的 BCB（避免旧 boot-recovery 指令干扰）
fastboot erase misc

# 3. 进入 TWRP（独立 recovery 分区专用进入方式）
fastboot reboot recovery
```

已进入正常 Android 后，也可以在系统内执行 `adb reboot recovery` 进入 TWRP。

> **注意：** ZTE ABL **不支持 `fastboot boot`**（会报 `Failed to load/authenticate boot image: Load Error`），所以不能临时 `fastboot boot` 试跑，必须刷入分区后引导。

---

## 独立 `recovery.img` 与旧 boot-as-recovery 的区别

| 对比项 | 独立 recovery.img（当前推荐） | 旧 boot-as-recovery（`adbfix5` 等） |
|---|---|---|
| 刷写分区 | `recovery_a` / `recovery_b` | `boot_a`（覆盖启动分区） |
| 对日常 Android 的影响 | **不影响 `boot_a`**，正常系统可随时启动 | 占用 `boot_a`，用 TWRP 与用 Android 需来回重刷 `boot_a` |
| 镜像格式 | 真正的 recovery 头布局（header v2，含 `recovery_dtbo`） | boot 镜像格式（`BOARD_USES_RECOVERY_AS_BOOT=true`） |
| `recovery_dtbo` 字段 | `size=1,832,076`，`offset` 指向实际文件偏移 | `size=0`（缺失） |
| `dtb` 字段 | 原厂 recovery 专用多 DTB 拼接块，`1,518,654 B` | 原厂 boot dtb，`1,519,350 B`（与 recovery 不同） |
| cmdline 关键差异 | 基于原厂 recovery cmdline + `androidboot.selinux=permissive` | 额外带 `twrpfastboot=1`、`androidboot.init_fatal_reboot_target=recovery` |
| 进入方式 | `fastboot reboot recovery` / `adb reboot recovery` | 刷入 `boot_a` 后普通重启 |
| 退出回 Android | 重启回系统即可（`boot_a` 未被动过） | 必须刷回原厂 `boot_a` |
| 在 `recovery_a` 上的表现 | **真机验证通过** | 约 25 秒退回 fastboot |

### 为什么以前刷 `recovery_a` 会退回 fastboot？

旧结论“这台机器 TWRP 只能刷 `boot_a`”已被修正。当时失败并不是 ZTE ABL 拒绝所有第三方 recovery 分区镜像，而是**把 boot 镜像直接塞进了 `recovery_a`**，与原厂 `recovery_a.img` 的引导结构不一致：

1. 原厂 `recovery_a.img` 是 **Android boot header v2 + `recovery_dtbo`** 的独立 recovery 结构，文件内布局为：
   `header | kernel | ramdisk | [second] | recovery_dtbo | dtb`。
   其中 `recovery_dtbo`（1,832,076 B，`d7b7ab1e` magic 的 dtbo 表）与 `dtbo_a` 分区前段内容一致，`recovery_dtbo_offset` 字段填写它在文件中的**绝对偏移**。
2. 旧 boot 镜像 `recovery_dtbo_size=0`，且 `dtb` 用的是 `boot_a` 的 dtb（1,519,350 B）而不是 recovery 的 dtb（1,518,654 B），ABL 按 recovery 结构读取/叠加 dtbo 时不匹配。
3. 旧包 cmdline 带 `androidboot.init_fatal_reboot_target=recovery` 与 `twrpfastboot=1`：一旦 init 遇到致命错误就按指定目标重启，容易加剧重启/回落 fastboot 的现象。

对齐原厂 recovery 的 `recovery_dtbo`、`dtb`、头部字段和 cmdline 后，独立 TWRP 即可在 `recovery_a/b` 正常引导。

---

## ⚠️ 已知小问题：BCB 残留导致 `adb shell reboot` 再次进入 TWRP

现象：`fastboot reboot recovery` 会在 `misc` 分区写入 `boot-recovery` BCB（bootloader control block，`command="boot-recovery"`）。进 TWRP 后如果直接执行 `adb shell reboot`（不擦 misc），手机会**再次回到 TWRP**；执行 `reboot bootloader` 后 `fastboot erase misc` 再重启则正常进 Android。

### 原因分析（基于 TWRP 3.7.1 源码）

1. **TWRP 启动时其实调过一次清 BCB**：`bootable/recovery/twrp.cpp` 主流程在启动早期调用了 `TWFunc::Clear_Bootloader_Message()`（内部调 `clear_bootloader_message()`）。
2. **写路径存在启动竞态且不重试**：`bootloader_message/bootloader_message.cpp` 的 `get_misc_blk_device()` 通过 `ReadDefaultFstab()` 找到 `/misc` 对应的 fstab 块路径（本机为 `/dev/block/bootdevice/by-name/misc`）。随后 `write_misc_partition()` 直接 `open(misc_blk_device, O_WRONLY)` —— **它不像读路径 `read_misc_partition()` 那样先调用 `wait_for_device()` 轮询等待最多 10 秒**。启动早期如果 ueventd 尚未建好该 `by-name` 节点/软链，单次 `open` 就会 `ENOENT` 失败；失败信息只通过 `LOGINFO` 写进 `recovery.log`，不重试、不弹窗。
3. **普通 `adb shell reboot` 不再清 BCB**：直接执行 shell 的 `reboot` 走 Android toybox/系统重启（设置 `sys.powerctl`），不经过 TWRP GUI 的退出收尾流程；同时源码里 `TWFunc::tw_reboot(rb_current/rb_system)` 分支原先也没有调 `Clear_Bootloader_Message()`。于是未清掉的 `command="boot-recovery"` 留在 `misc` 里，下次正常重启时 ABL 读到它便再次引导 recovery。`fastboot erase misc` 之所以能解决，正是因为它手动清掉了这段 BCB。

### 源码修复（已提交仓库，但**未重打进当前发布的已验证镜像**）

仓库源码补丁 `patches/0002-recovery-bcb-wait-and-clear-on-system-reboot.patch` 做了两处最小修改：
- 在 `write_misc_partition()` 开头加上与 `read_misc_partition()` 一致的 `wait_for_device(misc_blk_device, err)` 等待重试，消除启动早期清 BCB 的 `ENOENT` 竞态；
- 在 `TWFunc::tw_reboot()` 的 `rb_current` / `rb_system` 分支补上 `Clear_Bootloader_Message()`，确保从 TWRP 主动重启回正常系统前清掉残留 BCB。

> 当前对外发布的 `twrp-p865a02-recovery.img`（MD5 `df5f4a...`）是**包含新 BCB 补丁之前**编译的 ramdisk，因此它身上仍可能出现该现象；按要求本次只改源码和补丁，没有重新打包发布镜像。

### 使用当前已发布镜像时的临时规避方法（任选其一）

在 TWRP 的 ADB shell 可用时，执行完下面这条精确清零 BCB 区的命令再重启即可：

```bash
# 只把 misc 偏移 0 起的 2048 字节（sizeof(bootloader_message)）清零；
# 不影响偏移 2048 开始的 VENDOR_SPACE_OFFSET_IN_MISC（厂商区），必须带 conv=notrunc。
adb shell "dd if=/dev/zero of=/dev/block/bootdevice/by-name/misc bs=2048 count=1 conv=notrunc"
adb shell reboot
```

> **警告：** 千万不要对 `misc` 不带 `count`/`conv=notrunc` 地整盘 `dd`，也不要把大小写错成大块覆盖，以免破坏 BCB 之后的厂商数据区。若不想碰 `dd`，传统办法依然有效：`adb reboot bootloader` → `fastboot erase misc` → `fastboot reboot`。

---

## 仓库内容与源码补丁

- `device/zte/p865a02/`：已验证的独立 recovery 设备树（`BoardConfig.mk` 已关闭 `BOARD_USES_RECOVERY_AS_BOOT` / `TARGET_NO_RECOVERY`，`BOARD_RECOVERYIMAGE_PARTITION_SIZE := 104857600`，配置 `BOARD_INCLUDE_RECOVERY_DTBO := true`、`BOARD_PREBUILT_RECOVERY_DTBOIMAGE` 和 recovery 专用 `TARGET_PREBUILT_DTB`）。
- `device/zte/p865a02/prebuilt/README.md`：预置内核 / `dtb_recovery.img` / `recovery_dtbo.img` 的来源、MD5 与提取方法（二进制不入 git，由脚本从原厂备份提取）。
- `patches/0001-recovery-init-enable-usb-configfs.patch`：针对 `bootable/recovery/etc/init.rc` 的完整源码补丁（相对 TWRP 上游 HEAD 生成，`git apply` 路径基准为 `bootable/recovery/`），包含：
  - `setprop sys.usb.configfs 1` + `setprop sys.usb.controller a600000.dwc3`（本机 kona 内核只支持 configfs，不支持旧 `android_usb` sysfs）；
  - configfs `os_desc`（`bcdUSB` / `use` / `b_vendor_code` / `qw_sign`）Windows 兼容字段；
  - `on init` 创建 `symlink /dev/block/platform/soc/1d84000.ufshc /dev/block/bootdevice`，匹配 `recovery.fstab` 的 `/dev/block/bootdevice/by-name/...` 路径前缀。
- `patches/0002-recovery-bcb-wait-and-clear-on-system-reboot.patch`：上述 BCB 源码修复（`bootloader_message/bootloader_message.cpp` 与 `twrp-functions.cpp`）。
- `tools/pack_recovery_img.py`：**独立 `recovery.img` 打包器**（Android boot header v2，自动嵌入原厂 `recovery_dtbo`、`dtb`、按 AOSP 规则计算 SHA1 `id`，打包后自校验并检查小于 100 MiB）。用指定参数可直接复现本次已验证镜像的逐字节内容。
- `tools/extract_stock_recovery_parts.py`：从原厂 `recovery_a.img` 提取源码构建所需的 `prebuilt/kernel`、`prebuilt/dtb_recovery.img`、`prebuilt/recovery_dtbo.img`。
- `tools/patch_twrp5.py`、`tools/patch_twrp2.py`：对旧 TWRP ramdisk cpio 直接打 USB 修复补丁的工具（cpio newc `070701`、512 字节对齐自检）。
- `tools/bootimg.py` 等：早期 boot 镜像工具。**注意：旧 `bootimg.py` 的 `pack` 子命令不会写入 `recovery_dtbo` 字段，不能用来打独立 recovery 包；打独立 recovery 请统一用 `tools/pack_recovery_img.py`。**
- `build.sh`、`build_patches/`：源码环境构建脚本与 build/make、soong 补丁（`build.sh` 目标已改为 `m recoveryimage`）。

---

## 构建与打包方法

### 方法一：不跑完整源码编译，直接用打包脚本组装 `recovery.img`（推荐快速复现）

适合已有编译好的 TWRP ramdisk（或从 `out/target/product/p865a02/recovery.img` 里提取出的 ramdisk `.cpio.gz`），只需要重新对齐独立 recovery 头的场景。

1. 准备文件：
   - 原厂 `recovery_a.img`（100 MiB 完整分区备份，作为头结构 / `recovery_dtbo` / `dtb` / cmdline 模板）；
   - 打过 USB 与 `bootdevice` 补丁的 TWRP ramdisk `.cpio.gz`（必须含 `sys.usb.configfs 1`、`sys.usb.controller a600000.dwc3`、`/dev/block/bootdevice` symlink；cpio magic 为 6 字符 `070701`，末尾 512 字节对齐，gzip 压缩）；
   - kernel `Image`（本次发布镜像用的是与 TWRP 构建相同的 prebuilt kernel，大小 `39,915,532 B`，MD5 `abbcb2dd99e684eb9db5c8c0a4584e82`）。
2. 执行：
   ```bash
   python3 tools/pack_recovery_img.py \
     --stock-recovery recovery_a.img \
     --kernel prebuilt/kernel \
     --ramdisk-gz twrp-ramdisk-adbfix5.cpio.gz \
     --out twrp-p865a02-recovery.img
   ```
   上面这组输入生成的镜像与已发布、真机验证通过的版本**逐字节一致**（MD5 `df5f4a560c70c74397d9b25496beae2e`）。如果不传 `--kernel`，脚本默认使用 `recovery_a.img` 内的原厂 recovery kernel（与发布版所用的 TWRP prebuilt 内核仅有 4 字节二进制差异），其余头字段与 dtb/dtbo 仍与发布版一致。

### 方法二：完整 TWRP 源码编译 `m recoveryimage`

1. 按 TWRP 12.1 源码树（`manifest` 基于 Omni/TWRP 12.1，内核分支 msm-4.19 / Android 12 分支）同步源码，参考 `build_patches/` 打环境兼容补丁。
2. 将 `device/zte/p865a02/` 放到源码 `device/zte/p865a02/`。
3. 准备 `prebuilt` 文件（详见 `device/zte/p865a02/prebuilt/README.md`）：
   ```bash
   python3 tools/extract_stock_recovery_parts.py /path/to/recovery_a.img --out-dir device/zte/p865a02/prebuilt
   # 若希望 prebuilt/kernel 与本次发布镜像完全一致，可使用 MD5 为 abbcb2dd99e684eb9db5c8c0a4584e82 的 prebuilt kernel 覆盖该目录下的 kernel
   ```
4. 在源码 `bootable/recovery` 目录应用补丁：
   ```bash
   cd bootable/recovery
   git apply ../../patches/0001-recovery-init-enable-usb-configfs.patch
   git apply ../../patches/0002-recovery-bcb-wait-and-clear-on-system-reboot.patch   # 需要 BCB 修复时一并打上
   cd -
   ```
5. 编译：
   ```bash
   source build/envsetup.sh
   lunch twrp_p865a02-eng
   m -j12 recoveryimage
   ```
   输出位于 `out/target/product/p865a02/recovery.img`。确认大小 `< 104,857,600 B` 后即可刷入 `recovery_a`/`recovery_b`。

---

## 其他重要踩坑与恢复备忘

- **启动分区与槽位**：本机 slot a 为日常可用槽（`boot_a` 原厂/正常镜像 MD5 参考 `56497f5f5f467147cd0a9f9dc79d3379`，大小 `100,663,296 B`）。遇到异常反复进 fastboot 时可先 `fastboot erase misc` 和 `fastboot set_active a`。
- **旧 boot-as-recovery 存档**：`twrp-p865a02-adbfix5.img`（65,835,008 B，MD5 `d5f7bc512d4a86b9270887c5176d49aa`，下载 https://aka.doubaocdn.com/s/lrB8OfZL21 ）在 `boot_a` 下同样可进 TWRP GUI + ADB，但会占用 `boot_a`；不建议再把它刷进 `recovery_a`（已实测失败）。原厂 `recovery_a`/`recovery_b` 备份若需恢复为原厂 ZTE recovery，请刷回你本机备份的原厂镜像（原厂备份参考 MD5 `20d7f2eb1f59fd1ca04e67eeb4d9b55f`，100 MiB 含尾部数据）。
- **进不了 fastboot 时的 9008 提示**：设备若掉到 9008 crash-dump（VID `19d2:0112`），部分机器处于流模式不支持 Firehose 上传，可尝试通过 Sahara `RESET_REQ`（`<II` `7, 8`）复位重启，再抓 Android 启动初期约十几秒的 `adb reboot bootloader` 窗口进 fastboot；救砖尽量使用实体按键组合进 fastboot 或可靠的 EDL 流程，操作前先确认备份。
