#!/usr/bin/python3 -I
"""The game's picture files: a table of 32-bit offsets, then the pieces, each with its length (2 bytes, itself included) and packed.

    python3 -I tools/gfx/archive.py --list [LO HI]       # every archive on the disc: offset, size, room, unpacked sizes

    a = Archive(disc, 0x83000);  a.raw(1)  a.set(1, data)  a.save(disc)      # a piece may grow while the file fits its place"""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402
from gfx.unpack import unpack  # noqa: E402

SECTOR = 2048
LIST = game.REPO / 'build/pictures.json'           # files the build rewrote


def parse(d, base=0):
    """-> [(start, end)] of the pieces of the archive at d[base:], None if there is none."""
    first = int.from_bytes(d[base:base + 4], 'little')
    if first % 4 or not 4 <= first <= 0x400 or base + first > len(d):
        return None
    offs = struct.unpack_from(f'<{first // 4}I', d, base)
    out = []
    for i, o in enumerate(offs):
        n = int.from_bytes(d[base + o:base + o + 2], 'little')
        if n < 5 or (i + 1 < len(offs) and o + n != offs[i + 1]):
            return None
        out.append((o, o + n))
    return out


class Archive:
    def __init__(self, disc, base):
        d = disc.read(base, 0x40000)
        parts = parse(d)
        if not parts:
            sys.exit(f'no archive at {base:#x}')
        self.base, self.end = base, parts[-1][1]
        self.pieces = [d[a + 2:b] for a, b in parts]
        room = self.end
        while room % SECTOR and d[room] == 0:                   # zeros up to the next sector belong to nobody
            room += 1
        self.room = room

    def raw(self, i):
        return unpack(self.pieces[i] + bytes(8))[0]

    def set(self, i, raw):
        from gfx.screen import packed
        self.pieces[i] = packed(bytes(raw))

    def save(self, disc):
        out, body = bytearray(), bytearray()
        at = 4 * len(self.pieces)
        for p in self.pieces:
            out += (at + len(body)).to_bytes(4, 'little')
            body += (len(p) + 2).to_bytes(2, 'little') + p
        out += body
        if len(out) > self.room:
            sys.exit(f'archive at {self.base:#x}: {len(out)} bytes, there is room for {self.room}')
        done = json.loads(LIST.read_text()) if LIST.exists() else []
        if [self.base, self.room] not in done:
            LIST.write_text(json.dumps(sorted(done + [[self.base, self.room]])))
        disc.patch(self.base, bytes(out) + bytes(max(0, self.end - len(out))))
        return len(out), self.room


def main():
    from rom.disc import Disc
    args = [a for a in sys.argv[1:] if a != '--list']
    lo, hi = (int(a, 0) for a in args) if args else (0x70000, 0x900000)
    disc = Disc.original()
    d = disc.read(lo, hi - lo)
    for p in range(0, len(d) - 0x800, SECTOR):
        parts = parse(d, p)
        if not parts:
            continue
        sizes = []
        for a, b in parts:
            try:
                raw, e = unpack(d[p + a + 2:p + b] + bytes(8))
                sizes.append(f'{len(raw):x}' + ('' if e == b - a - 2 else '?'))
            except (ValueError, IndexError):
                sizes.append(f'raw{b - a:x}')
        print(f'{lo + p:#x} {parts[-1][1]:#x} {len(parts)}: {" ".join(sizes)}')


if __name__ == '__main__':
    main()
