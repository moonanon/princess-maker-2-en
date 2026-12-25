"""A picture made of 8x8 tiles, or of 16x16 sprite cells, as pixels: take it from an archive, draw on it, put it back.

    a = Archive(disc, 0x6A5000)
    s = Screen(a, tiles=5, map=4, width=32)              # numbers of the pieces in the archive (archive.py --list)
    s = Screen(a, tiles=1, inside=0x8C0)                 # the map stands in front of the tiles in one piece
    s = Screen(a, tiles=[0, 1, 2, 3], map=(4, 0x200))    # tiles over several pieces; the map after 16 palettes. A place in a
                                                         # piece is (number, start) or (number, start, length)
    s.px[y][x]            colour 0-15 of the cell's palette;  s.pal[row][col] the palette of a cell
    s.keep(); a.save(disc)   fails if there are more different tiles than the piece holds, or if the file no longer fits its place

Room for new tiles: those of the cells that changed, blank ones that no cell shows (padding), and `spare`, a list."""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402
from gfx.pack import pack  # noqa: E402

CACHE = game.REPO / 'build/packed'


def packed(raw):
    """pack(), kept in build/packed so that a build only packs what changed."""
    at = CACHE / hashlib.md5(raw).hexdigest()
    if not at.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        at.write_bytes(pack(raw))
    return at.read_bytes()


def tile_out(t):
    """32 bytes -> 8 rows of 8 colours."""
    return [[(t[2 * y] >> 7 - x & 1) | (t[2 * y + 1] >> 7 - x & 1) << 1 | (t[16 + 2 * y] >> 7 - x & 1) << 2 | (t[17 + 2 * y] >> 7 - x & 1) << 3
             for x in range(8)] for y in range(8)]


def tile_in(rows):
    out = bytearray(32)
    for y, row in enumerate(rows):
        for plane, at in enumerate((2 * y, 2 * y + 1, 16 + 2 * y, 17 + 2 * y)):
            out[at] = sum((c >> plane & 1) << 7 - x for x, c in enumerate(row))
    return bytes(out)


def cell_out(c):
    """128 bytes -> a 16x16 sprite cell: four planes of 16 words."""
    w = struct.unpack('<64H', c)
    return [[sum((w[p * 16 + y] >> 15 - x & 1) << p for p in range(4)) for x in range(16)] for y in range(16)]


def cell_in(rows):
    w = [sum((c >> p & 1) << 15 - x for x, c in enumerate(rows[y])) for p in range(4) for y in range(16)]
    return struct.pack('<64H', *w)


class Screen:
    """Map words are palette << 12 | tile (+ base)."""

    def __init__(s, archive, tiles, width=40, map=None, inside=0, base=0, spare=()):
        s.archive, s.width, s.base, s.spare = archive, width, base, list(spare)
        s.tiles_at = [s.place(t) for t in (tiles if isinstance(tiles, list) else [(tiles, inside)])]
        s.map_at = s.place((tiles, 0, inside) if map is None else map)
        table = s.read(s.map_at)
        words = struct.unpack(f'<{len(table) // 2}H', table)
        s.words = list(words)
        s.old = [t[i:i + 32] for t in (s.read(at) for at in s.tiles_at) for i in range(0, len(t) - 31, 32)]
        s.count = len(s.old)
        height = len(words) // width
        s.pal = [[words[r * width + c] >> 12 for c in range(width)] for r in range(height)]
        s.px = [[0] * (width * 8) for _ in range(height * 8)]
        for i, w in enumerate(words[:height * width]):
            t = (w & 0xFFF) - base
            if 0 <= t < s.count:
                r, c = divmod(i, width)
                for y, row in enumerate(tile_out(s.old[t])):
                    s.px[r * 8 + y][c * 8:c * 8 + 8] = row
        s.before = [row[:] for row in s.px]

    def place(self, at):
        """-> (piece, start, length)"""
        n, start, length = (*(at if isinstance(at, tuple) else (at,)), 0, None)[:3] if not isinstance(at, tuple) or len(at) < 3 else at
        return n, start, length or len(self.archive.raw(n)) - start

    def read(self, at):
        n, start, length = at
        return self.archive.raw(n)[start:start + length]

    def write(self, at, data):
        n, start, _ = at
        raw = self.archive.raw(n)
        self.archive.set(n, raw[:start] + data + raw[start + len(data):])

    def cell(self, px, r, c):
        return tile_in([px[r * 8 + y][c * 8:c * 8 + 8] for y in range(8)])

    def keep(self):
        """Back into the archive. Cells that did not change keep their tile. -> (tiles used, tiles there are)."""
        cells, words = [divmod(i, self.width) for i in range(len(self.pal) * self.width)], self.words[:]
        changed = [i for i, (r, c) in enumerate(cells) if self.cell(self.px, r, c) != self.cell(self.before, r, c)]
        kept = {(w & 0xFFF) - self.base for i, w in enumerate(words) if i not in set(changed)}
        new = list(self.old)
        have = {t: k for k, t in enumerate(new) if k in kept}
        mine = {(self.words[i] & 0xFFF) - self.base for i in changed}
        blank = {k for k, t in enumerate(self.old) if not any(t)}
        free = sorted((mine | blank | set(self.spare)) - kept - {(w & 0xFFF) - self.base for w in self.words if (w & 0xFFF) - self.base not in mine})
        for i, (r, c) in enumerate(cells):
            if i in changed:
                t = self.cell(self.px, r, c)
                if t not in have:
                    if not free:
                        sys.exit(f'picture {self.tiles_at[0][0]} of {self.archive.base:#x}: more new tiles than free ones')
                    have[t] = free.pop(0)
                    new[have[t]] = t
                words[i] = have[t] + self.base
            words[i] = words[i] & 0xFFF | self.pal[r][c] << 12
        for k in free:                                             # nothing shows them any more: blank packs best
            new[k] = bytes(32)
        self.write(self.map_at, struct.pack(f'<{len(words)}H', *words))
        for at in self.tiles_at:
            n = at[2] // 32
            self.write(at, b''.join(new[:n]))
            del new[:n]
        return self.count - len(free), self.count

    def image(self, colours=None):
        """For looking at: `colours` = 512 words of palette RAM, or grey."""
        from PIL import Image
        im = Image.new('RGB', (len(self.px[0]), len(self.px)))
        for y, row in enumerate(self.px):
            for x, c in enumerate(row):
                if colours:
                    w = colours[self.pal[y // 8][x // 8] * 16 + c if c else 0]
                    im.putpixel((x, y), ((w >> 3 & 7) * 36, (w >> 6 & 7) * 36, (w & 7) * 36))
                else:
                    im.putpixel((x, y), (c * 17,) * 3)
        return im
