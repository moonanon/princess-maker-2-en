"""The build's gates. Every step reports what is wrong to one Report; tools/build.py stops at the end with the whole list.

  fail(gate, key, why)   stops the build unless src/text/known-problems.json allows it ("allowed": {"gate key": {"fault": what it
                         says, "reason": why that is fine}}; a line of the game stands there as a hash); a different fault at the same place is a new one
  count(what, n)         something not checked yet: stops the build when n is above the recorded number, 0 if there is none
  note(key, why)         worth a look, never stops: build/line-notes.txt

An allowed problem that no longer happens is reported, so the list shrinks. `build.py --accept REASON` writes the current
problems and counts into the file: for a baseline, never to get past a new fault."""
import collections
import hashlib
import json
import re

import game

KNOWN = game.REPO / 'src/text/known-problems.json'
BUILD = game.REPO / 'build'
JP = re.compile(r'[ぁ-ゖァ-ヺ一-鿿々ｦ-ﾟ]')
CODE = re.compile(r'\{[^}]*\}')


def listed(problem):
    """A problem's name in the file of known ones: no text of the game goes in there."""
    gate, _, key = problem.partition(' ')
    return f'{gate} {hashlib.sha256(key.encode()).hexdigest()[:16]}' if JP.search(key) else problem


class Report:
    def __init__(self):
        self.found, self.counts, self.notes = {}, {}, {}
        self.known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {'allowed': {}, 'counts': {}}

    def fail(self, gate, key, why):
        self.found.setdefault(f'{gate} {key}', why)

    def count(self, what, n):
        self.counts[what] = self.counts.get(what, 0) + n

    def note(self, key, why):
        self.notes.setdefault(key, why)

    def accept(self, reason):
        old = self.known['allowed']
        self.known = {'allowed': {k: old[k] if old.get(k, {}).get('fault') == why else {'fault': why, 'reason': reason}
                                  for k, why in sorted((listed(k), why) for k, why in self.found.items())},
                      'counts': self.counts}
        KNOWN.write_text(json.dumps(self.known, ensure_ascii=False, indent=1) + '\n')

    def finish(self, stop=True):
        """Print the result; True if the build may go on."""
        allowed, was = self.known['allowed'], self.known['counts']
        new = {k: why for k, why in self.found.items() if allowed.get(listed(k), {}).get('fault') != why}
        BUILD.mkdir(exist_ok=True)
        (BUILD / 'line-notes.txt').write_text(''.join(f'{k}\t{why}\n' for k, why in self.notes.items()))
        (BUILD / 'problems.txt').write_text(''.join(f'{k}: {why}\n' for k, why in self.found.items()))
        per = collections.Counter(k.split()[0] for k in self.found)
        print(f'checks: {len(self.found)} problems ({", ".join(f"{g} {n}" for g, n in per.most_common()) or "none"}), '
              f'{len(self.found) - len(new)} of them listed; {len(self.notes)} notes in build/line-notes.txt')
        for what, n in self.counts.items():
            print(f'  {what}: {n}' + (f' (was {was[what]}: lower it with --accept)' if n < was.get(what, n) else ''))
        gone = sorted(allowed.keys() - {listed(k) for k in self.found})
        if gone and stop:
            print(f'  {len(gone)} listed problems are fixed, take them out of {KNOWN.name}: ' + ', '.join(gone[:8]))
        over = [f'{what}: {n}, was {was.get(what, 0)}' for what, n in self.counts.items() if n > was.get(what, 0)]
        if not new and not over:
            return True
        print(f'{len(new) + len(over)} NEW PROBLEMS' + ('' if stop else ' (a test build: not stopped)'))
        for line in over + [f'{k}: {why}' for k, why in new.items()][:40 if stop else 10]:
            print('  ' + line)
        return not stop


def style(en):
    """House style a program can judge, on text without its codes."""
    bad = []
    if re.search(r'\.{4,}', en) and re.search(r'[A-Za-z]', en) or re.search(r'\.{7,}', en):
        bad.append('more than three dots')
    if re.search(r'\.\.\.!(?!\?)', en):
        bad.append('"...!"')
    if re.match(r'\W*\.\.\.\s*[A-Za-z][^.?!]*!', en):
        bad.append('leading "..." before "!"')
    if re.search(r'[~*]', en):
        bad.append('tilde or asterisk')
    return bad


def line(report, key, jp, en):
    """Gates on one line of English against its Japanese."""
    text = CODE.sub('', en)
    if not text.strip():
        if CODE.sub('', jp).strip('　 ・日「」'):            # a dot between names, the 日 after a date or a speech mark may go
            report.fail('empty', key, 'no English')
        return
    if JP.search(text):
        report.fail('source', key, 'Japanese in the English')
    odd = sorted({c for c in text if not 0x20 <= ord(c) < 0x7F or c in game.FORBIDDEN})
    if odd:
        report.fail('glyph', key, 'cannot be drawn: ' + ' '.join(odd))
    free = {f'{{{c:02X}}}' for c in game.LAYOUT}
    want, got = (collections.Counter(c for c in CODE.findall(s) if c not in free) for s in (jp, en))
    if want != got:
        report.fail('markers', key, f'codes missing {dict(want - got)}, added {dict(got - want)}')
    if faults := style(re.sub(r' \.+ ', ' ', text) if '‥‥' in jp or jp.endswith('‥{00}') else text):     # ‥‥: a row of dots up to a number
        report.fail('style', key, '; '.join(faults))
