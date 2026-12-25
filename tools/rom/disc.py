"""The disc as the build sees it: the cue and tracks of roms/base in build/disc, with Track 02 patched in place.

    d = Disc.prepare()             # copy Track 02 (reflink when the filesystem can), link the audio tracks
    d.read(0x73800, 16)            # user-data offsets (2,048 bytes a sector), as in jp-script.json
    d.step('font')                 # whose the next patches are: two steps may not write the same byte
    d.patch(0x74990, b'...', expect=b'...')
    d.close()                      # EDC/ECC of every touched sector
"""
import hashlib
import os
import shutil
import subprocess
import sys

import game
from rom.sector import fix_sector

RAW, USER, HEAD = 2352, 2048, 16


class Disc:
    def __init__(self, path):
        self.path, self.f = path, open(path, 'r+b')
        self.sectors, self.claims, self.who = {}, [], 'build'

    @classmethod
    def prepare(cls):
        src = game.BASE / game.TRACK
        with open(src, 'rb') as f:
            if hashlib.file_digest(f, 'md5').hexdigest() != game.MD5:
                sys.exit(f'{src.name} is not the expected dump (md5 {game.MD5})')
        game.OUT.mkdir(parents=True, exist_ok=True)
        for p in sorted(game.BASE.iterdir()):
            dst = game.OUT / p.name
            if dst.is_symlink() or dst.exists():
                dst.unlink()
            if p.name == game.TRACK:
                subprocess.run(['cp', '--reflink=auto', str(p), str(dst)], check=True)
            elif p == game.CUE:
                shutil.copyfile(p, dst)
            else:
                os.symlink(p, dst)
        return cls(game.OUT / game.TRACK)

    @classmethod
    def in_memory(cls):
        """For build.py --check: patches stay in memory, no file is written."""
        disc = cls.original()
        disc.claims, disc.who = [], 'build'
        return disc

    @classmethod
    def original(cls):
        disc = cls.__new__(cls)
        disc.path, disc.f, disc.sectors = game.BASE / game.TRACK, open(game.BASE / game.TRACK, 'rb'), {}
        return disc

    def sector(self, n):
        if n not in self.sectors:
            self.f.seek(n * RAW)
            self.sectors[n] = bytearray(self.f.read(RAW))
        return self.sectors[n]

    def read(self, off, n):
        out = bytearray()
        while len(out) < n:
            sec, o = divmod(off + len(out), USER)
            out += self.sector(sec)[HEAD + o:HEAD + min(USER, o + n - len(out))]
        return bytes(out)

    def step(self, name):
        self.who = name

    def patch(self, off, data, expect=None):
        """Write `data` at user-data offset `off`. `expect`: the bytes that must be there now (guards a wrong offset)."""
        if expect is not None and self.read(off, len(expect)) != expect:
            sys.exit(f'patch at {off:#x}: the disc holds {self.read(off, len(expect)).hex()}, expected {expect.hex()}')
        self.claims.append((off, off + len(data), self.who))
        for i, b in enumerate(data):
            sec, o = divmod(off + i, USER)
            self.sector(sec)[HEAD + o] = b

    def overlaps(self):
        """[(offset, first writer, second writer)] of bytes written twice."""
        out, end, last = [], 0, ''
        for a, b, who in sorted(self.claims):
            if a < end:
                out.append((a, last, who))
            if b > end:
                end, last = b, who
        return out

    def close(self):
        touched = sorted({s for a, b, _ in self.claims for s in range(a // USER, (b - 1) // USER + 1)})
        for n in touched:
            s = self.sectors[n]
            fix_sector(s)
            self.f.seek(n * RAW)
            self.f.write(s)
        self.f.close()
        return len(touched)


def changes(path):
    """[(offset, length)] of user data that differs from the original track, and the sectors whose other bytes are wrong."""
    out, bad, n = [], [], 0
    block = RAW * 512
    with open(game.BASE / game.TRACK, 'rb') as fa, open(path, 'rb') as fb:
        while a := fa.read(block):
            b = fb.read(block)
            if a != b:
                for i in range(0, len(a), RAW):
                    x, y = a[i:i + RAW], b[i:i + RAW]
                    if x == y:
                        continue
                    sec, again = n + i // RAW, bytearray(y)
                    fix_sector(again)
                    if again != y or x[:HEAD] != y[:HEAD]:
                        bad.append(sec)
                    for o in range(USER):
                        if x[HEAD + o] != y[HEAD + o]:
                            at = sec * USER + o
                            if out and sum(out[-1]) == at:
                                out[-1] = (out[-1][0], out[-1][1] + 1)
                            else:
                                out.append((at, 1))
            n += len(a) // RAW
    return out, bad
