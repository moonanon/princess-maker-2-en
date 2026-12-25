"""Subtitles of the Mini Drama on the title menu: src/text/drama-en.tsv, shown by the position of CD track 21.

The game only waits for the end of the track there; drama.s takes the place of the state it asks for in that loop. The code stands in
the second half of screen $A0 from $ABB3 on ($ABB2 is a variable of the loader that fills the Arcade Card after power-on), where the original has a stray copy of the first half (up to the menu's words, which the inserter writes there too); the cues are read from empty
sectors behind the last file of Track 02 to $B000 before the track begins. The words were written down by ear."""
import collections
import subprocess
import tempfile
from pathlib import Path

import game

HERE = Path(__file__).resolve().parent
SCREEN, START, END = 0x1EA000, 0xABB3, 0xAE42
FILE, BASE = 0xFCC0000, 0xE1                       # where the cues stand; the sector the game counts from
ROOM, WIDTH, TEXT = 0x1000, 288, 111


def rows(text, widths):
    """The text on one row or on two of about the same length."""
    px = lambda s: sum(widths[ord(c) - 0x20] for c in s)
    if px(text) <= WIDTH:
        return text
    cuts = [i for i, c in enumerate(text) if c == ' ' and px(text[:i]) <= WIDTH and px(text[i + 1:]) <= WIDTH]
    if not cuts:
        raise SystemExit(f'drama: does not fit two rows of {WIDTH} px: {text}')
    at = min(cuts, key=lambda i: abs(px(text[:i]) - px(text[i + 1:])) - 40 * (text[i - 1] in '.,!?'))
    return text[:at] + '\r' + text[at + 1:]


def bcd(seconds):
    n = round(seconds * 75)
    return bytes(int(str(v), 16) for v in (n // 4500, n // 75 % 60, n % 75))


def cues(widths):
    out, last = [], 0
    for ln in (game.REPO / 'src/text/drama-en.tsv').read_text().splitlines():
        if not ln or ln[0] == '#':
            continue
        start, end, text, *_ = ln.split('\t')
        start, end = float(start), float(end)
        if not last <= start < end:
            raise SystemExit(f'drama: out of order at {start}')
        if out and start - last < 0.3:
            out.pop()                                  # the next text follows at once: no empty moment
        out += [(start, rows(text, widths)), (end, '')]
        last = end
        assert len(text) <= TEXT, text
    return out


def squeeze(texts):
    """Two bytes that stand together often become one code from 80 on. -> ([bytes], pair table)"""
    seqs, table = [bytearray(t.encode('ascii')) for t in texts], []
    while len(table) < 128:
        count = collections.Counter(p for s in seqs for p in zip(s, s[1:]))
        best = max(count, key=lambda p: (count[p], p))
        if count[best] < 4:
            break
        code = 0x80 + len(table)
        table.append(bytes(best))
        seqs = [s.replace(bytes(best), bytes([code])) for s in seqs]
    return seqs, table


def apply(disc):
    timed = cues(game.widths(disc.read))
    seqs, table = squeeze([t for _, t in timed])
    data = b''.join(table).ljust(256, b'\0') + b''.join(bcd(at) + s + b'\0' for (at, _), s in zip(timed, seqs)) + b'\xff'
    assert len(data) <= ROOM, f'drama: {len(data)} bytes of cues, room for {ROOM}'
    sectors = -(-len(data) // 2048)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / 'link.cfg').write_text(f'MEMORY {{ M: start = ${START:04X}, size = {END - START}, file = "code.bin"; }}\nSEGMENTS {{ CODE: load = M; }}\n'
                                    f'SYMBOLS {{ SECTOR: type = export, value = {FILE // 2048 - BASE}; SECTORS: type = export, value = {sectors}; }}\n')
        subprocess.run(['ca65', '-o', str(t / 'd.o'), str(HERE / 'drama.s')], check=True)
        subprocess.run(['ld65', '-C', str(t / 'link.cfg'), '-Ln', str(t / 'sym'), str(t / 'd.o')], check=True, cwd=t)
        sym = {ln.split()[2].lstrip('.'): int(ln.split()[1], 16) for ln in (t / 'sym').read_text().splitlines()}
        code = (t / 'code.bin').read_bytes()
    assert START + len(code) <= END
    where = lambda cpu: SCREEN + cpu - 0xA000
    call = lambda name: bytes([0x20, sym[name] & 255, sym[name] >> 8])
    disc.patch(where(START), code, expect=disc.read(where(START - 0x800), 16))     # the stray copy
    disc.patch(where(0xA0BC), call('begin'), expect=bytes.fromhex('20f63f'))
    disc.patch(where(0xA0C8), call('poll'), expect=bytes.fromhex('201be0'))
    disc.patch(FILE, data.ljust(sectors * 2048, b'\0'), expect=bytes(16))
    print(f'drama: {len(timed)} cues, {len(data)} of {ROOM} bytes; code {len(code)} of {END - START}')
