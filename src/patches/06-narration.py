"""The captions of the opening: six strips of 32x32 sprites, 256 x 64 px each, of which the game shows the left three quarters.
The voice stays Japanese."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from gfx.archive import Archive  # noqa: E402
from gfx.lettering import FONT  # noqa: E402
from gfx.screen import cell_in, packed  # noqa: E402

SHADES = [0, 1, 3, 15, 15]                             # from clear to ink; a fourth shade would not fit the file
MIDDLE, TOP, PITCH, SIZE, ROOM = 89, 5, 15, 14, 178

LINES = {5: ['Upon the earth', 'there stood a city.'],
         6: ['Its king gloried in', 'his might, its people', 'in their riches.'],
         7: ['The great scorned Heaven.', 'The humble drowned in wine', 'and lust, and did not toil.'],
         8: ['Enraged, the Lord of Heaven', 'issued his decree and', 'called up the Demon King.'],
         9: ['The Demon King was lord', 'of the world below.'],
         10: ["With Heaven's mandate,", 'he set out to smite', 'the earth.']}


def strip(lines):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(str(FONT.with_name('CrimsonPro-Bold.ttf')), SIZE * 4)
    im = Image.new('L', (256, 64))
    for i, t in enumerate(lines):
        w = round(font.getlength(t) / 4)
        if w > ROOM:
            sys.exit(f'narration: {t!r} is {w} px, the room is {ROOM}')
        big = Image.new('L', (256 * 4, 20 * 4))
        ImageDraw.Draw(big).text(((MIDDLE - w // 2) * 4, 14 * 4), t, 255, font, anchor='ls')
        top = TOP + PITCH * i + (PITCH // 2 if len(lines) == 2 else 0)
        small = big.resize((256, 20), Image.Resampling.BOX)
        im.paste(small, (0, top - 3), small)
    return [[SHADES[min(4, im.getpixel((x, y)) * 5 // 230)] for x in range(256)] for y in range(64)]


def cells(px):
    out = [b''] * 64
    for k in range(8):
        for c in range(8):
            x, y = 32 * k + c % 2 * 16, c // 2 * 16
            out[k % 4 * 16 + k // 4 * 8 + c] = cell_in([row[x:x + 16] for row in px[y:y + 16]])
    return b''.join(out)


def apply(disc):
    file = Archive(disc, 0x6B1800)
    new = {n: cells(strip(lines)) for n, lines in LINES.items()}
    with ProcessPoolExecutor(4) as pool:               # packing is slow: fill the cache side by side
        list(pool.map(packed, new.values()))
    for n, raw in new.items():
        file.set(n, raw)
    print('pictures, narration: %d strips; ' % len(LINES) + '%d of %d bytes' % file.save(disc))
