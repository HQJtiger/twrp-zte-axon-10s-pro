#!/usr/bin/env python3
import os, sys, gzip, stat, struct

def pack(root, out):
    buf = bytearray()
    ino = 0
    entries = []
    for dirpath, dirs, files in os.walk(root):
        dirs.sort(); files.sort()
        rel = os.path.relpath(dirpath, root)
        if rel == '.': rel = ''
        entries.append((dirpath, rel, True))
        for f in files:
            entries.append((os.path.join(dirpath, f), os.path.join(rel, f), False))
    def add(mode, uid, gid, nlink, rdev, name, data=b''):
        nonlocal ino
        ino += 1
        nameb = name.encode() + b'\0'
        rmaj = os.major(rdev) if rdev else 0
        rmin = os.minor(rdev) if rdev else 0
        fields = [ino, mode, uid, gid, nlink, 0, len(data), 0, 0, rmaj, rmin, len(nameb), 0]
        buf.extend(b'070701' + b''.join(b'%08x' % x for x in fields))
        buf.extend(nameb)
        while len(buf) % 4: buf.append(0)
        buf.extend(data)
        while len(buf) % 4: buf.append(0)
    entries.sort(key=lambda e: e[1])
    for path, rel, isdir in entries:
        if rel == '': continue
        st = os.lstat(path)
        name = rel.replace(os.sep, '/')
        if stat.S_ISLNK(st.st_mode):
            add(0o120777, 0, 0, 1, 0, name, os.readlink(path).encode())
        elif stat.S_ISDIR(st.st_mode):
            add(0o040755, 0, 0, 2, 0, name)
        elif stat.S_ISREG(st.st_mode):
            data = open(path,'rb').read()
            mode = 0o100755 if (st.st_mode & 0o111) else 0o100644
            add(mode, 0, 0, 1, 0, name, data)
    add(0,0,0,1,0,'TRAILER!!!')
    with gzip.open(out+'.cpio.gz','wb') as f:
        f.write(buf)
    open(out+'.cpio','wb').write(buf)
    print(out+'.cpio.gz', len(buf), os.path.getsize(out+'.cpio.gz'))

if __name__=='__main__':
    pack(sys.argv[1], sys.argv[2])
