#!/usr/bin/python3 -I
"""Pack a picture the way the game unpacks it (format: unpack.py). The parse is the shortest there is, so a changed picture
usually still fits where the original was.

    python3 -I tools/gfx/pack.py 0x1B1631 0x9DDA1        # packs the disc's own pictures again: size before and after"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gfx.unpack import unpack  # noqa: E402

FAR, LONGEST = 4095, 273


def matches(d):
    """-> for each position (length, distance) of the longest copy, the nearest one of that length."""
    last, prev, best = {}, [-1] * len(d), []
    for i in range(len(d)):
        key, n, at = d[i:i + 3], 0, 0
        if len(key) == 3:
            p, tries, most = last.get(key, -1), 0, min(LONGEST, len(d) - i)
            while p >= 0 and i - p <= FAR and tries < 4096 and n < most:
                if n == 0 or d[p + n] == d[i + n]:
                    k = 3
                    while k < most and d[p + k] == d[i + k]:
                        k += 1
                    if k > n:
                        n, at = k, i - p
                p, tries = prev[p], tries + 1
            prev[i], last[key] = last.get(key, -1), i
        best.append((n, at))
    return best


def pack(d, mode=3):
    """bytes -> packed bytes, header included."""
    d, n = bytes(d), len(d)
    best = matches(d)
    cost, step = [0] * (n + 1), [None] * n
    for i in range(n - 1, -1, -1):                 # in bits, the flag included
        c, s = cost[i + 1] + 9, ('byte', 1, 0)
        long, at = best[i]
        for k in range(3, long + 1):
            t = cost[i + k] + (17 if k < 18 else 25)
            if t < c:
                c, s = t, ('copy', k, at)
        for k in range(16, min(287, n - i + 1)):
            t = cost[i + k] + 8 * k + (17 if k < 31 else 25)
            if t < c:
                c, s = t, ('raw', k, 0)
        cost[i], step[i] = c, s
    out, i, items = bytearray([n & 255, n >> 8, mode]), 0, 0
    flag_at = 0
    while i < n:
        kind, k, at = step[i]
        if items % 8 == 0:
            flag_at = len(out)
            out.append(0)
        if kind == 'byte':
            out[flag_at] |= 0x80 >> items % 8
            out.append(d[i])
        else:
            base = 3 if kind == 'copy' else 16
            w = at << 4 | min(k - base, 15)
            out += bytes([w & 255, w >> 8])
            if k - base >= 15:
                out.append(k - base - 15)
            if kind == 'raw':
                out += d[i:i + k]
        items += 1
        i += k
    assert unpack(bytes(out) + bytes(8))[0] == d
    return bytes(out)


def main():
    from rom.disc import Disc
    disc = Disc.original()
    for a in sys.argv[1:]:
        off = int(a, 0)
        raw, end = unpack(disc.read(off, 0x10000))
        print(f'{off:#x}: {len(raw)} bytes, packed {end} on the disc, {len(pack(raw))} here')


if __name__ == '__main__':
    main()
