"""Name entry: Latin letters in the grid, and typed letters placed by their widths, when they are typed and when one is deleted.

The overlay stands at disc 0x6A3A00 (CPU $A200). The 60 cells run down eleven columns, five to each, and five stand beside the two
words of the last row; a name keeps its two-byte
characters (82 xx), and 82 7A-7F are the marks ' - . ! ? & (src/patches/vwf.s, latin). The grid itself is a picture: 03-setup-screens.py."""
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

import game

HERE = Path(__file__).resolve().parent
ROWS = ('ABCDEFGHIJK', 'LMNOPQRSTUV', "WXYZ'-.!?& ", 'abcdefghijk', 'lmnopqrstuv')
CELLS = [ROWS[r][c] for c in range(11) for r in range(5)] + list('wxyz ')
SYMBOLS = {'TYPED': 0xB206, 'CELLS': 0xA3EF, 'WIDE': 0xA467, 'LOOP': 0xA4EA, 'KEEP': 0xA572}
CODE, ROOM = 0xA511, 0xA572 - 0xA511
MUL = 'a90e85fa20bde0'                             # slot x 14


def at(cpu):
    return 0x6A3A00 + cpu - 0xA200


def sjis(ch):
    if ch == ' ':
        return b'\0\0'
    if ch.isalpha():
        return chr(ord(ch) + 0xFEE0).encode('cp932')
    return bytes([0x82, 0x7A + "'-.!?&".index(ch)])


def assemble(source, symbols, start, room, *flags):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / 'link.cfg').write_text(f'MEMORY {{ M: start = ${start:04X}, size = {room}, file = "code.bin"; }}\nSEGMENTS {{ CODE: load = M; }}\n'
                                    'SYMBOLS { ' + ' '.join(f'{n}: type = export, value = ${v:04X};' for n, v in symbols.items()) + ' }\n')
        subprocess.run(['ca65', *flags, '-o', str(t / 'n.o'), str(HERE / source)], check=True)
        subprocess.run(['ld65', '-C', str(t / 'link.cfg'), '-Ln', str(t / 'sym'), str(t / 'n.o')], check=True, cwd=t)
        sym = {ln.split()[2].lstrip('.'): int(ln.split()[1], 16) for ln in (t / 'sym').read_text().splitlines()}
        return (t / 'code.bin').read_bytes(), sym


def apply(disc):
    wide = json.loads((game.REPO / 'src/font/en-vwf.json').read_text())['widths']
    kernel = names_of_kernel()
    code, sym = assemble('names.s', {**SYMBOLS, 'latin': kernel['latin']}, CODE, ROOM, '-DMODE1')
    jsr = lambda name: bytes([0x20, sym[name] & 255, sym[name] >> 8])
    disc.patch(at(SYMBOLS['CELLS']), b''.join(map(sjis, CELLS)), expect='アイウエオ'.encode('cp932'))
    disc.patch(at(SYMBOLS['WIDE']), bytes(wide.get(c, 0) if c != ' ' else 0 for c in CELLS), expect='パピプペポ'.encode('cp932'))
    disc.patch(at(CODE), code, expect=bytes.fromhex('c926d029'))
    disc.patch(at(0xA4B5), b'\x8a' + jsr('pos') + b'\xea' * 5, expect=bytes.fromhex('86f8' + MUL))     # draw: slot in X
    disc.patch(at(0xA389), jsr('pos') + b'\xea' * 6, expect=bytes.fromhex('85f8' + MUL))               # delete: slot in A
    disc.patch(at(0xA4A8), bytes.fromhex('a90d'), expect=bytes.fromhex('a90e'))                          # the darker green
    disc.patch(at(0xA4D9), jsr('type'), expect=bytes.fromhex('20b23e'))
    print(f'name entry: {len(code)} of {ROOM} bytes')


def names_of_kernel():
    spec = importlib.util.spec_from_file_location('vwf', HERE / '01-vwf.py')
    vwf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vwf)
    return vwf.assemble()[1]
