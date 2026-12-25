"""The window each line is printed in: (width in px, rows). Nothing is typed in from a screenshot. In this order:

  1. read from the disc, where the game keeps the window next to the text (game.boxes);
  2. src/text/windows-code.json: the window that is open where the game's code prints the line (tools/text/windows.py --write), for
     this copy of the line on the disc; {offset: [[width, rows]]};
  3. src/text/windows-seen.json: what the engine's own window variables held when the original game printed the line
     (recorded while the original is played);
  4. lines nothing prints (game.UNPRINTED);
  5. dialogue nobody has seen yet: the usual message window (game.MESSAGE). A guess, and counted as one by the build.

    python3 -I tools/text/limits.py            # how much of the script has a known window, and the fixed fields (game.FIELDS)"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402

SEEN = game.REPO / 'src/text/windows-seen.json'
CODE = game.REPO / 'src/text/windows-code.json'


def finder(read, entries):
    """-> window(jp, offsets of its copies) -> ([(width, rows)], known for certain)."""
    boxes = game.boxes(read, {int(k, 16): e for k, e in entries.items()})
    seen = json.loads(SEEN.read_text()) if SEEN.exists() else {}
    code = json.loads(CODE.read_text()) if CODE.exists() else {}

    def window(jp, offs):
        wins = {b for o in offs for b in boxes.get(o, [])} | {tuple(w) for o in offs for w in code.get(f'{o:08X}', [])} | {tuple(w) for k in (jp, *(f'{o:08X}' for o in offs)) for w in seen.get(k, []) if w[0]}
        if wins:
            return sorted(wins, key=str), True
        if all(o in getattr(game, 'UNPRINTED', ()) for o in offs):
            return [game.MESSAGE], True                      # it never shows; fitted to the usual window so that it stays valid
        return ([game.MESSAGE], False) if game.dialogue(jp) and game.MESSAGE else ([], False)
    return window


def main():
    from rom.disc import Disc
    from text import insert
    entries, by_jp = insert.dump(), {}
    for k, e in entries.items():
        if insert.is_text(e):
            by_jp.setdefault(e['jp'], []).append(int(k, 16))
    window, kinds, sizes = finder(Disc.original().read, entries), collections.Counter(), collections.Counter()
    for jp, offs in by_jp.items():
        wins, sure = window(jp, offs)
        kinds['never printed' if all(o in getattr(game, 'UNPRINTED', ()) for o in offs) else 'known' if sure else 'guessed' if wins else 'unknown: held to the width of the Japanese'] += 1
        sizes.update(wins if sure else [])
    print(f'{len(by_jp)} lines: ' + ', '.join(f'{k} {n}' for k, n in kinds.most_common()))
    print('windows: ' + ', '.join(f'{w}x{r} rows ({n})' for (w, r), n in sizes.most_common()))
    for name, (limit, what) in game.FIELDS.items():
        print(f'{name}: {limit} {what}')


if __name__ == '__main__':
    main()
