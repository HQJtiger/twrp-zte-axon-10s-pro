import os, struct, hashlib, argparse, sys

PAGE = 4096
PARTITION_MAX = 0x6400000  # 104857600 = 100 MiB (recovery_a/b partition size)


def align(x, page=PAGE):
    return ((x + page - 1) // page) * page


def parse_v2(buf):
    if buf[:8] != b"ANDROID!":
        raise ValueError("not an Android boot image: %r" % buf[:8])
    u32 = lambda o: struct.unpack_from("<I", buf, o)[0]
    u64 = lambda o: struct.unpack_from("<Q", buf, o)[0]
    page, hv = u32(36), u32(40)
    if hv != 2 or page != 4096:
        raise ValueError("expected header_version=2 page_size=4096, got %d / %d" % (hv, page))
    ks, rs, ss = u32(8), u32(16), u32(24)
    rdsz, rdoff = u32(1632), u64(1636)
    dbsz = u32(1648)
    off = page
    k_off = off
    off += align(ks, page)
    r_off = off
    off += align(rs, page)
    s_off = off
    off += align(ss, page)
    if rdsz and rdoff != off:
        raise ValueError("recovery_dtbo_offset %d != expected %d" % (rdoff, off))
    rd_real = off
    if rdsz:
        off += align(rdsz, page)
    db_real = off
    if dbsz:
        off += align(dbsz, page)
    h = {
        "kernel_addr": u32(12), "ramdisk_addr": u32(20),
        "second_addr": u32(28), "tags_addr": u32(32),
        "page_size": page, "header_version": hv, "os_version": u32(44),
        "name": buf[48:64].split(b"\x00")[0], "extra_cmdline": buf[608:1632].split(b"\x00")[0],
        "dtb_addr": u64(1652),
        "cmdline": buf[64:576].split(b"\x00")[0].decode("utf-8"), "id": buf[576:608],
    }
    p = {
        "kernel": buf[k_off:k_off + ks],
        "ramdisk": buf[r_off:r_off + rs],
        "second": buf[s_off:s_off + ss],
        "recovery_dtbo": buf[rd_real:rd_real + rdsz] if rdsz else b"",
        "dtb": buf[db_real:db_real + dbsz] if dbsz else b"",
    }
    return h, p, off


def sha1_id(kernel, ramdisk, second, recovery_dtbo, dtb):
    # AOSP mkbootimg v2 id: sha1 over (data + uint32_le(size)) for
    # kernel, ramdisk, second, recovery_dtbo, dtb. Verified against stock recovery_a.img.
    s = hashlib.sha1()
    for d in (kernel, ramdisk, second, recovery_dtbo, dtb):
        s.update(d)
        s.update(struct.pack("<I", len(d)))
    return s.digest()


def pack_v2(h, kernel, ramdisk, second, recovery_dtbo, dtb, cmdline):
    page = h["page_size"]
    hdr = bytearray(page)
    hdr[0:8] = b"ANDROID!"
    struct.pack_into("<I", hdr, 8, len(kernel))
    struct.pack_into("<I", hdr, 12, h["kernel_addr"])
    struct.pack_into("<I", hdr, 16, len(ramdisk))
    struct.pack_into("<I", hdr, 20, h["ramdisk_addr"])
    struct.pack_into("<I", hdr, 24, len(second))
    struct.pack_into("<I", hdr, 28, h["second_addr"])
    struct.pack_into("<I", hdr, 32, h["tags_addr"])
    struct.pack_into("<I", hdr, 36, page)
    struct.pack_into("<I", hdr, 40, h["header_version"])
    struct.pack_into("<I", hdr, 44, h["os_version"])
    hdr[48:64] = h["name"][:15].ljust(16, b"\x00")
    c = cmdline.encode("utf-8")
    if len(c) >= 512:
        raise ValueError("cmdline too long (%d >= 512)" % len(c))
    hdr[64:576] = c.ljust(512, b"\x00")
    hdr[608:1632] = h["extra_cmdline"][:1023].ljust(1024, b"\x00")

    rd_off = page + align(len(kernel), page) + align(len(ramdisk), page) + align(len(second), page)
    struct.pack_into("<I", hdr, 1632, len(recovery_dtbo))
    struct.pack_into("<Q", hdr, 1636, rd_off if recovery_dtbo else 0)
    struct.pack_into("<I", hdr, 1644, 1660)
    struct.pack_into("<I", hdr, 1648, len(dtb))
    struct.pack_into("<Q", hdr, 1652, h.get("dtb_addr", 0x1F00000))
    hdr[576:596] = sha1_id(kernel, ramdisk, second, recovery_dtbo, dtb)  # 20B sha1 + 12B zero

    out = bytearray(hdr)
    for d in (kernel, ramdisk, second, recovery_dtbo, dtb):
        if d:
            out += d + b"\x00" * (align(len(d), page) - len(d))
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description="Pack standalone TWRP recovery.img (header v2) for ZTE Axon 10S Pro (P865A02)")
    ap.add_argument("--stock-recovery", required=True, help="stock recovery_a.img (source of header fields, recovery_dtbo, dtb, cmdline)")
    ap.add_argument("--ramdisk-gz", required=True, help="patched TWRP ramdisk .cpio.gz (with USB configfs + bootdevice symlink fixes)")
    ap.add_argument("--kernel", help="kernel Image path (default: kernel embedded in --stock-recovery)")
    ap.add_argument("--cmdline", help="override kernel cmdline (default: stock recovery cmdline + androidboot.selinux=permissive)")
    ap.add_argument("--out", required=True, help="output recovery.img path")
    args = ap.parse_args()

    stock_buf = open(args.stock_recovery, "rb").read()
    h, p, _ = parse_v2(stock_buf)
    if not p["recovery_dtbo"] or not p["dtb"]:
        raise SystemExit("stock recovery is missing recovery_dtbo or dtb; refusing to build boot-as-recovery format")

    kernel = open(args.kernel, "rb").read() if args.kernel else p["kernel"]
    ramdisk = open(args.ramdisk_gz, "rb").read()
    cmdline = args.cmdline or (h["cmdline"] + " androidboot.selinux=permissive")

    img = pack_v2(h, kernel, ramdisk, b"", p["recovery_dtbo"], p["dtb"], cmdline)
    if len(img) >= PARTITION_MAX:
        raise SystemExit("image size %d exceeds recovery partition size %d" % (len(img), PARTITION_MAX))
    with open(args.out, "wb") as f:
        f.write(img)

    # self verify
    fh, fp, used = parse_v2(img)
    assert used == len(img)
    assert fh["id"][:20] == sha1_id(kernel, ramdisk, b"", p["recovery_dtbo"], p["dtb"])
    assert fp["recovery_dtbo"] == p["recovery_dtbo"] and fp["dtb"] == p["dtb"]
    assert fp["kernel"] == kernel and fp["ramdisk"] == ramdisk
    md5 = hashlib.md5(img).hexdigest()
    sha256 = hashlib.sha256(img).hexdigest()
    print("wrote %s: %d bytes (partition limit %d)" % (args.out, len(img), PARTITION_MAX))
    print("MD5:    %s" % md5)
    print("SHA256: %s" % sha256)
    print("header: v%d page=%d recovery_dtbo=%d@%d dtb=%d cmdline=%s" % (
        fh["header_version"], fh["page_size"], len(p["recovery_dtbo"]),
        struct.unpack_from("<Q", img, 1636)[0], len(p["dtb"]), fh["cmdline"]))


if __name__ == "__main__":
    main()
