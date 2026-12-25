"""Read the built disc back from the file and compare it with what the build meant: every English line is there and ends where
the Japanese ended, every other run is untouched unless a patch claims it, no byte changed that no step claims, no byte was written by two steps, every
sector's checksum is right. Also writes build/strings.json, which names the strings seen in play."""
import bisect
import json

import game
from rom.disc import Disc, changes
from text import insert, pairs


def body(data):
    """A string without the end code and the padding before it."""
    return data.rstrip(b'\0').rstrip(bytes([0x20, game.PAD]))


def check(disc, written, report, names_to):
    for off, first, second in disc.overlaps():
        report.fail('bytes', f'{off:#x}', f'written by {first} and again by {second}')
    built, bad = changes(disc.path)
    for sec in bad:
        report.fail('bytes', f'sector {sec}', 'wrong EDC/ECC or header')
    spans = []
    for a, b, _ in sorted(disc.claims):
        if spans and a <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    for off, n in built:
        i = bisect.bisect_right(spans, [off, 1 << 40]) - 1
        if i < 0 or off + n > spans[i][1]:
            report.fail('bytes', f'{off:#x}', f'{n} bytes changed and no step claims them')
    patched = sorted((a, b) for a, b, who in disc.claims if who != 'script')
    ours = lambda off, n: any(a < off + n and off < b for a, b in patched)
    back, names, english = Disc(disc.path), {}, set()
    codes, lines = pairs.read(back), sorted(written)
    for key, e in insert.dump().items():
        off, old = int(key, 16), insert.run_bytes(e)
        got, want = back.read(off, len(old)), written.get(off, old)
        if off not in written:                                                # a line of game.EXTRA inside a run of the dump: the run is as before round it
            want = bytearray(old)
            for at in lines[bisect.bisect_left(lines, off):bisect.bisect_left(lines, off + len(old))]:
                want[at - off:at - off + len(written[at])] = written[at]
            want = bytes(want)
        if got != want and off not in written and ours(off, len(old)):
            continue                                                          # a table a patch replaced
        if got != want:
            report.fail('walk', key, f'the disc holds {got[:30]!r}, the build meant {want[:30]!r}')
        elif off in written and body(got).count(0) > body(old).count(0):      # a face code may hold a 00
            report.fail('walk', key, 'an end code in the middle of the line')
        names.setdefault(body(got).hex(), key)
        if off in written:
            english.add(body(got).hex())
    names_to.write_text(json.dumps({'names': names, 'english': sorted(english), 'pairs': {c.hex(): x.hex() for c, x in codes.items()}}))
    print(f'read back: {len(names)} strings, {sum(n for _, n in built)} bytes changed in {len(built)} places')
