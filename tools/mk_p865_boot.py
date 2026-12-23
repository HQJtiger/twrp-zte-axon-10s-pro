#!/usr/bin/env python3
"""Build Android boot image v2 for P865A02 using stock boot_a header fields.

Usage: mk_p865_boot.py <kernel> <ramdisk> <dtb> <out> <cmdline>
Header addresses/page/version taken from stock boot_a (verified by bootimg.py dump):
kernel_addr=0x8000 ramdisk_addr=0x1000000 second_addr=0xf00000
tags_addr=0x100 page_size=4096 header_version=2 os_version=0x14000145
dtb_addr=0x1f00000 header_size=1660
"""
import hashlib, struct, sys
MAGIC=b'ANDROID!'
PAGE=4096
def pad(d):
    r=len(d)%PAGE
    return d if r==0 else d+b'\x00'*(PAGE-r)
def build(kernel, ramdisk, dtb, cmdline):
    hdr=bytearray(PAGE)
    hdr[0:8]=MAGIC
    struct.pack_into('<I',hdr,8,len(kernel))
    struct.pack_into('<I',hdr,12,0x8000)
    struct.pack_into('<I',hdr,16,len(ramdisk))
    struct.pack_into('<I',hdr,20,0x1000000)
    struct.pack_into('<I',hdr,24,0)          # second_size
    struct.pack_into('<I',hdr,28,0xf00000)   # second_addr
    struct.pack_into('<I',hdr,32,0x100)      # tags_addr
    struct.pack_into('<I',hdr,36,PAGE)
    struct.pack_into('<I',hdr,40,2)          # header_version
    struct.pack_into('<I',hdr,44,0x14000145) # os_version
    hdr[48:64]=b'\x00'*16
    cmd=cmdline.encode()
    assert len(cmd)<512
    hdr[64:576]=cmd.ljust(512,b'\x00')
    sha=hashlib.sha1()
    for sz,data in ((len(kernel),kernel),(len(ramdisk),ramdisk),(0,b''),(0,b'')):
        sha.update(struct.pack('<I',sz)); sha.update(data)
    hdr[576:608]=sha.digest()
    hdr[608:1632]=b'\x00'*1024
    struct.pack_into('<I',hdr,1632,0)        # recovery_dtbo_size
    struct.pack_into('<Q',hdr,1636,0)        # recovery_dtbo_offset
    struct.pack_into('<I',hdr,1644,1660)     # header_size
    struct.pack_into('<I',hdr,1648,len(dtb))
    struct.pack_into('<Q',hdr,1652,0x1f00000) # dtb_addr
    hdr_bytes=bytes(hdr)
    if len(hdr_bytes) < PAGE:
        hdr_bytes += b'\x00'*(PAGE-len(hdr_bytes))
    return hdr_bytes[:PAGE]+pad(kernel)+pad(ramdisk)+pad(dtb)
if __name__=='__main__':
    if len(sys.argv)!=6:
        print(__doc__); sys.exit(2)
    k=open(sys.argv[1],'rb').read(); r=open(sys.argv[2],'rb').read(); d=open(sys.argv[3],'rb').read()
    out=build(k,r,d,sys.argv[5])
    open(sys.argv[4],'wb').write(out)
    print('wrote',sys.argv[4],len(out),'kernel',len(k),'ramdisk',len(r),'dtb',len(d),'cmdline',sys.argv[5])
    print('md5',hashlib.md5(out).hexdigest())
