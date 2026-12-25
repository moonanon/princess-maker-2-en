"""The start of a string, found again from its end. Shared by the PM1 and PM2 dumps (identical copies).

The scan in dump_script.py walks forward from a NUL. Where a table of pointers or code sits right before a string, those
bytes can swallow the string's first characters (い者が勝つ for 強い者が勝つ) or the whole first string of a table (体力).
`repair` looks backwards from every run: the longest stretch that reads as text without a break is taken, and a start that a
pointer just before it names wins over a longer one. What it changes is marked `edge` in the dump, for a reader to check.
"""
REACH = 700          # bytes looked back
POINTERS = 128       # bytes before a start in which its pointer table is looked for


def is_pair(a, b):
    """JIS punctuation, kana, full-width Latin or a level-1 kanji."""
    return 0x40 <= b <= 0xFC and b != 0x7F and (0x8140 <= a << 8 | b <= 0x8396 or 0x889F <= a << 8 | b <= 0x9872)


def tokens_to(data, p, end, inside):
    """Do the bytes from p to end read as text only? `inside`: {code byte: its length} allowed between characters."""
    first = True
    while p < end:
        if is_pair(data[p], data[p + 1]):
            p += 2
        elif data[p] in inside and not (first and inside[data[p]] < 0):
            p += abs(inside[data[p]])
        else:
            return False
        first = False
    return p == end


def named(data, p):
    """Does a 16-bit pointer just before p lead to p? Overlays load at multiples of 0x800, so the low 11 bits must agree."""
    return any((data[q] | data[q + 1] << 8) & 0x7FF == p & 0x7FF and data[q + 1] >= 0x40
               for q in range(max(0, p - POINTERS), p - 1))


def start_before(data, floor, end, inside):
    """The start of the text that ends at `end`, not before `floor`; None if there is none."""
    found = [p for p in range(max(floor, end - REACH), end - 1) if tokens_to(data, p, end, inside)]
    if not found:
        return None
    best = next((p for p in found if named(data, p)), found[0])
    if end - best == 2 and data[best + 1] == 0x60 and not named(data, best):
        return None                                       # `jsr $82xx / rts`, not Ａ
    return best


def repair(data, entries, inside, render, count):
    """Fix the starts in {offset hex: entry} and add the strings missed right before a run. -> (longer, added)."""
    out, longer, added, prev_end = {}, 0, 0, 0

    def entry(start, end, **more):
        raw = data[start:end]
        wide, kana = count(raw)
        return {'jp': render(raw), 'bytes': raw.hex(' ').upper(), 'end': f'{end:08X}', 'wide': wide, 'kana': kana, **more}

    for key in sorted(entries):
        e, start = entries[key], int(key, 16)
        end = int(e['end'], 16)
        if start > prev_end and data[start - 1] == 0:
            p = start_before(data, prev_end, start - 1, inside)
            if p is not None and start - 1 - p >= 4:
                out[f'{p:08X}'] = entry(p, start, edge='added')
                added += 1
        elif start > prev_end:
            p = start_before(data, prev_end, start, inside)
            if p is not None:
                start, longer = p, longer + 1
                e = entry(start, end, edge='longer')
        out[f'{start:08X}'] = e
        prev_end = end
    return out, longer, added
