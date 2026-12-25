"""Room for the English: pieces of text kept on the Arcade Card, which a short code in the line stands for.

At power-on the game copies 2 MB of the disc into the card and reads its overlays from there; game.STORE names stretches of that
copy that are empty. Two kinds of code point into it, and src/patches/vwf.s prints both in the same way:
  A0-DB (game.PAIRS)   letters that stand together often, for long lines: English runs to about 2.1 letters for each two-byte
                       Japanese character. The build picks them from the lines that do not fit by themselves.
  F0-FC xx             a phrase of up to LONGEST bytes, whole words: a label however long in the place of one Japanese character.
                       Lead F1: printed in narrow letters (src/font/en-narrow.txt; "narrow" in script-en.json: labels and stats only).
Codes the game itself writes into a line (a setting switched on or off) are fixed in game.PINNED.
STORE begins with an index of 512 bytes for each lead byte (EF stands for the codes of one byte): two bytes a code, the place of
its text in the card's bank, halved if the store reaches into the next bank (each text then starts at an even place). There: the
width in px, the text, 00. Codes inside a stored text are not looked up. The first entry, a code no line uses, counts the tables."""
import collections

import game

FIRST, LEAD, THIN, LONGEST = 0xA0, 0xF0, 0xF1, 47
SECOND = [b for b in range(0x40, 0xFD) if b != 0x7F]


NARROW = 0x600                                     # the narrow letters: 16 bytes each from 20 on, at the end of the first stretch


def narrow():
    """{letter: (set of (x, y) of ink, advance)}, y from the top of the capitals."""
    out = {' ': (set(), 2)}
    for ln in (game.REPO / 'src/font/en-narrow.txt').read_text().splitlines():
        cells = ln.split(' ')
        if len(cells) == 11 and len(cells[0]) == 1:
            out[cells[0]] = {(x, y) for y, r in enumerate(cells[1:]) for x, c in enumerate(r) if c == '#'}, len(cells[1]) + 1
    return out


def card(at):
    return at - game.CACHE[0]


def halved():
    """1 if the index holds half the place, so that it reaches two banks (then src/patches/vwf.s doubles it), else 0."""
    return int(max(card(b - 1) for _, b in game.STORE) >> 16 != card(game.STORE[0][0]) >> 16)


def symbols():
    """For the assembler: where the index begins."""
    at = card(game.STORE[0][0])
    assert at % 512 == 0 and all(0 <= (card(x) >> 16) - (at >> 16) <= halved() for a, b in game.STORE for x in (a, b - 1)), 'two 64 KB banks at most'
    thin = card(game.STORE[0][1]) - NARROW
    assert thin % 256 == 0
    return {'STOREMID': at >> 8 & 255, 'STOREHI': at >> 16, 'NARROWMID': thin >> 8 & 255}


def letter(b):
    return (0x21 if game.WORDS else 0x20) <= b < 0x7F and b not in game.PRINTS or FIRST <= b < FIRST + game.PAIRS


def units(raw):
    """The bytes one by one, control codes with their operands and two-byte characters whole."""
    i = 0
    while i < len(raw):
        b = raw[i]
        n = game.LENS.get(b, 1) if b < 0x20 else 2 if 0x81 <= b <= 0x9F or b >= 0xE0 else 1
        yield bytes(raw[i:i + n])
        i += n


def split(raw):
    """[(bytes, may be coded)]"""
    out = []
    for u in units(raw):
        ok = len(u) == 1 and letter(u[0])
        if out and out[-1][1] == ok:
            out[-1][0].extend(u)
        else:
            out.append([bytearray(u), ok])
    return out


def swap(seq, pair, code):
    out, i = bytearray(), 0
    while (k := seq.find(pair, i)) >= 0:
        out += seq[i:k] + bytes([code])
        i = k + 2
    return out + seq[i:]


def train(lines):
    """[two bytes, ...], most useful first, either of which may be an earlier code, from the raw lines that are too long."""
    seqs = [bytearray(s) for ln in lines for s, ok in split(ln) if ok and len(s) > 1]
    table, size = [], {}
    count = collections.Counter(p for s in seqs for p in zip(s, s[1:]))
    while len(table) < game.PAIRS:
        best = max((p for p in count if size.get(p[0], 1) + size.get(p[1], 1) <= LONGEST), key=lambda p: (count[p], p), default=None)
        if best is None or count[best] < 2:
            break
        code, pair = FIRST + len(table), bytes(best)
        table.append(pair)
        size[code] = size.get(best[0], 1) + size.get(best[1], 1)
        for i, s in enumerate(seqs):
            if pair in s:
                count.subtract(zip(s, s[1:]))
                seqs[i] = s = swap(s, pair, code)
                count.update(zip(s, s[1:]))
        count = +count
    return table


def pack(raw, table):
    out = bytearray()
    for s, ok in split(raw):
        if ok:
            for i, pair in enumerate(table):
                s = swap(s, pair, FIRST + i)
        out += s
    return bytes(out)


def whole(table):
    """The letters each code of one byte stands for."""
    out = []
    for p in table:
        out.append(b''.join(out[b - FIRST] if b >= FIRST else bytes([b]) for b in p))
    return out


class Phrases:
    """The codes F0 40, F0 41, ... in the order they are asked for; the same text gets the same code."""

    def __init__(self):
        self.codes = {(t.encode(), False): c for t, c in game.PINNED.items()}

    def code(self, text, thin=False):
        """The code of a phrase; `thin`: in narrow letters."""
        if (text, thin) not in self.codes:
            taken = set(self.codes.values())
            leads = [THIN] if thin else [b for b in range(LEAD, 0xFD) if b != THIN]
            self.codes[text, thin] = next(c for ld in leads for b in SECOND if (c := bytes([ld, b])) not in taken)
        return self.codes[text, thin]

    def chunks(self, raw):
        """[(bytes, may be a phrase)]: whole words, the space after them included. A piece right behind a name or number belongs to
        that word and stays out of it."""
        out, now, free = [], bytearray(), True
        def close():
            nonlocal now
            if now:
                out.append((bytes(now), free))
            now = bytearray()
        for u in units(raw):
            if u[0] < 0x20 or u[0] in game.PRINTS:
                close()
                out.append((u, False))
                free = u[0] not in game.PRINTS
                continue
            if len(now) + len(u) > LONGEST and free:
                at = now.rfind(b' ') + 1 or len(now)
                now, rest = now[:at], now[at:]
                close()
                now = rest
            now += u
            if not free and u == b' ':
                close()
                free = True
        close()
        return out

    def fit(self, raw, room, table):
        """The line in `room` bytes, None if it cannot be. Stored: just enough whole words, a phrase stored already if one will do."""
        parts = [[pack(b, table), b if ok and len(b) > 2 else None] for b, ok in self.chunks(raw)]
        while (over := sum(len(p[0]) for p in parts) - room) > 0:
            best = None
            for i, (small, text) in enumerate(parts):
                if not text or len(small) < 3:
                    continue
                cuts = [0] + [k + 1 for k in range(len(text) - 1) if text[k] == 0x20 and text[k + 1] != 0x20] + [len(text)]
                size = [len(pack(text[:k], table)) for k in cuts]
                for a in range(len(cuts) - 1):
                    for b in range(a + 1, len(cuts)):
                        saved = size[b] - size[a] - 2
                        if saved < 1:
                            continue
                        piece = text[cuts[a]:cuts[b]]
                        cost = 0 if (piece, False) in self.codes else len(piece) + 2
                        key = (max(0, over - saved), cost, len(piece))
                        if best is None or key < best[0]:
                            best = key, i, cuts[a], cuts[b]
            if best is None:
                return None
            _, i, a, b = best
            text = parts[i][1]
            new = [[pack(t, table), t if len(t) > 2 else None] for t in (text[:a],) if t]
            new.append([self.code(text[a:b]), None])
            new += [[pack(t, table), t if len(t) > 2 else None] for t in (text[b:],) if t]
            parts[i:i + 1] = new
        return b''.join(p[0] for p in parts)


def unpack(raw, codes):
    """What the engine prints; `codes` from read()."""
    return b''.join(codes.get(u, u) for u in units(raw))


def write(disc, table, phrases):
    """Fill the store. -> how many bytes of it are used."""
    widths, small = game.widths(disc.read), narrow()
    def width(code, t):
        if code[0] == THIN:
            return sum(small[chr(b)][1] for b in t)
        return min(255, sum(widths[u[0] - 0x20] if len(u) == 1 else 12 for u in units(t)))
    all_ = {bytes([0xEF, FIRST + i]): t for i, t in enumerate(whole(table))} | {c: t for (t, _), c in phrases.codes.items()}
    leads = 1 + max((c[0] - 0xEF for c in all_), default=0)
    (lo, hi), *more = game.STORE
    hi -= NARROW
    letters = bytearray(NARROW)
    for ch, (ink, step) in small.items():
        at = 16 * (ord(ch) - 0x20)
        letters[at] = step
        for x, y in ink:
            letters[at + 1 + y] |= 0x80 >> x
    disc.patch(hi, bytes(letters), expect=bytes(NARROW))
    index, free = bytearray(512 * leads), [(lo + 512 * leads, hi), *more]
    size = sum(b - a for a, b in game.STORE)
    out = [bytearray()]
    at = free[0][0]
    index[:2] = leads.to_bytes(2, 'little')
    half = halved()
    bank = card(lo) >> 16 << 16
    for code, text in sorted(all_.items(), key=lambda x: x[0][0] != THIN):       # narrow ones first: they must share the bank of their letters
        rec = bytes([width(code, text)]) + text + b'\0'
        if half and len(rec) % 2:
            rec += b'\0'
        if at + len(rec) > free[0][1]:
            disc.patch(free[0][0], bytes(out[-1]), expect=bytes(len(out[-1])))
            free.pop(0)
            if not free:
                raise SystemExit('the store for text (game.STORE) is full')
            at = free[0][0]
            out.append(bytearray())
        out[-1] += rec
        k = 512 * (code[0] - 0xEF) + 2 * code[1]
        assert code[0] != THIN or card(at) >> 16 == bank >> 16, 'too many narrow phrases'
        index[k:k + 2] = (card(at) - bank >> half).to_bytes(2, 'little')
        at += len(rec)
    disc.patch(free[0][0], bytes(out[-1]), expect=bytes(len(out[-1])))
    disc.patch(lo, bytes(index), expect=bytes(len(index)))
    return len(index) + NARROW + sum(map(len, out)), size


def read(disc):
    """{code: text} as it stands on the disc."""
    (lo, hi), *_ = game.STORE
    base, out = lo - (card(lo) & 0xFFFF), {}
    for k in range(int.from_bytes(disc.read(lo, 2), 'little')):
        table = disc.read(lo + 512 * k, 512)
        for b in range(k == 0, 256):
            v = int.from_bytes(table[2 * b:2 * b + 2], 'little')
            if v:
                text = disc.read(base + (v << halved()) + 1, LONGEST + 1)
                out[bytes([b]) if k == 0 else bytes([0xEF + k, b])] = text[:text.index(0)]
    return out
