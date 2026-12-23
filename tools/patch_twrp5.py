#!/usr/bin/env python3
"""Build verified TWRP adbfix5 ramdisk (configfs USB + os_desc + bootdevice symlink)
from an unpacked TWRP newc ramdisk cpio, then repack into a boot image.

Usage:
  python patch_twrp5.py twrp-ramdisk.cpio twrp-ramdisk-adbfix5.cpio.gz
  python bootimg.py pack twrp-p865a02-full.img twrp-p865a02-adbfix5.img \
      --kernel kernel.bin --ramdisk twrp-ramdisk-adbfix5.cpio.gz --dtb dtb.bin
"""
import gzip
import sys


def parse(buf):
    pos = 0
    out = []
    while True:
        h = buf[pos:pos + 110]
        assert h[:6] == b"070701", (pos, h[:10])
        f = [int(h[6 + i * 8:14 + i * 8], 16) for i in range(13)]
        pos += 110
        name = buf[pos:pos + f[11]]
        pos += f[11]
        pos += (-pos) % 4
        data = buf[pos:pos + f[6]]
        pos += f[6]
        pos += (-pos) % 4
        out.append([f, name, data])
        if name[:-1] == b"TRAILER!!!":
            break
    return out


def ser(ents):
    b = bytearray()
    for f, name, data in ents:
        fs = len(data)
        fields = [f[0], f[1], f[2], f[3], f[4], f[5], fs, f[7], f[8], f[9], f[10], len(name), 0]
        b += b"070701" + b"".join(b"%08x" % v for v in fields)
        b += name
        b += b"\x00" * ((-len(b)) % 4)
        b += data
        b += b"\x00" * ((-len(b)) % 4)
    return bytes(b)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    orig = open(src, "rb").read()
    ents = parse(orig)
    rt = ser(ents)
    rt += b"\x00" * ((-len(rt)) % 512)
    assert rt == orig, "roundtrip mismatch on original cpio!"

    for e in ents:
        if e[1][:-1] == b"system/etc/init/hw/init.rc":
            rc = e[2]
            assert b"setprop sys.usb.configfs 0" in rc
            rc = rc.replace(b"setprop sys.usb.configfs 0", b"setprop sys.usb.configfs 1")
            a = b"setprop sys.usb.configfs 1\n"
            rc = rc.replace(a, a + b"    setprop sys.usb.controller a600000.dwc3\n", 1)
            fs_a = b"    mkdir /config/usb_gadget/g1/functions/ffs.fastboot\n"
            fs_i = (b"    write /config/usb_gadget/g1/bcdUSB 0x0200\n"
                    b"    write /config/usb_gadget/g1/os_desc/use 1\n"
                    b"    write /config/usb_gadget/g1/os_desc/b_vendor_code 0x1\n"
                    b"    write /config/usb_gadget/g1/os_desc/qw_sign \"MSFT100\"\n")
            assert fs_a in rc
            rc = rc.replace(fs_a, fs_a + fs_i, 1)
            oni = b"on init\n"
            assert oni in rc
            rc = rc.replace(oni, oni + b"    symlink /dev/block/platform/soc/1d84000.ufshc /dev/block/bootdevice\n", 1)
            e[2] = rc

    out = ser(ents)
    out += b"\x00" * ((-len(out)) % 512)
    with open(dst, "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as g:
            g.write(out)
    print("wrote", dst)


if __name__ == "__main__":
    main()
