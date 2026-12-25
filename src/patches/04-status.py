"""The two pages of the status screen: labels of the tables in the narrow letters, over the player's disc."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from gfx.archive import Archive  # noqa: E402
from gfx.lettering import clear, text, width  # noqa: E402
from gfx.screen import Screen  # noqa: E402

INK, EDGE = 15, 14
ROW = 13                                               # px from line to line in every table

STATS = [  # left end of the column, its first line, ground, labels
    (14, 14, 11, ['Vigor', 'Might', 'Intellect', 'Grace', 'Charm', 'Morality', 'Faith', 'Sin', 'Sensitivity', 'Stress']),
    (14, 157, 11, ['Warrior Rep.', 'Magic Rep.', 'Social Rep.', 'Domestic Rep.']),
    (167, 40, 6, ['Combat', 'Attack', 'Defense', 'Sorcery', 'Mana', 'Magic Def.']),
    (167, 131, 6, ['Etiquette', 'Art', 'Speech', 'Cooking', 'Cleaning', 'Temperance'])]


def column(s, x, y, ground, line, labels):
    for i, t in enumerate(labels):
        top = y + ROW * i
        clear(s, x, top, 48, 1, line)
        clear(s, x, top + 1, 48, 12, ground)
        left = 2 if width(t, font='narrow') < 46 else 1
        text(s, x + left, top + 3, t, INK, outline=EDGE, font='narrow', room=47 - left)
    clear(s, x, y + ROW * len(labels), 48, 1, line)
    clear(s, x + 48, y, 1, ROW * len(labels), line)


def stats(s):
    for x, y, ground, labels in STATS:
        column(s, x, y, ground, 7, labels)


def profile(s):
    for i, t in enumerate(['First Name', 'Family Name', 'Blood Type', 'Age', 'Birthday', 'Star Sign', 'Patron Star']):
        clear(s, 11, 16 + ROW * i, 44, ROW - (i == 6), 11)
        text(s, 11, 18 + ROW * i, t, INK, font='narrow', room=44)
    for y, t in ((121, 'Illness'), (134, 'Delinquency'), (147, 'Popularity'), (199, 'Diet')):
        clear(s, 11, y, 26 if y == 199 else 64, 12, 11)
        text(s, 12, y + 2, t, INK, font='narrow')
    for y, t in ((93, 'Weapon'), (117, 'Armor')):
        clear(s, 148, y, 28, 14, 13)
        text(s, 149, y + 3, t, INK, font='narrow', room=28)
    column(s, 147, 147, 6, 1, ['Height', 'Weight', 'Bust', 'Waist', 'Hips'])


def apply(disc):
    for base, draw in ((0x1B1000, stats), (0x1B7000, profile)):
        file = Archive(disc, base)
        s = Screen(file, tiles=2, map=1)
        draw(s)
        print(f'pictures, {draw.__name__}: %d of %d tiles; ' % s.keep() + '%d of %d bytes' % file.save(disc))
