"""The four screens of the awards ceremony: the harvest festival's cooking contest, art contest, dance party and combat tournament."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from gfx.archive import Archive  # noqa: E402
from gfx.lettering import clear, dots, metal, width  # noqa: E402
from gfx.screen import Screen  # noqa: E402

PLATE, EDGE = 12, 14                                   # the ground of a plate, the outline of its letters
RAMP = [3, 3, 2, 2, 1, 1, 2, 3, 3, 4, 4, 4]            # the letters shine in the middle


def heading(s):
    grain = [s.px[y][x:x + 8] for y, x in ((51, 120), (52, 120), (16, 96), (50, 120), (51, 136), (52, 144), (16, 120), (50, 144))]   # clean parchment, above and below the kanji
    for y in range(18, 51):
        for x in range(94, 227):
            s.px[y][x] = grain[y % 8][x % 8]
    metal(s, 160, 26, 'Awards Ceremony', 18, [5], 4, drop=(1, 1))


def plate(s, x, t, w):
    """A prize over the plate whose middle is x."""
    clear(s, x - w // 2, 71, w, 17, PLATE)
    left = x - width(t) // 2
    ink = {(left + a, 74 + b) for a, b in dots(t)}
    for a, b in {(a + i, b + j) for a, b in ink for i in (-1, 0, 1) for j in (-1, 0, 1)} - ink:
        s.px[b][a] = EDGE
    for a, b in ink:
        s.px[b][a] = RAMP[min(b - 74, 11)]


# The middles of the first screen are a little off so that the letters of "Prize" fall alike and share tiles
SCREENS = [(0x5B9800, 55, 74, [(54, '2nd Place'), (160, 'Champion'), (266, '3rd Place')]),
           (0x5C7000, 24, 74, [(54, 'Silver Prize'), (161, 'Gold Prize'), (266, 'Bronze Prize')]),
           (0x5CF800, 5, 74, [(56, 'Technique Prize'), (160, 'Grand Prize'), (264, 'Artistry Prize')]),
           (0x625000, 2, 90, [(96, 'Champion'), (224, 'Runner-up')])]


def apply(disc):
    for base, n, w, prizes in SCREENS:
        file = Archive(disc, base)
        s = Screen(file, tiles=n, map=n - 1)
        heading(s)
        for x, t in prizes:
            plate(s, x, t, w)
        print(f'pictures, awards at {base:#x}: %d of %d tiles; ' % s.keep() + '%d of %d bytes' % file.save(disc))
