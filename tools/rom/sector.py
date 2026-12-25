"""EDC and ECC for CD-ROM Mode 1 sectors (2352 bytes), after the algorithm in ECM (Neill Corlett).

    python3 -I tools/rom/sector.py TRACK.bin   # self-test: recompute the first 1000 sectors and compare
"""
import sys

EDC = []
for i in range(256):
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    EDC.append(e)

F = [0] * 256
B = [0] * 256
for i in range(256):
    j = ((i << 1) ^ (0x11D if i & 0x80 else 0)) & 0xFF
    F[i] = j
    B[i ^ j] = i


def edc(data):
    e = 0
    for b in data:
        e = (e >> 8) ^ EDC[(e ^ b) & 0xFF]
    return e


def _ecc_block(src, major_count, minor_count, major_mult, minor_inc):
    size = major_count * minor_count
    dest = bytearray(major_count * 2)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = src[index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = F[a]
        a = B[F[a] ^ b]
        dest[major] = a
        dest[major + major_count] = a ^ b
    return dest


def fix_sector(sector):
    """Recompute EDC and ECC of a Mode 1 sector in place."""
    sector[2064:2068] = edc(sector[0:2064]).to_bytes(4, "little")
    sector[2068:2076] = bytes(8)
    sector[2076:2248] = _ecc_block(sector[12:2076], 86, 24, 2, 86)
    sector[2248:2352] = _ecc_block(sector[12:2248], 52, 43, 86, 88)


def user_data(track: bytes) -> bytes:
    """The 2,048 data bytes of every sector of a Mode 1 track."""
    return b"".join(track[i + 16:i + 16 + 2048] for i in range(0, len(track), 2352))


if __name__ == "__main__":
    bad = 0
    with open(sys.argv[1], "rb") as f:
        for lba in range(1000):
            s = bytearray(f.read(2352))
            t = bytearray(s)
            fix_sector(t)
            bad += t != s
    print("mismatches:", bad)
