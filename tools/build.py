#!/usr/bin/python3 -I
"""Build the English disc into build/disc (for your own use).

    python3 -I tools/build.py                    # any fault the checks find stops the build and leaves no disc
    python3 -I tools/build.py --check            # the same checks in memory: writes no disc, reads none back
    python3 -I tools/build.py --stress           # a test disc in build/stress: every line at full length
    python3 -I tools/build.py --accept REASON    # write today's faults and counts down as known (src/text/known-problems.json)

src/patches/NN-*.py run in order (each has apply(disc)), then the script goes in (tools/text/insert.py) and the finished disc is
read back (tools/text/walk.py). Needs ca65/ld65 (cc65) and Pillow, and the dump (tools/text/dump_script.py)."""
import argparse
import hashlib
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import game  # noqa: E402
from rom.disc import Disc  # noqa: E402
from text import checks, insert, stress, walk  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--stress', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--accept', metavar='REASON')
    a = ap.parse_args()
    if not insert.DUMP.exists():
        sys.exit('no dump yet: run python3 -I tools/text/dump_script.py')
    if a.stress:
        game.OUT = game.REPO / 'build/stress'
        game.STORE = [game.STORE[0], *reversed(game.STORE[1:])]          # the far end of the store is used too
    lock = game.REPO / 'build/building'
    lock.parent.mkdir(exist_ok=True)
    if a.check:
        sys.exit(not build(a)[0])
    lock.touch()
    try:
        ok, path = build(a)
        if not ok:
            path.unlink()
            sys.exit(1)
        with open(path, 'rb') as f:
            print(f'{path.parent.relative_to(game.REPO)}/{game.CUE.name}  Track 02 md5 {hashlib.file_digest(f, "md5").hexdigest()}')
    finally:
        lock.unlink(missing_ok=True)


def build(a):
    report, disc = checks.Report(), Disc.in_memory() if a.check else Disc.prepare()
    for p in sorted((game.REPO / 'src/patches').glob('[0-9][0-9]-*.py')):
        spec = importlib.util.spec_from_file_location(p.stem.replace('-', '_'), p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        disc.step(p.stem)
        mod.apply(disc)
    disc.step('script')
    written = insert.insert(disc, report, game.widths(disc.read), stress.script() if a.stress else None)
    if a.check:
        for off, first, second in disc.overlaps():
            report.fail('bytes', f'{off:#x}', f'written by {first} and again by {second}')
    else:
        print(f'{disc.close()} sectors changed')
        walk.check(disc, written, report, game.OUT / 'strings.json')
    if a.accept:
        report.accept(a.accept)
    return report.finish(stop=not a.stress), disc.path


if __name__ == '__main__':
    main()
