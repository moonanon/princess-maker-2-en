#!/usr/bin/env python3
"""Dump the Japanese script from Track 02 to reference/text/jp-script.json.

    python3 -I tools/text/dump_script.py                 # write the dump
    python3 -I tools/text/dump_script.py --check         # verify the dump against the disc
    python3 -I tools/text/dump_script.py --tsv           # also write a one-line-per-run TSV

The data track has no file system: this walks the raw user data (2,048 bytes per Mode 1 sector), finds the sectors
that hold Japanese by kana density, and splits each text region at the message terminator (00).

After the dialogue pass a second pass picks up the short NUL-separated labels that the kana rule misses (menus, stat
names, jobs, endings, item names). A table is at least three consecutive NUL-terminated short labels.

Format, confirmed on every text region:

  - Shift-JIS pairs are text; ASCII is not (single ASCII bytes draw as half-width katakana).
  - 00 ends a message. 06 is a page/line break and may occur alone.
  - 08 lo hi style is a 4-byte face/voice + expression code; style < 0x40 and the text follows it.
    The address (lo | hi << 8) varies by bank and may contain 00, so a naive NUL split breaks the line.
  - 18/19 insert numbers, 1A the daughter's name, 1B the father's name, 1C another character/item name.

Output keys are the user-data offset of the run in hex (8 digits, as the build will use them); each entry has `jp`
(rendered text), `bytes` (raw hex), `end` (exclusive), the full-width/kana counts, and `label` (true for a menu
item/box label, by a heuristic; false for dialogue).

`--check` decodes every entry's `bytes` back and compares it with the disc, and checks that runs do not overlap: a
no-edit round trip must be byte-identical.
"""

import argparse
import bisect
import collections
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'tools' / 'rom'))
from sector import user_data  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edges  # noqa: E402
import refs  # noqa: E402

DEFAULT_TRACK = REPO / 'roms' / 'base' / 'Princess Maker 2 (Japan) (Track 02).bin'
OUT = REPO / 'reference' / 'text' / 'jp-script.json'
TSV = REPO / 'reference' / 'text' / 'jp-script.tsv'

# Hiragana and katakana in Shift-JIS: the cheapest reliable sign of Japanese text in a sector.
# Codes that may stand inside a string, with their length; negative: never its first byte (edges.py).
INSIDE = {0x06: -1, 0x0D: -1, 0x10: -1, 0x08: 4, 0x18: 1, 0x19: 1, 0x1A: 1, 0x1B: 1, 0x1C: 1}
PLAIN = range(0x20, 0x40)                            # space, digits and signs with a glyph of their own: 攻撃+3
CODES = {**INSIDE, **dict.fromkeys(PLAIN, 1)}        # in a string the code points at, or in a table (refs.py)
KANA = re.compile(rb'[\x82][\x9f-\xf1]|[\x83][\x40-\x96]')
WINDOW = 64          # bytes
WINDOW_HITS = 8      # kana pairs in one window before the sector counts as text
WINDOW_STEP = 16
LABEL_MIN = 2        # full-width chars in one short label
LABEL_MAX = 12
TABLE_MIN = 3        # consecutive labels before a group counts as a table
TABLE_GAP = 3        # max bytes of NUL/control gap between two table labels
# A menu item or box label: kanji/katakana words, maybe a verb ending, or up to 5 characters. Same heuristic as
# princess-maker-another-world-en's tools/text/export_script.py, so later steps can share the label-vs-dialogue rule.
LABELISH = re.compile('[\u304a\u3054]?[\u30a0-\u30ff\u4e00-\u9fff\uff10-\uff19\u30fb\u30fc\u3000]*'
                      '[\u30a0-\u30ff\u4e00-\u9fff](?:\u3059\u308b|\u3059|\u308b)?')


def is_lead(b: int) -> bool:
    return 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC


def is_trail(b: int) -> bool:
    return 0x40 <= b <= 0xFC and b != 0x7F


def is_kana(data: bytes, i: int) -> bool:
    a, b = data[i], data[i + 1]
    return (a == 0x82 and 0x9F <= b <= 0xF1) or (a == 0x83 and 0x40 <= b <= 0x96)


def is_common(lead: int, trail: int) -> bool:
    """JIS punctuation/kana/full-width Latin or level-1 kanji; level-2 kanji and vendor glyphs are usually data."""
    code = (lead << 8) | trail
    return 0x8140 <= code <= 0x83FF or 0x889F <= code <= 0x9872


def is_label(jp: str) -> bool:
    """A menu item/box label, not a short sentence that may wrap: controls stripped, <=5 chars or a kanji/kana word."""
    jp = re.sub(r'\{[^}]*\}', '', jp).strip('　 ')
    return len(jp) <= 5 or bool(LABELISH.fullmatch(jp))


def text_sectors(data: bytes) -> list[int]:
    """Sectors with enough kana to be text, not code or graphics."""
    kana_at = collections.defaultdict(list)
    for m in KANA.finditer(data):
        kana_at[m.start() // 2048].append(m.start() % 2048)
    out = []
    for sec, positions in kana_at.items():
        if len(positions) < WINDOW_HITS:
            continue
        hits = 0
        for o in range(0, 2048 - WINDOW, WINDOW_STEP):
            if bisect.bisect_right(positions, o + WINDOW - 1) - bisect.bisect_left(positions, o) >= WINDOW_HITS:
                hits += 1
        if hits:
            out.append(sec)
    return sorted(out)


def islands(sectors: list[int], last_sector: int) -> list[tuple[int, int]]:
    """Contiguous runs of text sectors, padded one sector each side for records that cross a boundary."""
    groups: list[list[int]] = []
    for s in sectors:
        if groups and s - groups[-1][-1] <= 1:
            groups[-1].append(s)
        else:
            groups.append([s])
    return [(max(0, g[0] - 1), min(last_sector, g[-1] + 1)) for g in groups]


def parse_label(data: bytes, lo: int, hi: int) -> tuple[int, int, int, int, str] | None:
    """Decode one NUL-delimited segment [lo, hi) as a short menu/stat/item label.

    Leading/trailing controls (case/style bytes) are kept in the run but not in the text. Returns
    (start, hi, wide, kana, text), or None when the segment is not a clean short SJIS label.
    """
    # 08 lo hi style is a 4-byte face/voice code, not a label prefix.
    if data[lo] == 0x08 and lo + 3 < hi and data[lo + 3] < 0x40:
        return None
    i = lo
    for _ in range(2):
        if i < hi and data[i] < 0x40:
            i += 1
        else:
            break
    end = hi
    for _ in range(2):
        if end > i and data[end - 1] < 0x40:
            end -= 1
        else:
            break
    chars: list[str] = []
    wide = kana = 0
    j = i
    while j < end:
        a = data[j]
        if j + 1 >= end or a < 0x40 or not is_lead(a) or not is_trail(data[j + 1]):
            return None
        try:
            ch = data[j:j + 2].decode('cp932')
        except UnicodeDecodeError:
            return None
        if not is_common(a, data[j + 1]) or 0xE000 <= ord(ch) <= 0xF8FF:
            return None
        if is_kana(data, j):
            kana += 1
        wide += 1
        chars.append(ch)
        j += 2
    if not LABEL_MIN <= wide <= LABEL_MAX:
        return None
    return lo, hi, wide, kana, ''.join(chars)


def label_tables(data: bytes, sectors: list[int]) -> dict[int, tuple[bytes, int, int]]:
    """Short NUL-separated labels in runs of at least TABLE_MIN: menus, stat names, jobs, items, credits."""
    out: dict[int, tuple[bytes, int, int]] = {}
    last_sector = len(data) // 2048 - 1
    for lo_sec, hi_sec in islands(sectors, last_sector):
        lo, hi = lo_sec * 2048, (hi_sec + 1) * 2048
        first = data.find(0, lo, hi)
        if first < 0:
            continue
        group: list[tuple[int, int, int, int, str]] = []
        prev_end = 0

        def flush() -> None:
            if len(group) < TABLE_MIN:
                return
            if not any('\u4e00' <= c <= '\u9fff' for r in group for c in r[4]):
                return
            for start, end, wide, kana, _ in group:
                out.setdefault(start, (data[start:end + 1], wide, kana))  # keep the terminating 00

        i = first + 1
        while i < hi:
            j = data.find(0, i, hi)
            if j < 0:
                break
            r = parse_label(data, i, j)
            if r is not None:
                if group and r[0] - prev_end > TABLE_GAP:
                    flush()
                    group = []
                group.append(r)
                prev_end = r[1]
            i = j + 1
        flush()
    return out


def render(run: bytes) -> str:
    """Readable text: Shift-JIS, {XX} controls, {08:LLHH/SS} for a face/voice code."""
    out: list[str] = []
    i = 0
    while i < len(run):
        b = run[i]
        if b == 0x08 and i + 3 < len(run) and run[i + 3] < 0x40:
            addr = run[i + 1] | (run[i + 2] << 8)
            out.append('{08:%04X/%02X}' % (addr, run[i + 3]))
            i += 4
        elif is_lead(b) and i + 1 < len(run) and is_trail(run[i + 1]):
            try:
                out.append(run[i:i + 2].decode('cp932'))
            except UnicodeDecodeError:
                out.append('{%02X}' % b)
                i += 1
                continue
            i += 2
        else:
            out.append(chr(b) if b in PLAIN else '{%02X}' % b)
            i += 1
    return ''.join(out)


def count_chars(run: bytes) -> tuple[int, int]:
    """(full-width characters, kana) in a run."""
    text = re.sub(r'\{[^}]*\}', '', render(run))
    return sum(c > '\x7f' for c in text), sum('\u3041' <= c <= '\u30fa' for c in text)


def extract(data: bytes) -> dict[str, dict]:
    sectors = text_sectors(data)
    last_sector = len(data) // 2048 - 1
    entries: dict[str, dict] = {}
    for lo_sec, hi_sec in islands(sectors, last_sector):
        lo, hi = lo_sec * 2048, (hi_sec + 1) * 2048
        i = lo
        while i < hi:
            if data[i] == 0:
                i += 1
                continue
            start, wide, kana, ctrl, rare, pua = i, 0, 0, 0, 0, False
            while i < hi and data[i] != 0:
                b = data[i]
                if b == 0x08 and i + 3 < hi and data[i + 3] < 0x40:
                    i += 4                          # face/voice + expression
                elif is_lead(b) and i + 1 < hi and is_trail(data[i + 1]):
                    try:
                        ch = data[i:i + 2].decode('cp932')
                    except UnicodeDecodeError:
                        break                       # not a real character, so not dialogue
                    if 0xE000 <= ord(ch) <= 0xF8FF:
                        pua = True                  # cp932 vendor glyphs are font/data, not script
                    if not is_common(data[i], data[i + 1]):
                        rare += 1
                    if is_kana(data, i):
                        kana += 1
                    wide += 1
                    i += 2
                elif b < 0x40:
                    ctrl += 1
                    i += 1                          # inline control
                else:
                    break                           # ASCII or invalid: not dialogue
            if i < hi and data[i] == 0:
                i += 1
            # Text, not a glyph/data table: no private-use glyphs, few controls, mostly common JIS characters.
            if wide >= 2 and (kana >= 1 or wide >= 4) and not pua and ctrl < wide and rare * 2 <= wide:
                run = data[start:i]
                entries[f'{start:08X}'] = {
                    'jp': render(run),
                    'bytes': run.hex(' ').upper(),
                    'end': f'{i:08X}',
                    'wide': wide,
                    'kana': kana,
                }
            if i == start:
                i += 1
    # Second pass: short labels in NUL-separated tables that the kana rule above never sees.
    for start, (run, wide, kana) in label_tables(data, sectors).items():
        key = f'{start:08X}'
        if key in entries:
            continue            # a dialogue run already covers this offset
        entries[key] = {
            'jp': render(run),
            'bytes': run.hex(' ').upper(),
            'end': f'{start + len(run):08X}',
            'wide': wide,
            'kana': kana,
        }
    # Padded islands overlap by up to one sector: a record crossing a boundary can be parsed twice, once from its
    # true start and once as a fragment starting inside it. Keep the earlier, complete run.
    deduped: dict[str, dict] = {}
    last_end = -1
    for key in sorted(entries):
        start, end = int(key, 16), int(entries[key]['end'], 16)
        if start < last_end:
            continue
        deduped[key] = entries[key]
        last_end = end
    deduped, longer, added = edges.repair(data, deduped, INSIDE, render, count_chars)
    print(f'edges: {longer} runs given back their first characters, {added} strings found right before a run')
    regions = [(lo * 2048, (hi + 1) * 2048) for lo, hi in islands(sectors, last_sector)]
    deduped, done = refs.complete(data, deduped, CODES, render, count_chars, regions)
    print('refs: ' + ', '.join(f'{k} {n}' for k, n in done.items()))
    for entry in deduped.values():
        entry['label'] = is_label(entry['jp'])
    return deduped


def check(data: bytes, entries: dict[str, dict]) -> int:
    """No-edit round trip: decode each run's bytes and compare with the disc; runs must not overlap."""
    bad = 0
    spans = []
    for key, e in entries.items():
        start = int(key, 16)
        end = int(e['end'], 16)
        raw = bytes.fromhex(e['bytes'])
        if end != start + len(raw):
            print(f'{key}: end {e["end"]} != start + {len(raw)}')
            bad += 1
        if data[start:end] != raw:
            print(f'{key}: bytes differ from the disc')
            bad += 1
        if render(raw) != e['jp']:
            print(f'{key}: rendered text differs from "jp"')
            bad += 1
        spans.append((start, end, key))
    spans.sort()
    for (s0, e0, k0), (s1, e1, k1) in zip(spans, spans[1:]):
        if s1 < e0:
            print(f'{k0} and {k1} overlap')
            bad += 1
    print(f'{len(entries)} runs, {sum(e["wide"] for e in entries.values())} full-width chars, {bad} problems')
    return bad


def write_tsv(entries: dict[str, dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as f:
        f.write('offset\tend\tjp\n')
        for key, e in entries.items():
            f.write(f'{key}\t{e["end"]}\t{e["jp"]}\n')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--track', type=Path, default=DEFAULT_TRACK, help='Track 02 .bin')
    ap.add_argument('--out', type=Path, default=OUT, help='JSON dump')
    ap.add_argument('--tsv', action='store_true', help='also write the TSV')
    ap.add_argument('--check', action='store_true', help='only verify an existing dump against the disc')
    args = ap.parse_args()

    if args.check:
        entries = json.loads(args.out.read_text(encoding='utf-8'))['entries']
        with args.track.open('rb') as f:
            data = user_data(f.read())
        sys.exit(1 if check(data, entries) else 0)

    with args.track.open('rb') as f:
        data = user_data(f.read())
    entries = extract(data)
    doc = {
        '_doc': 'Japanese script from Track 02: dialogue runs and short label/menu tables. '
                'Keys are user-data offsets; `label` is true for a menu item/box label; '
                'see tools/text/dump_script.py.',
        'track': args.track.name,
        'frozen': '2026-12-21',
        'entries': entries,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
    if args.tsv:
        write_tsv(entries, TSV)
    print(f'{len(entries)} runs, {sum(e["wide"] for e in entries.values())} full-width chars -> {args.out}')
    bad = check(data, entries)
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
