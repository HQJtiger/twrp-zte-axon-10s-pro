#!/usr/bin/env python3
"""Extract stock recovery_a prebuilt blobs for device/zte/p865a02/prebuilt/.

Writes:
  kernel             - kernel Image (stock recovery kernel, 39,915,532 B)
  dtb_recovery.img   - stock recovery multi-DTB blob (1,518,654 B, NOT boot_a's dtb)
  recovery_dtbo.img  - stock recovery_dtbo / dtbo table (1,832,076 B, d7b7ab1e magic)
"""
import os, sys, hashlib, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pack_recovery_img import parse_v2


def main():
    ap = argparse.ArgumentParser(description="Extract prebuilt kernel/dtb/recovery_dtbo from stock recovery_a.img")
    ap.add_argument("stock_recovery", help="path to stock recovery_a.img (100 MiB dump)")
    ap.add_argument("--out-dir", default="prebuilt", help="output directory (default: ./prebuilt)")
    args = ap.parse_args()

    h, p, used = parse_v2(open(args.stock_recovery, "rb").read())
    if not p["recovery_dtbo"] or not p["dtb"]:
        raise SystemExit("input is not a stock-style recovery image (missing recovery_dtbo/dtb)")
    os.makedirs(args.out_dir, exist_ok=True)
    for name, data in (("kernel", p["kernel"]), ("dtb_recovery.img", p["dtb"]), ("recovery_dtbo.img", p["recovery_dtbo"])):
        out = os.path.join(args.out_dir, name)
        with open(out, "wb") as f:
            f.write(data)
        print("%-20s %d bytes md5=%s -> %s" % (name, len(data), hashlib.md5(data).hexdigest(), out))


if __name__ == "__main__":
    main()
