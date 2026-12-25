"""The weekday under the month on the date panel: 1 bit, 16x16 each, Sunday to Saturday, after the big numerals. The disc has the set
three times: in the engine, and twice in the program at 0x54A000."""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from gfx.lettering import dots, width  # noqa: E402

PLACES = [0x79817, 0x54A03A, 0x54A83A]
KANJI = '52f3b9f307e106ed579fb2e540862687'
DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']


def glyph(t):
    left = (16 - width(t, font='narrow')) // 2
    ink = {(left + x, 5 + y) for x, y in dots(t, font='narrow')}
    return b''.join(sum(1 << 15 - x for x in range(16) if (x, y) in ink).to_bytes(2, 'big') for y in range(16))


def apply(disc):
    new = b''.join(map(glyph, DAYS))
    for at in PLACES:
        if hashlib.md5(disc.read(at, len(new))).hexdigest() != KANJI:
            sys.exit(f'weekdays: not at {at:#x}')
        disc.patch(at, new)
    print('weekdays of the date panel: %d places' % len(PLACES))
