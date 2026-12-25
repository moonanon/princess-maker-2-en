"""Variable-width Latin text (the single-byte glyph path of the text library and the kernel's centring).

1. The 8x12 table at CPU $77BB (disc 0x74FBB), indexed by (char - $20), becomes the English font
   (src/font/en-vwf.png, rows 3-14 of each 8x16 cell, ASCII $20-$7A), plus a width per glyph.
2. src/patches/vwf.s: `draw` (advance = glyph width) replaces the `jmp $7210` that ends the mode-1 glyph fetch; `mwidth`
   makes the kernel's centring loop add up real widths; `hook` prints the codes for stored text and full-width letters; `word` moves
   a word that does not fit to the next row, and `check` is what is left of the engine's own break in the middle of a word.
Needs ca65/ld65 (cc65).
"""
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

import game
from text import pairs

HERE = Path(__file__).resolve().parent
FONT = HERE.parent / 'font' / 'en-vwf.png'
FONT_JSON = HERE.parent / 'font' / 'en-vwf.json'


def lib(cpu):            # CPU $6000-$7FFF is bank $86 (text library), loaded from disc 0x73800
    return 0x73800 + (cpu - 0x6000)


def kern(cpu):           # CPU $3000-$3FFF is the kernel, loaded from disc 0x72800
    return 0x72800 + (cpu - 0x3000)


def low(cpu):            # CPU $4000-$5FFF is bank $80, always mapped, loaded from disc 0x77300
    return 0x77300 + (cpu - 0x4000)


TABLE, LETTERS = 0x77BB, 91       # glyphs of 20-7A, 12 rows each; code in the room of 7B-7F
JMP_DRAW = 0x7190                 # jmp $7210 at the end of the mode-1 glyph fetch
# The loop's choice of font for a character in A, carry set for two bytes, X the font in use. The fight panel prints in font 0, 8x8, which
# has only 20-3E: the original's kana went to the 12x12 font by themselves, and now a letter goes to the 8x12 one. Font 0 keeps its digits.
# bcc one / cpx #2 / bcs out / ldx #2 / bra set / one: cmp #$3F / bcs + / cpx #2 / bcc out / + ldx #1 / set: jsr $37EB / out:
CHOICE = 0x3450
CHOICE_OLD, CHOICE_NEW = bytes.fromhex('28900be002b005a20220eb378009e0029005a20120eb37'), bytes.fromhex('9008e002b011a202800ac93fb004e0029005a20120eb37')
BOLD = 0x6FE3                     # the second strike of style 1: letters this thin run together
SHADOW = 0x7018                   # style 2 draws the shadow 1, 2 and 3 px to the right, for the wide kana; 1 px is enough for a letter
PHP = 0x343D                      # its php, the pair of the plp above: nothing between them changes the carry
CENTRE = 0x383D                   # the centring routine's counting loop and multiply, 28 bytes up to $3858
CENTRE_OLD = bytes.fromhex('82b20ef00d2012370820ca3728b0f2e880ef86f8ad953885fa20bde0')
PAD_LEN = 0x36F2 + game.PAD       # length of the padding code in the table of the skip routine: 0, which never ends
ROW = 0x38A9                      # height of a row in the Latin font, 15: the scroll moves 16 px and every window is a multiple of 16 high
# segment: (CPU address, bytes free, CPU address -> disc)
SEGMENTS = {'FETCH': (0x7137, 65, lib), 'LIBC': (0x7BFF, 60, lib), 'LIBA': (0x7C3B, 160, lib),
            'KERNA': (0x3712, 184, kern), 'KERNC': (0x37FB, 60, kern), 'KERND': (0x348B, 31, kern),
            'KERNE': (0x3591, 30, kern), 'KERNF': (0x35FB, 31, kern), 'HUD': (0x4E28, 24, low), 'BANK80': (0x4E40, 180, low)}


def glyphs():
    """(12-row table, widths) from the font: width = right-most ink column + 1 + 1 px gap (space 4)."""
    im = Image.open(FONT).convert('L')
    table, widths = bytearray(), []
    for i in range(LETTERS):
        cx, cy = (i % 16) * 8, (i // 16) * 16
        right = -1
        for y in range(3, 15):
            row = 0
            for x in range(8):
                if im.getpixel((cx + x, cy + y)) == 0:
                    row |= 0x80 >> x
                    right = max(right, x)
            table.append(row)
        widths.append(4 if right < 0 else right + 2)
    declared = json.loads(FONT_JSON.read_text())['widths']
    for i, w in enumerate(widths):
        ch = chr(0x20 + i)
        if ch in declared and declared[ch] != w:
            widths[i] = declared[ch]
    return bytes(table), bytes(widths)


def assemble():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / 'link.cfg').write_text(
            'MEMORY {\n' + ''.join(f'  {n}: start = ${at:04X}, size = {size}, file = "{n}.bin";\n' for n, (at, size, _) in SEGMENTS.items())
            + '}\nSEGMENTS {\n' + ''.join(f'  {n}: load = {n};\n' for n in SEGMENTS)
            + f'}}\nSYMBOLS {{ PAIRS: type = export, addrsize = zp, value = {game.PAIRS};\n'
            + ''.join(f'{n}: type = export, addrsize = zp, value = {v};\n' for n, v in pairs.symbols().items()) + '}\n')
        subprocess.run(['ca65', '-o', str(t / 'vwf.o'), str(HERE / 'vwf.s')], check=True)
        subprocess.run(['ld65', '-C', str(t / 'link.cfg'), '-Ln', str(t / 'sym.txt'), str(t / 'vwf.o')], check=True, cwd=t)
        syms = {ln.split()[2].lstrip('.'): int(ln.split()[1], 16) for ln in (t / 'sym.txt').read_text().splitlines()}
        return {n: bytearray((t / f'{n}.bin').read_bytes()) for n in SEGMENTS}, syms


def apply(disc):
    table, wtab = glyphs()
    parts, sym = assemble()
    assert f"skip={sym['piece']:04x}" in game.TEXT_HOOK, 'the skip address in game.TEXT_HOOK is out of date'
    parts['LIBA'][:LETTERS] = wtab
    disc.patch(lib(TABLE), table)
    for name, code in parts.items():
        at, _, where = SEGMENTS[name]
        disc.patch(where(at), bytes(code))
    jump = lambda op, name: bytes([op, sym[name] & 255, sym[name] >> 8])
    disc.patch(lib(JMP_DRAW), jump(0x4C, 'draw'), expect=bytes.fromhex('4c1072'))
    disc.patch(kern(0x343A), jump(0x20, 'hook'), expect=bytes.fromhex('20d837'))
    disc.patch(lib(BOLD), b'\x60', expect=b'\x20')
    disc.patch(lib(SHADOW), b'\xEA' * 6, expect=bytes.fromhex('20aa7020aa70'))
    disc.patch(kern(CHOICE), CHOICE_NEW, expect=CHOICE_OLD)
    disc.patch(kern(PHP), b'\xEA', expect=b'\x08')
    disc.patch(kern(0x342E), jump(0x20, 'word'), expect=bytes.fromhex('8d9138'))
    disc.patch(kern(0x358E), bytes.fromhex('4c2234'), expect=bytes.fromhex('201a36'))       # after a code: the loop, which tests by itself
    disc.patch(kern(0x35E5), b'\x80\x04', expect=b'\x20\x12')                              # no half-width voicing marks: skip their test
    disc.patch(kern(0x35F8), jump(0x4C, 'check'), expect=bytes.fromhex('202337'))
    disc.patch(kern(ROW), bytes([game.LINE]), expect=b'\x0F')
    disc.patch(kern(PAD_LEN), b'\1', expect=b'\0')
    m = sym['mwidth']
    centre = bytes([0x43, 0x08, 0x48, 0xA9, 0x06, 0x20, 0x00, 0x30, 0x53, 0x08, 0x20, m & 255, m >> 8, 0x68, 0x53, 0x08])
    disc.patch(kern(CENTRE), centre.ljust(len(CENTRE_OLD), b'\xEA'), expect=CENTRE_OLD)
    print('font: ' + ', '.join(f'{n} {len(c)} of {SEGMENTS[n][1]}' for n, c in parts.items()) + ' bytes')
