#!/usr/bin/env python3
"""Patch a TWRP ramdisk cpio (already gunzipped) so USB uses configfs on kona/msm-4.19.

usage: patch_twrp2.py <in.cpio> <out.cpio.gz>

What it does:
  - parses newc cpio, re-serializes it and verifies byte-identical roundtrip first
  - in system/etc/init/hw/init.rc:
      setprop sys.usb.configfs 0  ->  setprop sys.usb.configfs 1
      + inserts "    setprop sys.usb.controller a600000.dwc3" right after that line
  - writes gzip (mtime=0) of patched cpio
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


def serialize(ents):
    b = bytearray()
    for f, name, data in ents:
        fs = len(data)
        fields = [f[0], f[1], f[2], f[3], f[4], f[5], fs, f[7], f[8], f[9], f[10], len(name), 0]
        hdr = b"070701" + b"".join(b"%08x" % v for v in fields)
        assert len(hdr) == 110
        b += hdr + name
        b += b"\x00" * ((-len(b)) % 4)
        b += data
        b += b"\x00" * ((-len(b)) % 4)
    return bytes(b)


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    orig = open(src, "rb").read()
    ents = parse(orig)
    print("orig entries", len(ents), "len", len(orig))

    rt = serialize(ents)
    rt += b"\x00" * ((-len(rt)) % 512)
    assert rt == orig, "roundtrip mismatch on original cpio!"
    print("roundtrip OK")

    TARGET = b"system/etc/init/hw/init.rc"
    patched = 0
    for e in ents:
        if e[1][:-1] == TARGET:
            rc = e[2]
            assert b"setprop sys.usb.configfs 0" in rc
            rc = rc.replace(b"setprop sys.usb.configfs 0", b"setprop sys.usb.configfs 1")
            anchor = b"setprop sys.usb.configfs 1\n"
            ins = b"    setprop sys.usb.controller a600000.dwc3\n"
            assert anchor in rc and ins not in rc
            rc = rc.replace(anchor, anchor + ins, 1)
            e[2] = rc
            e[0][6] = len(rc)
            patched += 1
    assert patched == 1, patched
    print("patched entries", patched)

    out = serialize(ents)
    out += b"\x00" * ((-len(out)) % 512)
    chk = parse(out)
    assert len(chk) == len(ents)
    for a, b in zip(ents, chk):
        assert a[1] == b[1] and a[0][:6] == b[0][:6] and a[2] == b[2]
    print("verify OK, cpio len", len(out))

    with open(dst, "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as g:
            g.write(out)
    print("wrote", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
