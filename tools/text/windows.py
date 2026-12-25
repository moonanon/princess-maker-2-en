"""Which window each line is printed in, read from the game's own code: every screen is followed instruction by instruction, with the
window that is open at each point, through branches, calls and jumps, up to each print. Nothing is run and nothing is guessed: where the
code does not say which window is open, the line stays unknown. A second place that prints the line and is not followed (a list that
scrolls) is missed: compare with play.

    python3 -I tools/text/windows.py            # what it finds, and how it agrees with the windows seen in play (windows-seen.json)
    python3 -I tools/text/windows.py --write    # src/text/windows-code.json, read by limits.py

What belongs to the game is in tools/game.py: SCREEN_CODE (the pieces of code: disc offset, CPU address, length), and FLOW, the
addresses of the routines that open a window, print a line, and hold the table of windows."""
import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402

SEVEN = {0x73, 0xC3, 0xD3, 0xE3, 0xF3}                       # block copies
BRANCH = {0x10, 0x30, 0x50, 0x70, 0x90, 0xB0, 0xD0, 0xF0}
BAD = {0x5C, 0xDC, 0xFC, 0x33, 0x63, 0xE2, 0x00}             # no instruction, or brk: we have lost the way
STEPS = 400000
COMPUTED = bytes.fromhex('0a0a0a186d4854')                   # behind "sta $5448" (the number of the open window): its address is worked out in place
NAMED = 0x3897                                               # where code 1C finds the address of its text
SAVED = bytes.fromhex('ad485448')                            # a routine that keeps that number first and gives the window back at its end


def length(op):
    lo = op & 15
    if op in SEVEN:
        return 7
    if op in (0x93, 0xB3):
        return 4
    if op in (0x20, 0x83, 0xA3) or lo in (0xC, 0xD, 0xE, 0xF) or lo == 9 and op & 16:
        return 3
    if op in (0x02, 0x22, 0x42, 0x62, 0x82, 0xC2, 0x40, 0x60, 0x54, 0xD4, 0xF4) or lo in (8, 0xA, 0xB):
        return 1
    return 2


class Code:
    """One piece of code as it stands in memory, followed from its entries."""

    def __init__(self, data, disc, cpu, flow, resident, strings):
        self.d, self.disc, self.cpu, self.f, self.resident, self.strings = data, disc, cpu, flow, resident, strings
        self.prints = collections.defaultdict(set)           # (low, high) of the string pointer -> windows
        self.stores = collections.defaultdict(set)           # variable -> {(pc, constant put there)}
        self.ends = set()                                    # where the next routine may begin
        self.done, self.callers, self.exits = set(), collections.defaultdict(set), collections.defaultdict(set)
        self.todo, self.steps, self.pcs = [], 0, set()
        self.targets = set()                                 # what looks like the address of a call, whether it is code or not
        self.unknown = set()
        self.names = collections.defaultdict(set)            # print -> variables with the address of a text for code 1C
        self.inner, self.data = set(), {cpu + k for k in range(self.header())} | set(flow.get('data', ()))      # the insides of instructions; bytes that are no code

    def header(self):
        """How many bytes the list of entry addresses takes that most pieces begin with."""
        k, first = 0, self.cpu + 64
        while self.cpu + k < first and (to := self.word(self.cpu + k)) is not None and self.inside(to):
            first, k = min(first, to), k + 2
        return k if self.cpu + k == first else 0

    def byte(self, at):
        i = at - self.cpu
        return self.d[i] if 0 <= i < len(self.d) else None

    def word(self, at):
        a, b = self.byte(at), self.byte(at + 1)
        return None if a is None or b is None else a | b << 8

    def bytes(self, at, n):
        return bytes(self.byte(at + k) or 0 for k in range(n))

    def inside(self, at):
        return self.cpu <= at < self.cpu + len(self.d)

    def window(self, at):
        """(text width, text height, inset) of the descriptor at a CPU address."""
        raw = bytes(self.byte(at + k) or 0 for k in range(9)) if self.inside(at) else self.resident(at, 9)
        if not raw or not 0 < raw[2] <= 40 or not 0 < raw[3] <= 28:
            return None
        cut = 16 if raw[8] == 1 else 0
        return raw[2] * 8 - cut, raw[3] * 8 - cut

    def start(self, pc, *given):
        """Follow a routine called with this window open and these A, X and string pointer (each set once)."""
        given += (None,) * (5 - len(given))
        self.push(pc, (pc, given), *given, None, None)

    def texts(self, lo, hi):
        """The strings a pointer can name: one, those of a table read with an index, or those a variable is given."""
        if isinstance(lo, int) and isinstance(hi, int):
            return [lo | hi << 8]
        out = []
        if not isinstance(lo, tuple) or not isinstance(hi, tuple) or lo[0] != hi[0]:
            return out
        if lo[0] == 'var':                                   # a variable that was given a string's address somewhere
            pairs = [(v, w) for at, v in self.stores[lo[1]] for to, w in self.stores[hi[1]] if 0 < to - at <= 8]
            return [t for v, w in pairs if hi[1] == lo[1] + 1 and (isinstance(v, int) or v[0] == 'table')
                    for t in self.texts(v, w)]
        if lo[0] == 'table':
            step, k, miss = 2 if hi[1] - lo[1] == 1 else 1, 0, 0
            while miss < 3 and (a := self.byte(lo[1] + k)) is not None and (b := self.byte(hi[1] + k)) is not None:
                if self.disc + (a | b << 8) - self.cpu in self.strings:
                    self.data |= {lo[1] + k, hi[1] + k}
                    out.append(a | b << 8)
                    miss = 0
                else:
                    miss += 1                                # an entry with no text, or the end of the table
                k += step
        return out

    def push(self, pc, call, *state):
        key = (pc, call, state)
        if key not in self.done and self.inside(pc):
            self.done.add(key)
            self.pcs.add(pc)
            self.todo.append(key)

    def run(self):
        while self.todo and self.steps < STEPS:
            self.steps += 1
            self.step(*self.todo.pop())

    def step(self, pc, call, state):
        win, a, x, lo, hi, dlo, dhi = state                  # window; A and X if constant; string pointer; window pointer
        op = self.byte(pc)
        if op in BAD:
            return
        n = length(op)
        nxt, f = pc + n, self.f
        self.inner |= set(range(pc + 1, nxt))
        arg = self.byte(pc + 1) if n > 1 else 0
        absolute = self.word(pc + 1) if n == 3 else None
        if arg is None or n == 3 and absolute is None:
            return
        go = lambda to, **k: self.push(to, call, *({'win': win, 'a': a, 'x': x, 'lo': lo, 'hi': hi, 'dlo': dlo, 'dhi': dhi} | k).values())
        rel = lambda b, frm: frm + (b - 256 if b > 127 else b)
        if op in (0x20, 0x4C, 0x44):
            to = rel(arg, nxt) if op == 0x44 else absolute
            opens, known = to in f['open'], any(to in f[k] for k in ('open', 'raw', 'print', 'fixed', 'load') if k in f)
            if to in f.get('fixed', {}):
                win = f['fixed'][to]
            elif opens or to in f['raw']:
                win = (self.window(f['table'] + 9 * a) if isinstance(a, int) and a < f['windows'] else None) if opens else \
                    self.window(dlo | dhi << 8) if isinstance(dlo, int) and isinstance(dhi, int) else None
                if not win:
                    self.unknown.add(pc)
                win = win or 'lost'
            elif to in f['print']:
                self.prints[lo, hi].add((pc, win))
                for var in self.names.get(pc, ()):           # the text that code 1C puts into this line
                    self.prints[('var', var), ('var', var + 1)].add((pc, win))
            if to in f.get('load', ()) and op == 0x4C and isinstance(dlo, int) and isinstance(dhi, int):
                self.data |= set(range(dlo | dhi << 8, (dlo | dhi << 8) + 4))        # which sectors to read: code goes on behind it
                self.ends.add((dlo | dhi << 8) + 4)
            if self.inside(to) and not known:
                if op == 0x4C:
                    return go(to)
                given = (win, a, x, lo, hi)
                callee = (to, given)
                saved = self.bytes(to, 4) == SAVED
                if not saved:
                    self.callers[callee].add((nxt, call))
                self.start(to, *given)
                if saved:
                    return go(nxt, a=None, x=None, lo=None, hi=None, dlo=None, dhi=None)
                for w, *text in list(self.exits[callee]):
                    self.push(nxt, call, w, None, None, *text, None, None)
                return
            if op == 0x4C:
                self.ends.add(nxt)
                return self.leave(call, win, None, None)
            kept = {} if to in f.get('fixed', ()) else {'lo': None, 'hi': None}
            return go(nxt, win=win, a=None, x=None, dlo=None, dhi=None, **kept)
        if op in (0x60, 0x40, 0x80):
            self.ends.add(nxt)
        if op == 0x60:
            return self.leave(call, win, lo, hi)
        if op == 0x40:
            return
        if op == 0x80:
            return go(rel(arg, nxt))
        if op in BRANCH:
            go(rel(arg, nxt))
            return go(nxt)
        if op & 15 == 15:                                    # bbr, bbs
            go(rel(self.byte(pc + 2), nxt))
            return go(nxt)
        if op == 0x7C:                                       # a table of routines
            k = absolute
            while (to := self.word(k)) is not None and self.inside(to) and k < absolute + 128:
                go(to, a=None, x=None)
                k += 2
            return
        if op == 0x6C:
            return
        zp = {0x0E: 'lo', 0x0F: 'hi', 0xF8: 'dlo', 0xF9: 'dhi'}
        if op == 0xA9:
            return go(nxt, a=arg)
        if op == 0x62:
            return go(nxt, a=0)
        if op == 0xA2:
            return go(nxt, x=arg)
        if op == 0x82:
            return go(nxt, x=0)
        if op in (0xBD, 0xB9):                               # lda table,x
            self.data.add(absolute)
            return go(nxt, a=('table', absolute))
        if op == 0xAD:
            return go(nxt, a=('var', absolute))
        if op == 0x8D and self.bytes(nxt, 7) == COMPUTED and isinstance(a, int):     # up to the "sta $F9" that ends the sum
            at = f['table'] + 9 * a
            for end in range(nxt, nxt + 32):
                if self.bytes(end, 2) == b'\x85\xf9':
                    return go(end + 2, a=None, dlo=at & 255, dhi=at >> 8)
        if op in (0x8D, 0x9C) and (op == 0x9C or a is not None):
            self.stores[absolute].add((pc, a if op == 0x8D else 0))
        if op in (0x85, 0x64, 0x86) and arg in zp:
            return go(nxt, **{zp[arg]: {0x85: a, 0x64: 0, 0x86: x}[op]})
        if op in (0x84, 0xE6, 0xC6, 0x06, 0x26, 0x46, 0x66) and arg in zp:
            return go(nxt, **{zp[arg]: None})
        if op == 0x73 and self.word(pc + 3) == NAMED:
            back = next((at for at in range(nxt, nxt + 24) if self.byte(at) == 0x20 and self.word(at + 1) in f['print']), None)
            self.names[back].add(self.word(pc + 1))
        if op == 0x73 and self.word(pc + 3) in (0x20F8, 0x200E):          # tii into a pointer
            names, src = ('dlo', 'dhi') if self.word(pc + 3) == 0x20F8 else ('lo', 'hi'), self.word(pc + 1)
            return go(nxt, **{names[0]: ('var', src), names[1]: ('var', src + 1)})
        if op in (0xAA, 0x8A, 0x22):
            return go(nxt, **{'x': a} if op == 0xAA else {'a': x} if op == 0x8A else {'a': None})
        if op & 3 == 1 and op & 0xE0 not in (0x80, 0xC0) or op & 0x1F == 0x12 and op not in (0x92, 0xD2) \
                or op in (0x68, 0x98, 0x0A, 0x2A, 0x4A, 0x6A, 0x1A, 0x3A, 0x43, 0x42):
            a = None
        if op in (0xA6, 0xB6, 0xAE, 0xBE, 0xFA, 0xE8, 0xCA, 0xBA, 0x02):
            x = None
        go(nxt, a=a, x=x)

    def leave(self, call, win, lo, hi):
        if (win, lo, hi) not in self.exits[call]:
            self.exits[call].add((win, lo, hi))
            for back, outer in list(self.callers[call]):
                self.push(back, outer, win, None, None, lo, hi, None, None)


def follow(c, roots):
    """Follow a piece of code from its entries, then from `roots` that nothing has reached. -> the roots that were needed"""
    used = []
    for k in range(0, c.header(), 2):                        # it begins with the addresses of its entries, or with code
        c.start(c.word(c.cpu + k), None)
    if not c.header():
        c.start(c.cpu, None)
    for pc, number in c.f.get('entered', {}).items():        # called from another piece, with a window open
        c.start(pc, c.window(c.f['table'] + 9 * number))
    c.run()
    tried = set()
    # What follows the code already read comes first, the starts of sectors last: they fall anywhere, and show only what nothing else does
    sectors = set(range(c.cpu, c.cpu + len(c.d), 0x800))
    while new := next((new for of in ([roots] if roots else [c.ends, c.targets, sectors]) if (new := of - c.pcs - tried)), None):
        for lo, hi in list(c.prints):
            c.texts(lo, hi)                                  # notes which bytes are tables of strings
        for pc in sorted(new):
            if pc not in c.pcs and pc not in c.inner and pc not in c.data and c.disc + pc - c.cpu not in c.strings:
                used.append(pc)
                c.start(pc, None)
                c.run()
            tried.add(pc)
    return used


def trace(data, disc, cpu, flow, resident, strings):
    """{disc offset of a string: {window, or None where the code does not say}}"""
    make = lambda: Code(data, disc, cpu, flow, resident, strings)
    # Routines nobody was seen to call (through pointers, or from another piece of code) are followed on their own, with the window
    # unknown until they open one. They begin where something calls, behind the end of another, or at the start of a sector. Some turn
    # out to be called by others of them: the second time only those with no caller are taken, so each window comes from a real call.
    c = make()
    c.targets = {to for i in range(len(data) - 3) if data[i] == 0x20 and c.inside(to := data[i + 1] | data[i + 2] << 8)}
    used, called = follow(c, None), {to for (to, _), back in c.callers.items() if back}
    if roots := set(used) - called:
        c = make()
        follow(c, roots)
        c.ends = roots | set(used)                           # a ring of routines that only call each other: from any of them
        follow(c, None)
    if '--why' in sys.argv:                                  # where a window is opened that cannot be told
        print(f'{disc:X}', sorted(map(hex, c.unknown)))
    if c.steps >= STEPS:
        print(f'  {disc:X}: gave up after {STEPS} steps')
    # A print that a real call reaches with a window open is reached with none only from bytes that were tried as a routine and are not one
    out, known = collections.defaultdict(set), {pc for wins in c.prints.values() for pc, win in wins if isinstance(win, tuple)}
    for (lo, hi), wins in c.prints.items():
        for p in c.texts(lo, hi):
            if c.inside(p):
                out[disc + p - cpu] |= {win for pc, win in wins if win or pc not in known}
    return dict(out)


def one(job):
    data, disc, cpu, flow, fixed, strings = job
    return trace(data, disc, cpu, flow, lambda a, n: next((d[a - at:a - at + n] for at, d in fixed if at <= a < at + len(d)), None), strings)


def find(read, entries):
    """-> {offset: [(width, rows)]} of the lines whose every print has a known window; {offset: windows, None among them} of the others."""
    jobs, begins = [], {a: a for a in entries}               # where a string begins -> its entry
    for a in entries:                                        # the dump may take the last bytes of a table of addresses for text
        raw = read(a, 6)
        k = next((k for k in range(1, 5) if raw[k:k + 2] == b'\x81\x75' or raw[k] == 8), 0)
        if k and 0 not in raw[:k] and raw[0] != 8 and raw[:2] != b'\x81\x75':
            begins.setdefault(a + k, a)
    for disc, cpu, size, flow in game.screen_code(read):
        flow = {**game.FLOW, **flow}
        near = {a for a in begins if disc <= a < disc + size}
        flow = {**flow, **game.piece_flow(read, disc, cpu, size)}
        jobs.append((read(disc, size), disc, cpu, flow, game.resident(read, flow), near))
    found, vague = collections.defaultdict(set), {}
    with ProcessPoolExecutor(4) as pool:
        for part in pool.map(one, jobs, chunksize=4):
            for at, wins in part.items():
                if at in begins:
                    found[begins[at]] |= wins
    for at, wins in list(found.items()):
        if not all(isinstance(w, tuple) for w in wins) or max(wins)[0] >= 320 and not game.dialogue(entries[at]['jp']):   # the whole screen: no limit
            vague[at] = found.pop(at)
    return {at: sorted((w, h // game.LINE) for w, h in wins) for at, wins in found.items()}, vague


def main():
    from rom.disc import Disc
    from text import insert, limits
    entries = {int(k, 16): e for k, e in insert.dump().items() if insert.is_text(e)}
    sure, vague = find(Disc.original().read, entries)
    print(f'{len(entries)} copies of lines: {len(sure)} with a window read from the code, {len(vague)} printed in a window it does not name')
    lines = {entries[a]['jp'] for a in sure}
    print(f'{len(lines)} different lines of {len({e["jp"] for e in entries.values()})}')
    seen, by_jp, good, bad = json.loads(limits.SEEN.read_text()), collections.defaultdict(set), 0, []
    for a, wins in [*sure.items(), *game.boxes(Disc.original().read, entries).items()]:
        if a in entries:
            by_jp[entries[a]['jp']] |= set(wins)
    for jp, wins in seen.items():
        wins = {tuple(w) for w in wins if w[0]}
        if jp in by_jp and wins:
            if {w for w, _ in wins} <= {w for w, _ in by_jp[jp]}:        # a menu gives the width of one item, play the whole frame
                good += 1
            else:
                bad.append((jp, wins, by_jp[jp]))
    print(f'seen in play too: {good} agree, {len(bad)} do not')
    for jp, was, code in bad[:40]:
        print('  ', jp[:40], 'play', sorted(was), 'code', sorted(code))
    if '--write' in sys.argv:
        limits.CODE.write_text(json.dumps({f'{a:08X}': w for a, w in sorted(sure.items())}, indent=0) + '\n')


if __name__ == '__main__':
    main()
