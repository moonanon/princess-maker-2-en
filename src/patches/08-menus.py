"""Menu frames as wide as their English.

A menu stands on the disc as x, y, width, height in tiles, four zeros, 01 (which the dump shows as the first code of the first
item), then its items one after another (game.menus). The frame takes 8 px on each side. It only grows: to the left if it stands
at the right edge of the screen, else to both sides.

The items are left-aligned, as in Princess Maker 1. Every menu asks the menu routine ($5449) to centre them; its test of that ($5654) is
made to take the other branch always, which puts them 8 px from the edge."""
import json

import game
from text import insert, wrap


def stacked(read, at):
    """[(offset, frame)] of further frames right in front of one: the same menu with other rows (the castle, by whom she may see)."""
    out = []
    while True:
        at -= 9
        f = read(at, 9)
        if f[4:] != b'\0\0\0\0\1' or not (f[0] < 64 and f[1] < 32 and 0 < f[2] < 44 and 0 < f[3] < 32):
            return out
        out.append((at, tuple(f[:4])))


def apply(disc):
    entries = insert.dump()
    en, table, wider = insert.read_script(entries)['entries'], game.widths(disc.read), 0
    for at, (x, y, w, h), items in game.menus(disc.read, {int(k, 16): e for k, e in entries.items()}):
        size = max(wrap.size(insert.raw(en.get(jp, jp).replace('{01}', '')), table)[0] for _, jp in items)
        for at, (x, y, w, h) in [(at, (x, y, w, h)), *stacked(disc.read, at)]:
            new = max(w, -(-(size + 16) // 8))
            if new > w:
                left = max(0, x - (new - w if x + w >= 36 else (new - w) // 2))
                disc.patch(at, bytes([left, y, new, h]), expect=bytes([x, y, w, h]))
                wider += 1
    disc.patch(0x77300 + 0x5654 - 0x4000, b'\x80', expect=b'\xf0')             # beq -> bra
    print(f'menus: {wider} frames made wider, items left-aligned')
