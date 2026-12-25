"""Letters of the game's own font (src/font/en-vwf.png) drawn into a Screen (tools/gfx/screen.py).

    text(s, 48, 24, 'Family name', 15, outline=0)          # left, top of the capitals; colours are those of the picture
    text(s, 160, 24, 'Family name', 14, shadow=13, bold=True, align='centre')
    text(s, 2, 28, 'Intelligence', 15, outline=0, font='narrow')    # src/font/en-narrow.txt: labels of tables only, never speech
    clear(s, 16, 20, 200, 12, 9)                           # a plain ground
"""
import json

from PIL import Image

import game

FONT = game.REPO / 'src/font/en-vwf.png'
TOP = 4                                                    # the row of a cell where capitals begin
_font, _widths = Image.open(FONT).convert('L'), json.loads(FONT.with_suffix('.json').read_text())['widths']


_narrow = {}
for _line in FONT.with_name('en-narrow.txt').read_text().splitlines():
    if len(_cells := _line.split(' ')) == 11 and len(_cells[0]) == 1:
        _narrow[_cells[0]] = {(x, y) for y, r in enumerate(_cells[1:]) for x, c in enumerate(r) if c == '#'}, len(_cells[1]) + 1


def glyph(ch, font=None):
    """-> (set of (x, y) of ink, y from the top of the capitals; advance)."""
    if font == 'narrow':
        return _narrow[ch] if ch != ' ' else (set(), 2)
    i = ord(ch) - 0x20
    x0, y0 = i % 16 * 8, i // 16 * 16
    ink = {(x, y - TOP) for y in range(16) for x in range(8) if _font.getpixel((x0 + x, y0 + y)) == 0}
    if not ink and ch != ' ':
        raise SystemExit(f'the font has no {ch!r}')
    return ink, _widths.get(ch, max((x for x, _ in ink), default=2) + 2)


def width(s, bold=False, gap=0, font=None):
    return sum(glyph(c, font)[1] + bold + gap for c in s) - 1 - gap


def dots(s, bold=False, gap=0, font=None):
    ink, pen = set(), 0
    for c in s:
        g, w = glyph(c, font)
        ink |= {(pen + x + b, y) for x, y in g for b in range(1 + bold)}
        pen += w + bold + gap
    return ink


def text(scr, x, y, s, colour, outline=None, shadow=None, bold=False, align='left', gap=0, room=None, font=None):
    w = width(s, bold, gap, font)
    if room is not None and w > room:
        raise SystemExit(f'{s!r} is {w} px, the room is {room}')
    x -= w // 2 if align == 'centre' else w if align == 'right' else 0
    ink = {(x + a, y + b) for a, b in dots(s, bold, gap, font)}

    def put(points, c):
        for a, b in points:
            if not (0 <= b < len(scr.px) and 0 <= a < len(scr.px[0])):
                raise SystemExit(f'{s!r} runs out of the picture')
            scr.px[b][a] = c
    if outline is not None:
        put({(a + i, b + j) for a, b in ink for i in (-1, 0, 1) for j in (-1, 0, 1)} - ink, outline)
    if shadow is not None:
        put({(a, b + 1) for a, b in ink} | {(a + 1, b + 1) for a, b in ink} - ink, shadow)
    put(ink, colour)
    return w


def clear(scr, x, y, w, h, colour):
    for b in range(y, y + h):
        for a in range(x, x + w):
            scr.px[b][a] = colour


def display(t, size, face='CrimsonPro-Bold.ttf', stretch=1.0):
    """Large letters for a banner, from a typeface in src/font: (set of (x, y) of ink from its top left corner, width, height)."""
    from PIL import ImageDraw, ImageFont
    font = ImageFont.truetype(str(FONT.with_name(face)), size * 4)
    x0, y0, x1, y1 = font.getbbox(t)
    im = Image.new('L', (x1 - x0, y1 - y0))
    ImageDraw.Draw(im).text((-x0, -y0), t, 255, font)
    w, h = max(1, round(im.width * stretch / 4)), max(1, round(im.height / 4))
    im = im.resize((w, h), Image.Resampling.BOX)
    return {(x, y) for y in range(h) for x in range(w) if im.getpixel((x, y)) > 110}, w, h


def erase(s, box, letters, grow=2, near=14):
    """Take letters off a painted ground: every pixel of their colours, and `grow` px round it, gets the commonest of the
    nearest ground colours."""
    x0, y0, x1, y1 = box
    ink = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if s.px[y][x] in letters}
    ink |= {(x + i, y + j) for x, y in ink for i in range(-grow, grow + 1) for j in range(-grow, grow + 1)}
    ink = {(x, y) for x, y in ink if x0 <= x < x1 and y0 <= y < y1}
    left = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if (x, y) not in ink]
    new = {}
    for x, y in ink:
        close = sorted((a - x) ** 2 + (b - y) ** 2 << 16 | s.px[b][a] for a, b in left if abs(a - x) < 24 and abs(b - y) < 24)[:near]
        c = [v & 15 for v in close]
        new[x, y] = max(set(c), key=c.count)
    for (x, y), c in new.items():
        s.px[y][x] = c


def metal(s, x, y, t, size, ramp, shadow, drop=(1, 2), **k):
    """A line of display letters centred on x with its top at y, coloured from top to bottom through `ramp`, over a shadow."""
    ink, w, h = display(t, size, **k)
    x -= w // 2
    for d in range(1, drop[1] + 1):
        for a, b in ink:
            s.px[y + b + d][x + a + min(d, drop[0])] = shadow
    for a, b in ink:
        s.px[y + b][x + a] = ramp[min(len(ramp) - 1, b * len(ramp) // h)]
    return w, h
