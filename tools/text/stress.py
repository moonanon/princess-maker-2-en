"""Throwaway English for `build.py --stress` (never released, never shown to a translator; no model needed): dialogue at 2.2 letters
a Japanese character, as real English runs, labels as long as their bytes hold, with the run's offset in front where there is room and every code of the Japanese kept."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402
from text import checks, insert  # noqa: E402

LONGER = 1.1                      # letters for each byte of the Japanese, measured on the finished Princess Maker 3 and Another World
WORDS = """Wow, my mammoth wardrobe must make women swoon with wonder every warm summer morning. The baker down by the old mill
says thank you for all your hard work this month, and would you like to come again? I was only thinking about what might happen if
nobody wins the harvest festival. Quick, jump over that puzzling hedge before the guard wakes up! She studied manners, magic and
fencing until late at night. Please don't worry, father. It costs forty gold pieces, which is far too much for a wooden sword. When
the knights marched home through the snow, people waved from each window. Have you seen my brown cloak? Excuse me, young lady; the
queen would very much like a word with you.""".split()


def words(n, k):
    """About n letters of words, starting with word k."""
    out = ''
    while True:
        w = WORDS[k % len(WORDS)]
        if len(out) + len(w) + bool(out) > n:
            return out or 'Wm'[:max(1, min(n, 2))]
        out += (' ' if out else '') + w
        k += 1


def line(key, jp):
    parts, first, longer = [], True, LONGER if game.dialogue(jp) else 1
    prints = {f'{{{c:02X}}}' for c in game.PRINTS}
    pieces = re.split(r'(\{[^}]*\})', jp)
    for i, piece in enumerate(pieces):
        n = int(len(piece.encode('cp932', 'replace')) * longer)
        before, after = i > 1 and pieces[i - 1] in prints, i + 1 < len(pieces) and pieces[i + 1] in prints
        if piece and not piece.startswith('{') and (n >= 8 and (longer > 1 or before or after) or before and after):   # a name or number is a word of its own
            parts.append(' ' * before + words(n - before - after, n) + ' ' * after if n >= 8 else ' ')
            continue
        if piece.startswith('{') or not piece:
            parts.append(piece)
        elif first and n >= 16:
            parts.append(f'{key.lstrip("0")} {words(n - len(key.lstrip("0")) - 1, n)}')
            first = False
        else:
            parts.append(words(n, n))
    return ''.join(parts)


def script():
    return {e['jp']: line(k, e['jp']) for k, e in insert.dump().items() if insert.is_text(e)}
