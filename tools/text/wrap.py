"""How the game itself lays a string out, step by step, from the bytes on the disc (never from the source text). Widths are read
from the built disc's own table (game.WIDTHS), so this and the inserter cannot be wrong together.

    python3 -I tools/text/wrap.py --test      # the model against strings measured in the emulator (game.MEASURED)

After each character the pen moves by its width. Three kinds of line breaking (game.WRAP):
  advance   PM2, kernel $35E5/$3723: a new line starts when the pen plus the width of the character JUST DRAWN passes the
            window, in the middle of a word if need be; a newline at the start of a line does nothing
  start     PM1's message windows, $D5FE: a new line starts when a character other than a space would BEGIN less than game.EDGE px
            before the right side. Its labels and lists have no window and never break: give no width
  word      `start`, and before that our own patch (src/patches/vwf.s, fetchb): a word that would run past the right side moves to
            the next row as a whole
  own       the same in PM2: a word that would run past the right side moves as a whole (word), else a row is broken only before a
            two-byte character that does not fit; a newline at the start of a line does nothing, as in `advance`"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402


class Row(list):
    """[(first pen, last pen, byte, index)] of one row, and whether the engine broke it by itself."""
    forced = False


def word(raw, i, table):
    """Width of the word that starts at byte i, as fetchb measures it."""
    w = 0
    while i < len(raw):
        b = raw[i]
        if b in game.PRINTS:
            w += game.PRINTS[b]
        elif 0x20 < b < 0x7B:
            w += table[b - 0x20]
        else:
            break
        i += 1
    return w


def spell(raw):
    """The string with the longest name written out where the game prints one of several words (game.NAMES)."""
    names, out, i = getattr(game, 'NAMES', {}), bytearray(), 0
    while names and i < len(raw):
        n = 2 if 0x81 <= raw[i] <= 0x9F or raw[i] >= 0xE0 else game.LENS.get(raw[i], 1) if raw[i] < 0x20 else 1
        out += names.get(raw[i]) or raw[i:i + n]
        i += n
    return bytes(out) if names else raw


def lay(raw, width, table, start=0):
    """Pages of rows, the pen `start` px from the left at first. `table`: advance of the single bytes from 20 on; a two-byte character is 12 px."""
    raw = spell(raw)
    pages, x, i, begins = [[Row()]], start, 0, True
    while i < len(raw) and raw[i]:
        b, n = raw[i], 1
        row = pages[-1][-1]
        if b == game.PAD:
            i += 1
            continue
        if b <= 0x20 and b not in game.PRINTS:
            begins = begins or b != game.PAD
        elif begins:
            begins = False
            if game.WRAP in ('word', 'own') and width and x and x + word(raw, i, table) > width - game.EDGE:
                row = Row()
                pages[-1].append(row)
                x = 0
        if b in game.PRINTS:
            w = game.PRINTS[b]
        elif b < 0x20:
            n = game.LENS.get(b, 1)
            if b == game.PAGE:
                pages.append([Row()])
                x = 0
            elif b == game.NEWLINE and (x or game.WRAP not in ('advance', 'own')):
                pages[-1].append(Row())
                x = 0
            i += n
            continue
        elif 0x81 <= b <= 0x9F or b >= 0xE0:
            w, n = 12, 2
        else:
            w = table[b - 0x20]
        over = n == 2 and x + w > width if game.WRAP == 'own' and width else \
            game.WRAP in ('start', 'word') and width and b != 0x20 and max(x, x + w - 12) >= width - game.EDGE
        if over and x:
            row.forced = True
            row = Row()
            pages[-1].append(row)
            x = 0
        row.append((x, x + w, b, i))
        x += w
        i += n
        last = min(w, 12)                                    # a name or number is drawn one character at a time
        if game.WRAP == 'advance' and width and x + last > width and i < len(raw) and raw[i]:
            row.forced = True
            pages[-1].append(Row())
            x = 0
    return [[r for k, r in enumerate(p) if r or k < len(p) - 1] for p in pages if any(p)]


def size(raw, table):
    """Width of the widest row and the rows of the tallest page, with no window."""
    pages = lay(raw, None, table)
    return max((r[-1][1] for p in pages for r in p if r), default=0), max((len(p) for p in pages), default=0)


def flow(raw, width, table):
    """Turn the spaces where a row has to end into newlines, so no word is cut and none runs over the edge."""
    if game.WRAP in ('word', 'own'):
        return bytes(raw)
    raw = bytearray(raw)
    for _ in range(len(raw)):
        for page in lay(raw, width, table):
            for k, row in enumerate(page):
                over = row and row[-1][1] > width
                if not (over or row.forced and k + 1 < len(page)):
                    continue
                end = next((c[3] for c in row if c[1] > width), row[-1][3] + 1)
                spaces = [c[3] for c in row if c[2] == 0x20 and c[3] < end]
                if raw[end] == 0x20:
                    spaces.append(end)
                if spaces:
                    break
            else:
                continue
            break
        else:
            return bytes(raw)
        raw[spaces[-1]] = game.NEWLINE
    return bytes(raw)


def counted(raw, width):
    """Rows of a Japanese string in a box that starts a new one after a number of characters (game.COUNTED)."""
    return sum(max(1, -(-size(part + b'\0', [12] * 96)[0] // width)) for part in bytes(raw).rstrip(b'\0').split(bytes([game.NEWLINE])) if part)


def breaks(raw, width, table):
    """A string for a box the engine never breaks (game.COUNTED): the space before a word that does not fit becomes a newline."""
    raw, i, x, space, after = bytearray(raw), 0, 0, None, 0
    while i < len(raw) and raw[i]:
        b, n, w = raw[i], 1, 0
        if b in game.PRINTS:
            w = game.PRINTS[b]
        elif b < 0x20:
            n = game.LENS.get(b, 1)
            if b in (game.NEWLINE, game.PAGE):
                x, space = 0, None
        else:
            w, n = (12, 2) if 0x81 <= b <= 0x9F or b >= 0xE0 else (table[b - 0x20], 1)
        if b == 0x20:
            space, after = i, x + w
        elif x + w > width and space is not None:
            raw[space], x, space = game.NEWLINE, x - after, None
        x += w
        i += n
    return bytes(raw)


CLINGS = {b'a', b'an', b'the', b'to', b'of', b'my', b'your', b'I'}      # reads badly at the end of a row


def settle(raw, plain, windows):
    """A last row of one word takes the word before it down, where that costs no row: an earlier space becomes the newline. `plain`: the
    string before any row was broken for the window, so a newline of the script itself stays. `windows`: [(width, table)], all must agree."""
    def shape(s):
        return [[[bytes(c[2] for c in r).split() for r in p] for p in lay(s, w, t)] for w, t in windows]

    def lone(pages):
        return {n for n, p in enumerate(pages) if len(p) > 1 and len(p[-1]) == 1}

    raw = bytes(raw)
    spaces = [i for i, b in enumerate(plain) if b == 0x20]
    for _ in range(8):
        now = shape(raw)
        if not any(map(lone, now)):
            break
        best = None
        for i in reversed(spaces):
            new = bytearray(raw)
            new[i] = game.NEWLINE
            after = next((k for k in spaces if k > i and raw[k] == game.NEWLINE), None)
            if after is not None:                            # the break this one replaces
                new[after] = 0x20
            if raw[i] == game.NEWLINE:
                continue
            got = shape(new)
            if any([len(p) for p in a] != [len(p) for p in b] or not lone(b) <= lone(a) or
                   any(len(r) < 2 <= len(q) for p, o in zip(b, a) for r, q in zip(p, o)) for a, b in zip(now, got)) \
                    or all(lone(a) == lone(b) for a, b in zip(now, got)):
                continue
            if any(kind in ('wide', 'cut') for w, t in windows for kind, _ in faults(bytes(new), w, None, t)):
                continue
            best = best or new
            if plain[:i].split()[-1:] and plain[:i].split()[-1] not in CLINGS:
                best = new
                break
        if best is None:
            break
        raw = bytes(best)
    return raw


def faults(raw, width, rows, table):
    """What is wrong with a string in a window of width px and rows (None: not known, 0: one row the engine never breaks). [(kind, text)]"""
    out = []
    if rows == 0:
        wide = size(raw.rstrip(b'\0 '), table)[0]
        return [('wide', f'the row is {wide} px, its place {width}')] if wide > width else []
    letter = lambda b: b not in game.PRINTS and 0x21 <= b < 0x7F
    for n, page in enumerate(lay(raw, width, table), 1):
        for k, row in enumerate(page):
            end = max((c[1] for c in row if c[2] != 0x20), default=0)          # a space may hang over
            if width and end > width:
                out.append(('wide', f'page {n} row {k + 1} is {end} px, the window {width}'))
            if row.forced and k + 1 < len(page) and page[k + 1] and letter(row[-1][2]) and letter(page[k + 1][0][2]):
                out.append(('cut', f'page {n} row {k + 1}: a word is cut at the edge'))
        if rows and len(page) > rows:
            kind = 'rows' if game.WRAP in ('advance', 'own') else 'pages'   # PM1 waits for a button and goes on in an empty window
            out.append((kind, f'page {n} has {len(page)} rows, the window {rows}'))
        words = bytes(c[2] for c in page[-1]).split() if len(page) > 1 else []
        if len(words) == 1 and len(words[0]) < 7:
            out.append(('lone', f'page {n}: one short word alone on the last row'))
    return out


def main():
    from rom.disc import Disc
    table = game.widths(Disc(game.OUT / game.TRACK).read)
    bad = 0
    for raw, width, want in game.MEASURED:
        pages = lay(bytes.fromhex(raw), width, table)
        got = (max(r[-1][1] for p in pages for r in p), max(len(p) for p in pages))
        bad += got != want
        print('ok  ' if got == want else 'BAD ', bytes.fromhex(raw)[:40], 'model', got, 'emulator', want)
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
