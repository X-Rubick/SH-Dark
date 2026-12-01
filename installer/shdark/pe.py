"""Minimal reader for resources inside PE files (.dll/.mun/.msstyles)."""
import struct


def resources(path_or_bytes):
    """Return list of ([type, name, lang], data_bytes, file_offset)."""
    d = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, 'rb').read()
    pe = struct.unpack_from('<I', d, 0x3C)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    osz = struct.unpack_from('<H', d, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from('<H', d, opt)[0]
    dd = opt + (96 if magic == 0x10B else 112)
    rva = struct.unpack_from('<I', d, dd + 2 * 8)[0]
    secs = []
    for i in range(nsec):
        vs, va, rs, ro = struct.unpack_from('<IIII', d, opt + osz + i * 40 + 8)
        secs.append((va, max(vs, rs), ro))

    def off(r):
        for va, s, ro in secs:
            if va <= r < va + s:
                return r - va + ro
        raise ValueError('rva outside sections')

    base = off(rva)

    def name(n):
        if n & 0x80000000:
            o = base + (n & 0x7FFFFFFF)
            ln = struct.unpack_from('<H', d, o)[0]
            return d[o + 2:o + 2 + 2 * ln].decode('utf-16le')
        return n

    out = []

    def walk(o, path):
        ne, ni = struct.unpack_from('<HH', d, o + 12)
        for i in range(ne + ni):
            n, t = struct.unpack_from('<II', d, o + 16 + i * 8)
            if t & 0x80000000:
                walk(base + (t & 0x7FFFFFFF), path + [name(n)])
            else:
                r, s = struct.unpack_from('<II', d, base + t)
                fo = off(r)
                out.append((path + [name(n)], d[fo:fo + s], fo))

    walk(base, [])
    return out


def find(path_or_bytes, rtype, rid):
    for p, data, fo in resources(path_or_bytes):
        if p[0] == rtype and p[1] == rid:
            return data, fo
    return None, None
