"""Write English over the Japanese runs on the disc, in place.

src/text/script-en.json maps a Japanese run, exactly as `jp` is written in reference/text/jp-script.json, to its English; {HH} is
one raw byte (00 end, 0D newline, 26 or 1A the daughter's name) and {08:HHLL/SS} PM2's face code. Every copy of the run on the
disc is written (menus and messages repeat in many overlays). The English must fit the run's bytes, if need be with codes
for text stored elsewhere (pairs.py), and is padded with a code that prints nothing in front of the closing codes, so a table keeps its length. Lines
are broken here, for the window the run is printed in (limits.py). Nothing is skipped in silence: every line that does not go in is a fault in the report."""
import json
import re

import game
from rom.disc import Disc
from text import checks, limits, pairs, wrap

SCRIPT = game.REPO / 'src/text/script-en.json'
DUMP = game.REPO / 'reference/text/jp-script.json'
TOKEN = re.compile(r'\{([0-9A-Fa-f]{2})\}|\{08:([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})/([0-9A-Fa-f]{2})\}')
OPENING = re.compile(r'(?:\{[^}]*\})*')
LABEL = 16                 # lines with less room than this do not choose the letter codes: a phrase serves them better
TIGHT = 0.4                                       # part of a line's room the test text gets
CLOSING = re.compile(r'(?:\{[0-9A-Fa-f]{2}\})+$')


def raw(text):
    out, pos = bytearray(), 0
    for m in TOKEN.finditer(text):
        out += text[pos:m.start()].encode('cp932')
        out += bytes([int(m[1], 16)]) if m[1] else bytes([8, int(m[3], 16), int(m[2], 16), int(m[4], 16)])
        pos = m.end()
    return bytes(out + text[pos:].encode('cp932'))


def text_of(data):
    """The other way round: bytes of the disc as the dump writes them."""
    out, i = '', 0
    while i < len(data):
        b = data[i]
        n = 4 if b == 8 else 2 if 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF else 1
        out += f'{{08:{data[i + 2]:02X}{data[i + 1]:02X}/{data[i + 3]:02X}}}' if n == 4 else f'{{{b:02X}}}' if b < 0x20 else data[i:i + n].decode('cp932')
        i += n
    return out


WHOLE = re.compile(r'^(?:\{[^}]*\})*[^a-z {].*[.!?"](?:\{[^}]*\})*$', re.S)       # begins and ends a sentence: its rows are its own
SENTENCE = re.compile(r'[。！？、・‥…]\{00\}$')


def front(text):
    """The codes a line begins with, up to the first that prints a name or number: the English may move those."""
    out = ''
    for m in TOKEN.finditer(OPENING.match(text.removesuffix('{00}'))[0]):
        if m[1] and int(m[1], 16) in game.PRINTS:
            break
        out += m[0]
    return out


def run_bytes(entry):
    return bytes.fromhex(entry['bytes'])


def dump():
    """The script, without the boot sector (game.BOOT): the System Card compares the notice in it and refuses a disc that differs."""
    out, read = {}, None
    for k, e in json.loads(DUMP.read_text())['entries'].items():
        while e['jp'] in game.HEADS:                         # the first character is code or data in front of the line
            k, e = f'{int(k, 16) + 2:08X}', {**e, 'jp': e['jp'][1:], 'bytes': bytes.fromhex(e['bytes'])[2:].hex(' ').upper()}
        if not game.BOOT[0] <= int(k, 16) < game.BOOT[1]:
            out[k] = e
    for at, jp in game.EXTRA.items():                        # strings the dump missed: the text, or its length in bytes
        if isinstance(jp, int):
            read = read or Disc.original().read
            jp = text_of(read(at, jp))
        for k in range(at + 1, at + len(raw(jp))):
            out.pop(f'{k:08X}', None)                        # the tail of it, which the dump took for a line
        out[f'{at:08X}'] = {'jp': jp, 'bytes': raw(jp).hex(' ').upper(), 'edge': 'ref'}
    return out


def read_script(entries):
    """script-en.json with its lines under the Japanese they stand for. The published file names each line by a place on the disc instead."""
    doc = json.loads(SCRIPT.read_text())

    def jp(key):
        return entries[key]['jp'] if re.fullmatch('[0-9A-F]{8}', key) else key
    return {**doc, 'entries': {jp(k): v for k, v in doc['entries'].items()}, 'narrow': [jp(k) for k in doc.get('narrow', [])]}


def is_text(e):
    """A run a player can see. The dump also holds scraps of tables and code that happen to read as Japanese, and writing English over
    one stops the game. A real line ends in 00 or, cut off, has everyday kana or a face code; game.SCRAPS and game.LINES hold the
    exceptions."""
    jp = e['jp']
    text = checks.CODE.sub('', jp)
    if jp in game.LINES:
        return True
    if not checks.JP.search(text) or jp in game.SCRAPS:
        return False
    if 'edge' in e and e['edge'] in ('ref', 'chain', 'joined', 'copy'):          # the code points at it, or it stands in a table
        return True
    if jp.endswith('{00}') or '{08:' in jp:
        return True
    kana = sum('ぁ' <= c <= 'ん' or 'ァ' <= c <= 'ヶ' for c in text)
    return kana >= 2 or kana == 1 and '{0D}' in jp


def apart(jp, body, tail):
    """A space after a sentence: the game prints the next string on the same row, and Japanese needs none there. At the end of a row or
    a window it draws nothing."""
    if tail == b'\0' and SENTENCE.search(jp) and body and (0x21 <= body[-1] < 0x7B and body[-1:] not in b'"-' or body[-1] in game.PRINTS):
        return body + b' '
    return body


def make(report, jp, en, entry, wins, sure, table, at=0):
    """(body, closing codes) of one line with its line breaks, None if it cannot go in. `at`: its place on the disc."""
    old = run_bytes(entry)
    checks.line(report, jp, jp, en)
    if front(en) != front(jp):                               # often a menu's position and size, not text
        report.fail('markers', jp, f'must begin with the codes {front(jp) or "of the Japanese (none)"}')
        return None
    m = CLOSING.search(en)
    cut = m.start() if m else len(en)
    try:
        body, tail = raw(en[:cut]), raw(en[cut:])
    except UnicodeEncodeError:
        return None                                          # reported as a glyph
    end = raw(CLOSING.search(jp)[0])[-1:] if CLOSING.search(jp) else b''        # some runs go on in ASCII ("$10"): no code there
    if tail[-1:] != end:
        report.fail('markers', jp, f'must end with the code {end.hex() or "of the Japanese (none)"}')
        return None
    if getattr(game, 'APART', False):
        body = apart(jp, body, tail)
    if box := getattr(game, 'counted', lambda off: None)(at):
        usual, game.PRINTS, names, game.NAMES = game.PRINTS, {**game.PRINTS, **game.FIGHT}, getattr(game, 'NAMES', {}), {}
        body = wrap.breaks(body + tail, box, table)[:len(body)]
        (wide, rows), was = wrap.size((body + tail).lstrip(bytes([game.NEWLINE])), table), wrap.counted(old, box)
        game.PRINTS, game.NAMES = usual, names
        if wide > box:
            report.fail('wrap', jp, f'{wide} px, the box {box}')
        if rows > was:
            report.fail('wrap', jp, f'{rows} rows, the Japanese has {was}')
    elif wins:
        width = min(w for w, _ in wins)
        plain = body + tail
        body = wrap.flow(body + tail, width, table)[:len(body)]
        if getattr(game, 'unbroken', lambda off, jp: False)(at, jp):
            body = wrap.breaks(body + tail, width, table)[:len(body)]
        if WHOLE.search(en) and all(rows != 0 for _, rows in wins):
            body = wrap.settle(body + tail, plain, [(w, table) for w, _ in wins])[:len(body)]
        for w, rows in wins:
            # Past the last row the window scrolls and nothing waits: no more rows than the window has, or the Japanese used.
            rows = rows and max(rows, max((len(p) for p in wrap.lay(old, w, table)), default=0))
            for kind, why in wrap.faults(body + tail, w, rows, table):
                if kind in ('lone', 'pages'):
                    report.note(jp, why)
                else:
                    report.fail('wrap', jp, why)
        if not sure:
            report.count('lines fitted to a guessed window', 1)
    elif wrap.size(body.rstrip(b' ') + tail, table)[0] > wrap.size(old, table)[0]:
        report.count('lines wider than the Japanese in a window nobody has seen', 1)
    return body, tail


def insert(disc, report, table, script=None):
    """-> {offset: bytes} of everything written."""
    entries, by_jp, out, lines, places = dump(), {}, {}, {}, {}
    doc = read_script(entries)
    en, thin = script or doc['entries'], set() if script else set(doc.get('narrow', []))       # "narrow": labels and stats, never speech
    for off, e in entries.items():
        by_jp.setdefault(e['jp'], []).append((int(off, 16), e))
    window = limits.finder(disc.read, entries)
    small = [pairs.narrow()[chr(c)][1] if chr(c) in pairs.narrow() else w for c, w in enumerate(table, 0x20)]
    for jp, text in en.items():
        if jp not in by_jp:
            report.fail('id', jp, 'no such Japanese run in the dump')
            continue
        if not is_text(by_jp[jp][0][1]):
            report.fail('id', jp, 'not text but a scrap of a table: never write over it')
            continue
        parts = make(report, jp, text, by_jp[jp][0][1], *window(jp, [o for o, _ in by_jp[jp]]), small if jp in thin else table, by_jp[jp][0][0])
        if parts:
            lines[jp] = parts
    room = {jp: len(run_bytes(by_jp[jp][0][1])) for jp in lines}
    long = [jp for jp, (body, tail) in lines.items() if len(body) + len(tail) > room[jp]]
    room_for = {jp: room[jp] - len(lines[jp][1]) for jp in long}
    codes, phrases = pairs.train([lines[jp][0] for jp in long if room_for[jp] >= LABEL]), pairs.Phrases()
    for jp in [jp for jp in lines if jp in thin]:
        body, tail = lines[jp]
        lead = OPENING.match(jp)[0]
        text = body[len(raw(lead)):]
        if not text or any(chr(b) not in pairs.narrow() for b in text) or len(text) > pairs.LONGEST:
            report.fail('narrow', jp, f'cannot be drawn in narrow letters: {text!r}')
            continue
        lines[jp] = raw(lead) + phrases.code(text, thin=True), tail
    long = [jp for jp in long if jp not in thin]
    for jp in long:
        body, tail = lines[jp]
        small = pairs.pack(body, codes)
        if script and room_for[jp] >= LABEL:                 # the test text has few words and packs too well: ask for the phrases a real script needs
            small = phrases.fit(body, int(room_for[jp] * TIGHT), codes) or small
        if len(small) > room_for[jp]:
            small = phrases.fit(body, room_for[jp], codes)
        if small is None:
            report.fail('room', jp, f'does not fit the {room[jp]} bytes of the run even with stored text: {en[jp][:60]!r}')
            del lines[jp]
            continue
        lines[jp] = small, tail
        if any(off < game.CACHE[0] for off, _ in by_jp[jp]):
            report.note(jp, 'uses stored text in resident code: see that it is not shown before the game has filled the Arcade Card')
    for off, text in ({} if script else doc.get('places', {})).items():      # {offset: English}: this copy says something else (月: month, Monday)
        e = entries.get(off)
        size = len(run_bytes(e)) if e else 0
        cut = CLOSING.search(text)
        body, tail = raw(text[:cut.start()]), raw(cut[0])
        if e and len(body) + len(tail) > size:
            body = phrases.fit(body, size - len(tail), codes)
        if not e or not is_text(e) or e['jp'] not in en or body is None:
            report.fail('place', off, 'no such run, or no room for ' + repr(text))
            continue
        places[off] = body + bytes([game.PAD]) * (size - len(body) - len(tail)) + tail
    used = pairs.write(disc, codes, phrases)
    for jp, (body, tail) in lines.items():
        data = body + bytes([game.PAD]) * (room[jp] - len(body) - len(tail)) + tail
        for off, e in by_jp[jp]:
            if any(lo <= off < hi for lo, hi in getattr(game, 'COVERED', ())):
                continue                                     # a second copy that nothing prints; our own code stands there
            out[off] = places.get(f'{off:08X}', data)
            disc.patch(off, out[off], expect=run_bytes(e))
    left = {e['jp'] for e in entries.values() if is_text(e)} - set(en)
    report.count('lines still Japanese', len(left))
    print(f'text: {len(en)} lines, {len(out)} copies written, {len(long)} lines too long for plain letters '
          f'({len(codes)} letter codes, {len(phrases.codes)} phrases, store {used[0]} of {used[1]} bytes); '
          f'{len(left)} lines still Japanese')
    return out
