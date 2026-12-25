#!/usr/bin/python3 -I
"""Unpack the game's compressed pictures from Track 02 (engine $6710-$693D, bank $86).

    python3 -I tools/gfx/unpack.py 0x1B15F0 --png build/gfx/status.png [--width 40]
    python3 -I tools/gfx/unpack.py --find 0x1B0000 0x1B6000          # every offset that unpacks to its stated size

Format: size (2 bytes), mode (0: stored), then groups of a flag byte and eight items, highest bit first. Bit 1: one byte as it is.
Bit 0: a word w: length n = w & 15, distance d = w >> 4. d > 0: copy n + 3 bytes from d back (n = 15: 18 + the next byte).
d = 0: the next n + 16 bytes as they are (n = 15: 31 + the next byte). Pictures are 8x8 tiles of 32 bytes, in rows."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402
from rom.disc import Disc  # noqa: E402


def unpack(d, p=0):
    """-> (bytes, end of the packed data); ValueError if it is not one."""
    size, mode, p = d[p] | d[p + 1] << 8, d[p + 2], p + 3
    if not size:
        raise ValueError('empty')
    if not mode:
        return bytes(d[p:p + size]), p + size
    out, mask = bytearray(), 0
    while len(out) < size:
        mask >>= 1
        if not mask:
            mask, flags, p = 0x80, d[p], p + 1
        if flags & mask:
            out.append(d[p])
            p += 1
            continue
        w, p = d[p] | d[p + 1] << 8, p + 2
        n, back = w & 15, w >> 4
        if n == 15:
            n, p = d[p] + (18 if back else 31), p + 1
        else:
            n += 3 if back else 16
        if back > len(out):
            raise ValueError('points before the start')
        if back:
            for _ in range(n):
                out.append(out[-back])
        else:
            out += d[p:p + n]
            p += n
    if len(out) != size:
        raise ValueError('runs past its size')
    return bytes(out), p


def picture(raw, width):
    from PIL import Image
    im = Image.new('L', (width * 8, -(-len(raw) // 32 // width) * 8))
    for t in range(len(raw) // 32):
        for y in range(8):
            a, b, c, d = raw[t * 32 + y * 2], raw[t * 32 + y * 2 + 1], raw[t * 32 + 16 + y * 2], raw[t * 32 + 17 + y * 2]
            for x in range(8):
                v = (a >> 7 - x & 1) | (b >> 7 - x & 1) << 1 | (c >> 7 - x & 1) << 2 | (d >> 7 - x & 1) << 3
                im.putpixel((t % width * 8 + x, t // width * 8 + y), v * 17)
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('offset', nargs='?', type=lambda s: int(s, 0))
    ap.add_argument('--find', nargs=2, type=lambda s: int(s, 0), metavar=('LO', 'HI'))
    ap.add_argument('--png')
    ap.add_argument('--width', type=int, default=40, help='tiles in a row')
    a = ap.parse_args()
    disc = Disc.original()
    if a.find:
        d = disc.read(a.find[0], a.find[1] - a.find[0] + 0x10000)
        for p in range(a.find[1] - a.find[0]):
            size = d[p] | d[p + 1] << 8
            if size < 0x400 or size % 32 or not d[p + 2]:
                continue
            try:
                out, end = unpack(d, p)
            except (ValueError, IndexError):
                continue
            if end - p < size * 0.8:
                print(f'{a.find[0] + p:#x}-{a.find[0] + end:#x}  {size:#x} bytes, {size // 32} tiles')
        return
    raw, end = unpack(disc.read(a.offset, 0x10000))
    print(f'{a.offset:#x}-{a.offset + end:#x}: {len(raw)} bytes, {len(raw) // 32} tiles')
    if a.png:
        Path(a.png).parent.mkdir(parents=True, exist_ok=True)
        picture(raw, a.width).save(a.png)


if __name__ == '__main__':
    main()
