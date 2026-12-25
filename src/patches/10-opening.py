"""Subtitles for the voices of the opening: src/text/opening-en.tsv, shown by the position of CD track 04 and of the guardian's track
(05 to 14), and the date before the guardian's scene, whose Japanese signs were a picture.

opening.s draws the letters (Crimson Pro, as in 06-narration.py) into sprites while the track plays. Nothing can be read from the disc
then, so letters, code and captions are loaded first, into 10 KB of memory that stays empty through the whole opening.
The words were written down by ear."""
import collections
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tools'))
import game  # noqa: E402
from gfx.lettering import FONT  # noqa: E402

OVERLAY, STUB, STUB_END = 0x6AD800, 0xBEB0, 0xC000
FILE, BASE = 0xFCC1000, 0xE1                       # empty sectors behind the cues of the Mini Drama; the sector the game counts from
SIZE, BASELINE, MIDDLE, WIDEST = 14, 11, 160, 222
# WIDEST: at 320 px a line the hardware fetches 14 cells of 16 px, not 16
FIRST = 4096 // 96                                 # letters in the first file; the others stand behind the code
GUARDIANS = [12, 8, 6, 7, 5, 14, 11, 13, 9, 10]    # the game's table at $A9E6: the track of each guardian
MONTHS = 'January February March April May June July August September October November December'.split()

# What is on the screen from each second on: rows of text that fit, their y, free video memory for each row, colours (0 dark on a
# bright picture, 1 white), and whether the scene begins with loading, when no caption may stand. With a medallion on the screen only the last 16 lines are free.
Scene = collections.namedtuple('Scene', 'start ys vram colours loads')
WAR = [Scene(0, (184, 200), (0x76, 0x7A), 0, False), Scene(70.3, (184, 200), (0x54, 0x6C), 0, True), Scene(83, (208,), (0x54,), 0, False),
       Scene(125.4, (184, 200), (0x54, 0x6C), 0, True), Scene(134, (208,), (0x54,), 0, False), Scene(171, (200,), (0x54,), 1, False)]
GIRL = [Scene(0, (188, 204), (0x70, 0x74), 1, False), Scene(13.8, (208,), (0x5C,), 0, True), Scene(53.8, (208,), (0x5C,), 0, True),
        Scene(74.7, (208,), (0x5C,), 1, True)]
# Palette entries 4 to 7: outline, two steps, ink (green, red, blue: 3 bits each)
COLOURS = [(0o776, 0o554, 0o332, 0o000), (0o000, 0o222, 0o555, 0o777)]


class Letters:
    def __init__(self):
        from PIL import ImageFont
        self.font = ImageFont.truetype(str(FONT.with_name('CrimsonPro-Bold.ttf')), SIZE * 4)

    def advance(self, c):
        return round(self.font.getlength(c) / 4)

    def width(self, s):
        return sum(map(self.advance, s))

    def shape(self, c):
        """96 bytes: two planes of shades, one of letter and outline; 16 rows of 16 px each."""
        from PIL import Image, ImageDraw
        big = Image.new('L', (64, 64))
        ImageDraw.Draw(big).text((4, BASELINE * 4), c, 255, self.font, anchor='ls')
        im = big.resize((16, 16), Image.Resampling.BOX)
        ink = [[min(3, im.getpixel((x, y)) * 4 // 230) for x in range(16)] for y in range(16)]
        if any(ink[y][x] for y in range(16) for x in range(16) if y in (0, 15) or x == 15):
            sys.exit(f'opening: {c!r} touches the edge of its cell')
        near = lambda x, y: any(ink[j][i] for j in range(max(0, y - 1), min(16, y + 2)) for i in range(max(0, x - 1), min(16, x + 2)))
        plane = lambda f: b''.join(sum(f(x, y) << 15 - x for x in range(16)).to_bytes(2, 'big') for y in range(16))
        return plane(lambda x, y: ink[y][x] & 1) + plane(lambda x, y: ink[y][x] >> 1) + plane(near)


def rows(words, n, width):
    """The words on n rows, about equally long, broken after a comma where that is not much worse; None if they do not fit."""
    def cuts(words, n):
        if n == 1:
            yield [' '.join(words)]
            return
        for i in range(1, len(words) - n + 2):
            for rest in cuts(words[i:], n - 1):
                yield [' '.join(words[:i])] + rest
    fit = [r for r in cuts(words, n) if max(map(width, r)) <= WIDEST]
    return min(fit, key=lambda r: max(map(width, r)) - 50 * sum(s[-1] in ',.!?' for s in r[:-1]), default=None)


def captions(track, scenes, width):
    """[(start, end, rows, scene)] of a track: long lines follow one another where only one row is free, and none stands while a scene loads."""
    out = []
    for ln in (game.REPO / 'src/text/opening-en.tsv').read_text().splitlines():
        if not ln or ln[0] == '#' or int(ln.split('\t')[0]) != track:
            continue
        start, end, text = float(ln.split('\t')[1]), float(ln.split('\t')[2]), ln.split('\t')[3]
        for s in scenes:                               # a caption across a change of scene: the longer part of it
            if s.loads and start < s.start < end:
                start, end = (start, s.start - 0.3) if s.start - start > end - s.start else (s.start, end)
        here = min((s for i, s in enumerate(scenes) if s.start < end and (i + 1 == len(scenes) or scenes[i + 1].start > start)), key=lambda s: len(s.ys))
        words = text.replace('/', ' ').split()
        keep = text.split('/')
        if len(keep) > len(here.ys) or max(map(width, keep)) > WIDEST or len(here.ys) == 1:
            keep = next(r for n in range(1, 9) if (r := rows(words, n, width)))
        room = len(here.ys)
        parts = [keep[i:i + room] for i in range(0, len(keep), room)]
        total, at = sum(len(''.join(p)) for p in parts), start
        for p in parts:
            to = at + (end - start) * len(''.join(p)) / total
            out.append((round(at, 2), round(to, 2), p, here))
            at = to
    for a, b in zip(out, out[1:]):
        if a[1] > b[0] + 0.01:
            sys.exit(f'opening: track {track}: {a[2]} runs into {b[2]}')
    return out


def bcd(seconds):
    n = round(seconds * 75)
    return bytes(int(str(v), 16) for v in (n // 4500, n // 75 % 60, n % 75))


def entry(at, lines, scene, width):
    out = bytes([len(lines), scene.colours if scene else 0])
    for i, s in enumerate(lines):
        k = i + len(scene.ys) - len(lines)
        out += bytes([MIDDLE - width(s) // 2, scene.ys[k], scene.vram[k], (width(s) + 2 + 31) // 32]) + s.encode('ascii') + b'\0'
    if len(out) + 4 > 128:
        sys.exit(f'opening: too long: {lines}')
    return bcd(at) + bytes([len(out) + 4]) + out


def cues(track, scenes, width):
    out, shown = b'', captions(track, scenes, width)
    for i, (start, end, lines, scene) in enumerate(shown):
        out += entry(start, lines, scene, width)
        if i + 1 == len(shown) or shown[i + 1][0] - end > 0.25:      # else the next text takes its place
            out += entry(end, [], None, width)
    out += b'\xff'
    if len(out) > 2048:
        sys.exit(f'opening: track {track}: {len(out)} bytes of captions, room for 2048')
    return out.ljust(2048, b'\0')


def tables(letters, used):
    byte = lambda v: '.byte ' + ','.join(map(str, v)) + '\n'
    inside = [c in used for c in map(chr, range(32, 127))]
    place = {c: f'$8A00+{96 * i}' if i < FIRST else f'more+{96 * (i - FIRST)}' for i, c in enumerate(used)}
    s = 'pals: .word ' + ','.join(str(v) for p in COLOURS for v in p) + '\n'
    s += 'widths: ' + byte(letters.advance(chr(32 + i)) if on or i == 0 else 0 for i, on in enumerate(inside))
    for name, op in (('letlo', '<'), ('lethi', '>')):
        s += f'{name}: .byte ' + ','.join(f'{op}({place[chr(32 + i)]})' if on else '0' for i, on in enumerate(inside)) + '\n'
    s += 'months: .word ' + ','.join(f'm{i}' for i in range(12)) + '\n' + ''.join(f'm{i}: .byte "{m}",0\n' for i, m in enumerate(MONTHS))
    return s + 'more:\n' + ''.join(byte(letters.shape(c)) for c in used[FIRST:])


def apply(disc):
    letters = Letters()
    tracks = [(4, WAR)] + [(t, GIRL) for t in GUARDIANS]
    text = ''.join(''.join(p) for t, s in tracks for _, _, p, _ in captions(t, s, letters.width))
    used = sorted(set(text + ''.join(MONTHS) + '0123456789,') - {' '})
    first = b''.join(letters.shape(c) for c in used[:FIRST]).ljust(4096, b'\0')
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / 'tables.inc').write_text(tables(letters, used))
        sector = FILE // 2048 - BASE
        (t / 'link.cfg').write_text(
            f'MEMORY {{ S: start = ${STUB:04X}, size = {STUB_END - STUB}, file = "stub.bin"; M: start = $D000, size = $1000, file = "main.bin"; }}\n'
            f'SEGMENTS {{ STUB: load = S; MAIN: load = M; }}\n'
            f'SYMBOLS {{ SECTOR: type = export, value = {sector}; GUARDIAN: type = export, value = {sector + 5}; }}\n')
        subprocess.run(['ca65', '-I', str(t), '-o', str(t / 'o.o'), str(HERE / 'opening.s')], check=True)
        subprocess.run(['ld65', '-C', str(t / 'link.cfg'), '-Ln', str(t / 'sym'), str(t / 'o.o')], check=True, cwd=t)
        sym = {ln.split()[2].lstrip('.'): int(ln.split()[1], 16) for ln in (t / 'sym').read_text().splitlines()}
        stub, main = (t / 'stub.bin').read_bytes(), (t / 'main.bin').read_bytes()
    data = first + main.ljust(4096, b'\0') + b''.join(cues(t, s, letters.width) for t, s in tracks)
    where = lambda cpu: OVERLAY + cpu - 0xA000
    call = lambda name: bytes([0x20, sym[name] & 255, sym[name] >> 8])
    disc.patch(where(STUB), stub, expect=disc.read(where(STUB - 0x800), 16))      # the stray copy
    disc.patch(where(0xA976), call('begin'), expect=bytes.fromhex('2041a9'))
    disc.patch(where(0xA3FA), call('hook'), expect=bytes.fromhex('ad80a1'))
    disc.patch(where(0xA9F8), call('guard'), expect=bytes.fromhex('20a8a9'))
    for at in (0xB5AE, 0xB682):
        disc.patch(where(at), call('loop') + b'\xf0\xfb', expect=bytes.fromhex('ad46bbf0fb'))
    # the date: the picture with the Japanese signs stays black, ours comes instead of its numbers
    colours, numbers = (disc.read(where(0xB48F), 0x4B).find(bytes.fromhex(h)) + 0xB48F for h in ('7300c000282000', '2061b8'))
    disc.patch(where(colours), bytes([0xF3, sym['zero'] & 255, sym['zero'] >> 8]), expect=bytes.fromhex('7300c0'))
    disc.patch(where(numbers), call('date'), expect=bytes.fromhex('2061b8'))
    # the lower sprites of the medallions, 32 px high instead of 64: the rest was empty and used up the sprites a line can show
    for table, entries in ((0xB3E3, (3, 4, 5, 9, 10, 11, 15, 16, 17)), (0xBB16, (3, 4, 5))):
        for i in entries:
            disc.patch(where(table + 8 * i + 7), b'\x11', expect=b'\x31')
    # the girl's right-hand sprites are empty in both of her pictures: the first now shows the second's, and its memory (5C00) holds our row
    for i, old, new in ((3, 0x2E0, 0x360), (7, 0x2F0, 0x370)):
        disc.patch(where(0xBA96 + 8 * i + 4), new.to_bytes(2, 'little'), expect=old.to_bytes(2, 'little'))
    disc.patch(FILE, data, expect=bytes(16))
    print(f'opening: {len(used)} letters; code and letters {len(main)} of 4096, stub {len(stub)} of {STUB_END - STUB} bytes')


def listing():
    """python3 -I src/patches/10-opening.py: every caption as it will stand"""
    letters = Letters()
    for t, s in [(4, WAR)] + [(t, GIRL) for t in range(5, 15)]:
        for a, b, p, scene in captions(t, s, letters.width):
            print(f'{t:2} {a:7.2f} {b:7.2f}  ' + ' / '.join(p))


if __name__ == '__main__':
    listing()
