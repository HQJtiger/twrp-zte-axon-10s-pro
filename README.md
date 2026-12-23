# TWRP 3.7.1 for ZTE Axon 10S Pro (P865A02 / A2020SP)

SM8250 (kona) / msm-4.19 平台 TWRP **3.7.1_12-p865a02-1**（recovery-as-boot 形式，内核与 dtb 取自原厂 Android 10 `boot_a`）。

## ✅ 真机验证结果（2026-12-23）

**当前推荐镜像：`twrp-p865a02-adbfix5.img`**
- 大小：65,835,008 B，MD5：`d5f7bc512d4a86b9270887c5176d49aa`
- 下载：https://aka.doubaocdn.com/s/lrB8OfZL21

真机实测表现：
- 刷到 `boot_a` 后 **正常进入 TWRP 图形界面**；
- USB 枚举 **`18d1:d001`**，`adb devices` 显示 **`320104717457 recovery`**（root shell 可用）；
- `adb push` 实测约 **96–110 MB/s**；
- 触摸设备已注册：`synaptics_tcm_touch`（`/dev/input/event5`）；背光节点 `/sys/class/backlight/panel0-backlight` 存在；
- 版本号 `3.7.1_12-p865a02-1`。

其他版本存档：
- `twrp-p865a02-full.img`（65,933,312 B，md5 `ae2c2ef32e141833590d749c2ecffe85`）：能显示 TWRP 界面但 **USB 完全无枚举**（configfs 关闭导致）。下载：https://aka.doubaocdn.com/s/gEKCWgchCm
- 完整设备树/日志/prebuilt kernel+dtb 包（14 MB）：https://aka.doubaocdn.com/s/6P1VEORPth

## 三个关键实测结论（必读）

### 1. TWRP 只能刷在 `boot_a`，不要刷 `recovery_a`
- 这台机器虽然**有** `recovery_a` / `recovery_b` 分区（各 100 MiB = `0x6400000` = 104,857,600 B，原厂两槽相同 md5 `20d7f2eb1f59fd1ca04e67eeb4d9b55f`），但**ZTE 的 ABL 从 `recovery_a` 引导 TWRP 会失败**：连**未改动的原版 TWRP** 放进 `recovery_a` 也会在开机约 14 秒后退回 fastboot。
- 原因推断：原厂 `recovery_a.img` 带有自己的 `recovery_dtbo`（1,832,076 B）和不同的 dtb（1,518,654 B，不同于 `boot_a` 的 1,519,350 B），ABL 的 recovery 引导路径与本镜像 header 布局不兼容。
- 因此 TWRP 正确用法是 **recovery-as-boot 放在 `boot_a`**：
  - 用 TWRP：刷 `adbfix5` 到 `boot_a`；
  - 用 Android / Linux：刷回对应的 `boot_a` 镜像即可。
  - 原厂 ZTE recovery 已保留在 `recovery_a`（若被覆盖，用原厂备份恢复）。

### 2. 重启后十几秒自动掉回 fastboot？先 `fastboot erase misc`！
真机调试中反复出现的现象：无论从 fastboot 执行 `reboot` 还是 `reboot recovery`，设备都在 **11–14.5 秒**重新回到 fastboot（`18d1:d00d`）。根因是 `misc` 分区的 bootloader 控制块（BCB）里残留了引导命令，ABL 每次读到都会强制引导回 bootloader。

**解法（实测立竿见影）：**
```bash
fastboot erase misc
fastboot set_active a   # 若槽位标记异常可顺手执行
fastboot reboot
```
执行后原厂 `boot_a` 在 42 秒左右正常启动到 `sys.boot_completed=1`（Evolution X GSI，GPU 固件正常加载），TWRP `adbfix3/5` 在 23 秒左右正常进入 TWRP 并上线 adb。

另外：在 Android（GSI）里执行 `adb reboot recovery` 有时会卡在关机阶段十几秒；需要立即重启可清理 misc 后执行 `reboot -f` 或进 fastboot 清 misc 再重启。

### 3. 原版 USB 不枚举的修复（configfs + os_desc + bootdevice 软链接）
原版 TWRP `init.rc` 在 `on early-init` 写 `setprop sys.usb.configfs 0`（走旧 `android_usb` sysfs），而 kona/msm-4.19 只支持 **configfs USB gadget**。`adbfix5` 做了 3 处补丁（见 `tools/patch_twrp5.py`）：

1. `on early-init` 中改为：
   ```
   setprop sys.usb.configfs 1
   setprop sys.usb.controller a600000.dwc3
   ```
2. `on fs && property:sys.usb.configfs=1` 块中参照原厂 `init.recovery.qcom.rc` 补齐 Windows OS 描述符（没有它 Windows 下驱动匹配可能失败）：
   ```
   write /config/usb_gadget/g1/bcdUSB 0x0200
   write /config/usb_gadget/g1/os_desc/use 1
   write /config/usb_gadget/g1/os_desc/b_vendor_code 0x1
   write /config/usb_gadget/g1/os_desc/qw_sign "MSFT100"
   ```
3. `on init` 中补上 `/dev/block/bootdevice` 软链接（TWRP 的 `recovery.fstab` 路径前缀是 `/dev/block/bootdevice/by-name/...`，缺省环境只有 `/dev/block/by-name` 而没有该前缀软链接）：
   ```
   symlink /dev/block/platform/soc/1d84000.ufshc /dev/block/bootdevice
   ```

## 刷入与恢复速查

```bash
# 进 fastboot 后（bootloader 已解锁，vbmeta flags=3）
fastboot flash boot_a twrp-p865a02-adbfix5.img
fastboot erase misc
fastboot reboot
# 约 20~25 秒后：adb devices 应看到 320104717457 recovery
```

回到原厂 Android（Evolution X GSI，boot_a 原厂镜像 md5 `56497f5f5f467147cd0a9f9dc79d3379`）：
```bash
fastboot flash boot_a boot_a_stock.img
fastboot erase misc
fastboot set_active a
fastboot reboot
# 若因多次失败导致槽位异常，set_active a 会重置 unbootable 标记
```

注意：ZTE ABL **不支持 `fastboot boot`**（报 `Failed to load/authenticate boot image: Load Error`），也不支持 `fetch:super`，刷入验证只能写分区后引导；原生 boot_a 备份（`F:\axon-port-work\backups-r7\`）与 `recovery_a` 备份均已留存。9008 crash-dump（`19d2:0112`）在本机为 `mode=2` 流模式，不支持切换 mode 0 上传 Firehose，只能用 SAHARA `RESET_REQ`（`<II` 7,8）触发重启，救砖需按键进 fastboot。

## 仓库结构与工具
- `device/zte/p865a02/`、`build.sh`、`build_patches/`：原始 TWRP 3.7.1_12 设备树与构建补丁（lunch `twrp_p865a02-eng && m -j12 bootimage`）。
- `patches/0001-recovery-init-enable-usb-configfs.patch`：针对 `bootable/recovery/etc/init.rc` 的源码级补丁（不含 bootdevice symlink，完整改动参照 `tools/patch_twrp5.py`）。
- `tools/bootimg.py`、`tools/mk_p865_boot.py`、`tools/pack_newc.py`：boot 镜像打包与 newc cpio 打包脚本。
- `tools/patch_twrp2.py` / `tools/patch_twrp5.py`：直接对原版镜像的 ramdisk 打补丁重打包（cpio newc 格式逐字节 roundtrip 自检）。
