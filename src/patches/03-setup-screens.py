"""Pictures with lettering, redrawn in English. Everything is drawn here from the game's own font (tools/gfx/lettering.py)
over the player's disc: no picture is kept in the repo.."""
import importlib.util
from pathlib import Path

from gfx.archive import Archive
from gfx.lettering import clear, text
from gfx.screen import Screen

spec = importlib.util.spec_from_file_location('names', Path(__file__).with_name('02-names.py'))
names = importlib.util.module_from_spec(spec)
spec.loader.exec_module(names)

INK, SHADE, PAPER = 14, 13, 8                      # the certificate: letters, their shadow, ground


def label(s, x, y, t, **k):
    text(s, x, y, t, INK, shadow=SHADE, **k)


def name(file, n, title):
    s = Screen(file, n, width=32, map=n - 1)
    clear(s, 0, 0, 256, 120, PAPER)
    label(s, 128, 3, title, align='centre')
    for i, ch in enumerate(names.CELLS):
        if ch != ' ':
            c, r = divmod(i, 5) if i < 55 else (6 + i - 55, 5)
            label(s, 7 + 24 * c, 27 + 16 * r, ch, align='centre')
    label(s, 32, 107, 'Done', align='centre')
    label(s, 110, 107, 'Back', align='centre')
    return s.keep()


def birthday(file, n, title):
    s = Screen(file, n, width=26, map=n - 1)
    clear(s, 86, 0, 52, 14, PAPER)                 # month / day: the game puts the numbers left of the old 月 and 日
    label(s, 92, 2, '/')
    clear(s, 0, 15, 208, 16, PAPER)
    label(s, 104, 18, title, align='centre')
    clear(s, 192, 32, 16, 16, PAPER)
    return s.keep()


def age(file, n):
    s = Screen(file, n, width=20, map=n - 1)
    clear(s, 0, 0, 160, 31, PAPER)
    label(s, 80, 18, 'Your age', align='centre')
    return s.keep()


def blood(file, n):
    s = Screen(file, n, width=30, map=n - 1)
    clear(s, 0, 0, 240, 31, PAPER)
    label(s, 120, 18, "Your daughter's blood type", align='centre')
    return s.keep()


def apply(disc):
    file = Archive(disc, 0x6A5000)
    report(disc, file, 'setup', {'your name': name(file, 5, 'Your family name'), 'her name': name(file, 8, "Your daughter's name"),
                                 'her birthday': birthday(file, 11, "Your daughter's birthday"), 'your age': age(file, 14),
                                 'your birthday': birthday(file, 17, 'Your birthday'), 'blood type': blood(file, 20)})


def report(disc, file, what, pictures):
    size, room = file.save(disc)
    print(f'pictures, {what}: {size} of {room} bytes; ' + ', '.join(f'{n} {used} of {there} tiles' for n, (used, there) in pictures.items()))
