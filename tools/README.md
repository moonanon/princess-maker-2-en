# tools/

Run with `python3 tools/...` from the repository folder. They need Pillow and read the disc in `roms/base/`. The comment at the
top of each file says what it does and how to run it.

## build.py: the whole build

Applies `src/patches/`, inserts `src/text/script-en.json`, reads the result back and stops on any fault (`build/problems.txt`;
allowed ones, each with a reason, are in `src/text/known-problems.json`). The disc goes to `build/disc/`.

- `--check`: every check, in memory; no disc is written.
- `--stress`: every line filled with dummy English at its real length, to `build/stress/`.

`game.py` holds everything that differs from game to game.

## rom/: the disc

- `disc.py`: reads and patches Track 02 by the place in its user data.
- `sector.py`: error correction of a sector (EDC and ECC).

## text/: the script

- `dump_script.py`: finds the Japanese text on the disc and writes it to `reference/text/`. Run it before the first build.
  `--check` compares every string with the disc.
- `insert.py`: puts the English lines in. `pairs.py`: text kept on the Arcade Card for lines that are too long for their place.
- `wrap.py`: the game's own line breaking. `limits.py` and `windows.py`: the window each line is shown in.
- `checks.py`: the report of all the checks. `walk.py`: reads the lines back from the patched disc. `stress.py`: the dummy English.
- `edges.py`, `refs.py`, `marks.py`: where strings begin, strings the search misses, and strings that only look like text.

## gfx/: pictures

- `unpack.py`, `pack.py`, `archive.py`: the game's compressed pictures.
- `screen.py`, `lettering.py`: put a screen together and draw English lettering on it.
