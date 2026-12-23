#!/usr/bin/env python3
"""Android boot image (header v0/v1/v2) dump & repack.

Two modes:
  dump  <boot.img>
  pack  <template_boot.img> <out.img> --kernel K --ramdisk R [--dtb D]
                                     [--cmdline "..."]

`pack` reuses every address/field from the template and only swaps the
payloads, so the result stays byte-compatible with what the device's ABL
already accepts (same page size, same header version, same load addresses).

The id[] field is the SHA1 over kernel+ramdisk+second(+recovery_dtbo) sizes
and data, as defined by AOSP's mkbootimg.
"""
import hashlib
import os
import struct
import sys

MAGIC = b'ANDROID!'


def u32(buf, off):
    return struct.unpack_from('<I', buf, off)[0]


def u64(buf, off):
    return struct.unpack_from('<Q', buf, off)[0]


def cstr(raw):
    return raw.split(b'\x00')[0].decode('utf-8', 'replace')


def parse_header(buf):
    if buf[:8] != MAGIC:
        raise ValueError('not an Android boot image (magic=%r)' % buf[:8])
    h = {
        'kernel_size': u32(buf, 8),
        'kernel_addr': u32(buf, 12),
        'ramdisk_size': u32(buf, 16),
        'ramdisk_addr': u32(buf, 20),
        'second_size': u32(buf, 24),
        'second_addr': u32(buf, 28),
        'tags_addr': u32(buf, 32),
        'page_size': u32(buf, 36),
        'header_version': u32(buf, 40),
        'os_version': u32(buf, 44),
        'name': cstr(buf[48:64]),
        'cmdline': cstr(buf[64:576]),
        'id': buf[576:608],
        'extra_cmdline': cstr(buf[608:1632]),
        'recovery_dtbo_size': u32(buf, 1632),
        'recovery_dtbo_offset': u64(buf, 1636),
        'header_size': u32(buf, 1644),
    }
    if h['header_version'] >= 2:
        h['dtb_size'] = u32(buf, 1648)
        h['dtb_addr'] = u64(buf, 1652)
    return h


def pad(data, page):
    rem = len(data) % page
    return data if rem == 0 else data + b'\x00' * (page - rem)


def split_payloads(buf, h):
    page = h['page_size']
    off = page
    out = {}
    for key, size_key in (('kernel', 'kernel_size'), ('ramdisk', 'ramdisk_size'),
                          ('second', 'second_size')):
        size = h[size_key]
        out[key] = buf[off:off + size]
        off += ((size + page - 1) // page) * page
    if h.get('recovery_dtbo_size'):
        size = h['recovery_dtbo_size']
        out['recovery_dtbo'] = buf[off:off + size]
        off += ((size + page - 1) // page) * page
    if h.get('dtb_size'):
        size = h['dtb_size']
        out['dtb'] = buf[off:off + size]
        off += ((size + page - 1) // page) * page
    return out


def compute_id(h, kernel, ramdisk, second, recovery_dtbo=b''):
    sha = hashlib.sha1()
    for size, data in ((len(kernel), kernel), (len(ramdisk), ramdisk),
                       (len(second), second), (len(recovery_dtbo), recovery_dtbo)):
        sha.update(struct.pack('<I', size))
        sha.update(data)
    return sha.digest()


def build(h, kernel, ramdisk, second, dtb, cmdline):
    page = h['page_size']
    hdr = bytearray(max(4096, page))
    hdr[0:8] = MAGIC
    struct.pack_into('<I', hdr, 8, len(kernel))
    struct.pack_into('<I', hdr, 12, h['kernel_addr'])
    struct.pack_into('<I', hdr, 16, len(ramdisk))
    struct.pack_into('<I', hdr, 20, h['ramdisk_addr'])
    struct.pack_into('<I', hdr, 24, len(second))
    struct.pack_into('<I', hdr, 28, h['second_addr'])
    struct.pack_into('<I', hdr, 32, h['tags_addr'])
    struct.pack_into('<I', hdr, 36, page)
    struct.pack_into('<I', hdr, 40, h['header_version'])
    struct.pack_into('<I', hdr, 44, h['os_version'])
    hdr[48:64] = h['name'].encode()[:15].ljust(16, b'\x00')
    hdr[64:576] = cmdline.encode()[:511].ljust(512, b'\x00')
    hdr[576:608] = compute_id(h, kernel, ramdisk, second)
    hdr[608:1632] = h['extra_cmdline'].encode()[:1023].ljust(1024, b'\x00')
    struct.pack_into('<I', hdr, 1644, 1660)
    if h['header_version'] >= 2:
        struct.pack_into('<I', hdr, 1648, len(dtb))
        struct.pack_into('<Q', hdr, 1652, h.get('dtb_addr', 0))

    parts = [bytes(hdr[:page]).ljust(page, b'\x00') if h['header_size'] <= page else bytes(hdr)]
    parts.append(pad(kernel, page))
    parts.append(pad(ramdisk, page))
    if second:
        parts.append(pad(second, page))
    if dtb and h['header_version'] >= 2:
        parts.append(pad(dtb, page))
    return b''.join(parts)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    mode = argv[1]

    if mode == 'dump':
        with open(argv[2], 'rb') as fh:
            buf = fh.read()
        h = parse_header(buf)
        filesize = len(buf)
        for k in ('kernel_size', 'kernel_addr', 'ramdisk_size', 'ramdisk_addr',
                  'second_size', 'second_addr', 'tags_addr', 'page_size',
                  'header_version', 'os_version', 'header_size'):
            print('%-20s %d (0x%x)' % (k, h[k], h[k]))
        print('%-20s %r' % ('name', h['name']))
        print('%-20s %r' % ('cmdline', h['cmdline']))
        print('%-20s %r' % ('extra_cmdline', h['extra_cmdline']))
        if h['header_version'] >= 2:
            print('%-20s %d (0x%x)' % ('dtb_size', h['dtb_size'], h['dtb_size']))
            print('%-20s %d (0x%x)' % ('dtb_addr', h['dtb_addr'], h['dtb_addr']))
        print('%-20s %d bytes' % ('image_size', filesize))
        p = split_payloads(buf, h)
        for k, v in p.items():
            print('  payload %-14s %d bytes' % (k, len(v)))
        return 0

    if mode == 'pack':
        tmpl, out = argv[2], argv[3]
        opts = {}
        i = 4
        while i < len(argv):
            if argv[i].startswith('--'):
                opts[argv[i][2:]] = argv[i + 1]
                i += 2
            else:
                i += 1
        with open(tmpl, 'rb') as fh:
            tbuf = fh.read()
        h = parse_header(tbuf)
        orig = split_payloads(tbuf, h)

        def load(key, default=b''):
            path = opts.get(key)
            if not path:
                return default
            with open(path, 'rb') as fh:
                return fh.read()

        img = build(h, load('kernel'), load('ramdisk'),
                    load('second', orig.get('second', b'')),
                    load('dtb', orig.get('dtb', b'')),
                    opts.get('cmdline', h['cmdline']))
        with open(out, 'wb') as fh:
            fh.write(img)
        print('wrote %s: %d bytes (page %d, header v%d)' % (out, len(img), h['page_size'], h['header_version']))
        return 0

    print('unknown mode %r' % mode, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
