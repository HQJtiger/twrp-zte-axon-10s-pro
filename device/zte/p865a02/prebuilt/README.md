# prebuilt binaries (not committed to git)

`BoardConfig.mk` expects the following files in this directory for a full `m recoveryimage` build:

| File | Size (bytes) | MD5 | Source |
|---|---|---|---|
| `kernel` | 39,915,532 | `abbcb2dd99e684eb9db5c8c0a4584e82` (published recovery.img) or `937b0087c0c05006a5ca0dcb10b3d09c` (from stock `recovery_a`) | kernel Image |
| `dtb_recovery.img` | 1,518,654 | `d1c98bf0bd84b157a31c709bf17bbcc4` | stock recovery `dtb` (multi-DTB blob; **do not use boot_a's 1,519,350 B dtb**) |
| `recovery_dtbo.img` | 1,832,076 | `24860bf22c7bcbefd65817af79b27e52` | stock recovery `recovery_dtbo` (also equals first 1,832,076 bytes of `dtbo_a`) |

To extract `kernel` (stock recovery kernel), `dtb_recovery.img` and `recovery_dtbo.img` directly from a stock `recovery_a.img` dump:

```bash
python3 tools/extract_stock_recovery_parts.py /path/to/recovery_a.img --out-dir device/zte/p865a02/prebuilt
```

Note: `extract_stock_recovery_parts.py` writes the stock recovery kernel (`md5 937b0087...`) as `prebuilt/kernel`. Both it and the `boot_a` kernel (`abbcb2dd...`, used in the published recovery.img) are 4.19.81-perf+ images of the same build and work for TWRP; use `abbcb2dd...` if you want to match the published prebuilt kernel hash.
