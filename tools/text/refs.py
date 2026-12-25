"""Strings the scan in dump_script.py cannot see, found from what surrounds them. Shared by the PM1 and PM2 dumps (identical copies).

An overlay is loaded in one piece, so the distance between the address the code uses for a string and its place on the disc is the
same for all of its strings. `complete` learns these distances from the strings already known (several must agree close by), then
  ref      follows every other address in that code: a clean string there is text, however short (月), and shows where a run
           really starts when bytes before it read as characters, or where a run was cut in two at a code
  chain    takes whole tables of clean strings, one after the other, that touch a known string or are long enough to be no accident
  copy     finds the same strings again in the other overlays
Each is marked `edge` in the dump."""
import bisect
import collections
import re

from edges import is_pair, start_before

# Code that loads a 16-bit address (low, high): lda/ldx, lda/sta/lda/sta (zero page and absolute); 0F low high in a script
LOADS = [re.compile(b'(?=' + p + b')', re.S) for p in (
    rb'\xa9(.)\xa2(.)', rb'\xa9(.)\x85.\xa9(.)\x85', rb'\xa9(.)\x8d..\xa9(.)\x8d', rb'\x0f(.)(.)')]
NEAR = 0x4000        # a string and the code that names it lie this close on the disc
AGREE = 4            # different known strings that must share a distance ...
TABLE = 64           # bytes before a string in which a table of addresses is looked for
AROUND = 0x3000      # ... within this many bytes of the code, before the distance is believed
CHAIN = 6            # strings in a row that count as a table with no known string next to it


def clean(data, p, inside):
    """End (after the 00) of the string at p if it reads as text only, and its two-byte characters; None if not."""
    n = 0
    while p < len(data) - 2 and data[p]:
        if is_pair(data[p], data[p + 1]):
            p, n = p + 2, n + 1
        elif data[p] in inside:
            p += abs(inside[data[p]])
        else:
            return None
    return (p + 1, n) if n else None


def addresses(data, starts):
    """Disc offsets the code names, by the distances the known strings agree on -> (all, those named well enough for a short one:
    by a load, or by a position in a script: x low, x high, y, 0F, low, high)."""
    known, loads = set(starts), []
    lo, hi = min(starts) - NEAR, max(starts) + NEAR
    for pat in LOADS:
        for m in pat.finditer(data, max(0, lo), hi):
            v = m[1][0] | m[2][0] << 8
            if v >= 0x4000:
                at = m.start()
                loads.append((at, v, data[at] != 0x0F or data[at - 2] < 2 and data[at - 3] % 4 == 0 and data[at - 1] % 4 == 0))
    for o in starts:                                         # a table of addresses may stand right before its strings
        loads += [(q, v, False) for q in range(o - TABLE, o - 1) if (v := data[q] | data[q + 1] << 8) >= 0x4000]
    votes = collections.defaultdict(list)                    # distance -> [(place of the code, string)]
    for at, v, ok in loads:
        if data[at] != 0x0F and not ok:
            continue
        for o in range((at - NEAR) // 0x800 * 0x800 + (v & 0x7FF), at + NEAR, 0x800):
            if o in known:
                votes[o - v].append((at, o))
    for v in votes.values():
        v.sort()
    out, sure = set(), set()
    for at, v, ok in loads:
        for dist in {o - v for o in range((at - NEAR) // 0x800 * 0x800 + (v & 0x7FF), at + NEAR, 0x800)} & votes.keys():
            near = votes[dist]
            i, j = bisect.bisect_left(near, (at - AROUND, 0)), bisect.bisect_right(near, (at + AROUND, 1 << 40))
            if len({o for _, o in near[i:j]}) >= AGREE:
                out.add(v + dist)
                if ok:
                    sure.add(v + dist)
    return out, sure


def complete(data, entries, inside, render, count, regions):
    """-> (entries with the missing strings, {what: how many}). `inside`: {code: length} allowed in a string; `regions`: disc
    ranges in which tables are looked for."""
    spans = {int(k, 16): e for k, e in entries.items()}
    done = collections.Counter()

    def put(start, end, how):
        raw = data[start:end]
        wide, kana = count(raw)
        spans[start] = {'jp': render(raw), 'bytes': raw.hex(' ').upper(), 'end': f'{end:08X}', 'wide': wide, 'kana': kana, 'edge': how}
        done[how] += 1

    def over(start, end):
        """Known runs that share bytes with start-end."""
        i = max(0, bisect.bisect_right(order, start) - 1)
        out = []
        while i < len(order) and order[i] < end:
            if int(spans[order[i]]['end'], 16) > start:
                out.append(order[i])
            i += 1
        return out

    named, sure = addresses(data, list(spans))
    order = sorted(spans)
    for o in sorted(named):
        got = clean(data, o, inside)
        if not got or o in spans:
            continue
        hit = over(o, got[0])
        first = hit[0] if hit else o
        # Code may also point into the middle of a string. A start is wrong only if the run follows straight on other bytes, and
        # what comes off is a character or two that no code names: no kana, no long code.
        if first < o and (data[first - 1] == 0 or o - first > 4 or inside.get(data[first], 1) not in (1, -1)
                          or count(data[first:o])[1] or any(first <= n < o for n in named)
                          or o - first == 4 and is_pair(*data[first:first + 2]) and is_pair(*data[first + 2:o])):
            continue
        if first > o and first - o > 2 and not count(data[o:first])[0]:
            continue                                         # only signs or codes in front: data
        weak = first > o if hit else got[1] == 1 or got[1] < 4 and not count(data[o:got[0]])[1]
        if weak and o not in sure:
            continue
        for h in hit:
            del spans[h]
        put(o, got[0], 'ref' if not hit else 'start' if first < o else 'joined')
        order = sorted(spans)
    for lo, hi in regions:
        p = lo
        while p < hi:
            table, q = [], p
            while q < hi and (got := clean(data, q, inside)):
                table.append((q, got[0]))
                q = got[0]
                if data[q] == 0 and data[q + 1]:             # one more 00 between two of them
                    q += 1
            if len(table) > 1:
                new = [t for t in table if not over(*t)]
                if new and (len(table) >= CHAIN or len(table) > 2 and len(new) < len(table)):
                    start = start_before(data, p - 64, p - 1, inside)     # the first of them follows straight on other bytes
                    if start and p - 1 - start > 2 and data[start + 1] == 0x60:
                        start += 2                           # xx 60: the end of code (rts), not a character
                    if start and new[0][0] == p and clean(data, start, inside) and not over(start, p):
                        new.insert(0, (start, p))
                    for t in new:
                        put(*t, 'chain')
                    order = sorted(spans)
            p = max(q, data.find(0, p) + 1) if table else data.find(0, p) + 1
            if p <= 0:
                break
    # The same string again in the other overlays, where nothing else gives it away
    for raw in {bytes.fromhex(e['bytes']) for e in spans.values() if e.get('edge') in ('ref', 'chain') and e['wide'] > 1}:
        for lo, hi in regions:
            p = data.find(raw, lo, hi)
            while p >= 0:
                if not over(p, p + len(raw)):
                    put(p, p + len(raw), 'copy')
                    order = sorted(spans)
                p = data.find(raw, p + 1, hi)
    return {f'{k:08X}': spans[k] for k in sorted(spans)}, done
