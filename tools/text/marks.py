"""Strings of the original game that the tools must know again, kept as hashes: Marks('1a2b3c4d ...'); `text in marks`.
`python3 -I tools/text/marks.py TEXT...` prints the hash of a string written as in the dump."""
import hashlib
import sys


def mark(text):
    return hashlib.sha1(text.encode()).hexdigest()[:10]


class Marks:
    def __init__(self, hashes):
        self.hashes = set(hashes.split())

    def __contains__(self, text):
        return mark(text) in self.hashes


if __name__ == '__main__':
    print(*map(mark, sys.argv[1:]), sep='\n')
