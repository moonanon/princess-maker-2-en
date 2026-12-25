# Princess Maker 2, English Patch

An English translation of *Princess Maker 2* for the PC Engine CD, the 1995 console version of Gainax's classic, with
its voiced openings and its audio drama subtitled.

This repository holds the source: the patch code, the English script, the English font and the tools that patch
**your own copy** of the game. It does not contain the game. BPS patches are available in
[releases](https://github.com/moonanon/princess-maker-2-en/releases).

The script is localized rather than translated word for word: it aims to read the way a good English release from the
mid-90s would, with natural dialogue, each character's own voice, and short menu words, while keeping the meaning, the
jokes and the tone of the Japanese. It was translated from scratch from the Japanese of this version and uses nothing
from any earlier English version. The text is drawn in a new variable-width font, and the menus, status screens and
other text drawn as graphics are redrawn in English.

Issue reports are welcome, whether it's a bug or a line that reads awkwardly.

# About the Game

*Princess Maker 2* came out for Japanese computers in 1993 and is the one most English-speaking fans know. An unreleased beta
for this game was their first *Princess Maker*, and for many it was their first raising game of any kind. It's still the
best loved and best known game in the series and genre, and its influence lives on.

This is a 1995 port to the PC Engine CD, and the CD was put to good use with the following additions:

- **A voiced opening.** The war with the Demon King is narrated and acted, music and all, for about three minutes.
- **Ten more openings after it.** The guardian god who brings your daughter down from Heaven depends on her birthday, and
  each of the ten has a voiced scene of their own.
- **A very cute audio drama.** "My First Big Thrill: A Night All Alone" is on the title menu, a fourteen-minute radio play. Your
  daughter sets out on her very first quest, takes a wrong turn, and has to pitch a tent by herself in the snow.
  Aya Hisakawa plays the daughter. The audio drama is subtitled here.

It's a port of the original PC-98 game, so you get the original pixel art, without the divisive redrawn graphics of the
later *Refine* version.

The story is that the Demon King's armies fall on a city that has grown rich, lazy and wicked, and a wandering swordsman
saves it by beating the Demon King in single combat. A year later, on a night full of stars, Heaven hands that hero a
ten-year-old girl to raise as his own. The hero is you. With Cube, your very proper butler, you have eight years to
choose her lessons, her jobs, her clothes, her dinners and her quests, and what you choose decides who she turns out to
be. She might become a general, a farmer, a jester, the wife of a dragon, or, if you're very good at this, a princess.

## Screenshots

| | |
| --- | --- |
| ![The main screen](docs/screenshots/main.png) | ![Talking with her](docs/screenshots/talk.png) |
| ![The schedule](docs/screenshots/schedule.png) | ![Her status page](docs/screenshots/status.png) |
| ![A quest](docs/screenshots/quest.png) | ![The harvest festival](docs/screenshots/festival.png) |
| ![The opening, subtitled](docs/screenshots/opening.png) | ![The Mini Drama, subtitled](docs/screenshots/drama.png) |

### A few lines

> **Leftall, the fighting master:** I'm the master of this dojo. The name's All. Left All. Call me Leftall.

> **Cube, the butler:** What are you doing to the young mistress, you brute?!

> **A young dragon:** Say what you like. A dragon saves up while he's young, so that he can be happy when he's old.

> **An unlucky bandit:** Hmph, all bark and no bite... Wait, those are nice clothes she's got. Her folks must have money.

> **Your daughter:** I'm glad I got stronger, but my arms are getting so muscly, it's embarrassing.

> **Your daughter, in the Mini Drama:** I bet even dragons don't scare Papa.

## How to play

Underneath the cute graphics this is a game about managing numbers, and it's hard to be good at everything. Pick a few
stats that go together and build on those, and keep an eye on the rest.

**The loop.** Each month you plan three parts of ten days: lessons, jobs, quests or time off. Jobs earn the gold that
pays for lessons, and lessons make her better at jobs and contests. Around that come birthdays, visitors, trips to the
castle, and the harvest festival every October, where she can fight, dance, cook or paint for a prize.

**Watch her stress.** Work her too hard and she'll fall ill or start to misbehave. Rest, a little pocket money or a trip to
the sea will help, and so will talking to her.

**You will mess up**, and that's part of it. Save often, see where she ends up, and try again. There are dozens of
endings.

## Applying the patch

You'll need your own dump of the game, *Princess Maker 2 (Japan)*, as a `.cue` with its 22 `.bin` tracks, and a BPS
patcher like [Flips](https://github.com/Alcaro/Flips). The patch only changes Track 02 (304,598,112 bytes, md5
`b62e680d7816fcd80ed7cbc207088d3e`).

Grab the `.bps` file from the [latest release](https://github.com/moonanon/princess-maker-2-en/releases/latest), open it in
Flips and pick your Track 02. Save the result under the same file name in a new folder, next to copies of the `.cue` and the
other tracks, and open the `.cue`. If Flips says the patch isn't intended for your file, you've got a different version of
the game or a bad dump.

**You need an Arcade Card.** The original game runs without one, but the English text is kept in the card's memory. In an
emulator, choose the Arcade CD-ROM² system or the Arcade Card in the settings.

## Building the patched disc

You need the dump described above, Python 3.10 or newer, and `ca65` and `ld65` from [cc65](https://cc65.github.io/).

Clone the repository, put your dump in `roms/base/` as `Princess Maker 2 (Japan).cue` with its tracks, then run in the
repository folder:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python tools/text/dump_script.py
    .venv/bin/python tools/build.py

The finished disc is written to `build/disc/`, ready to play. Windows is untested.

## Known issues

- The Mini Drama on the title menu has no written script in the game. Its subtitles were translated from a transcript made
  with speech recognition software. Any assistance here would be greatly appreciated!

## AI disclosure

AI was used to make this translation. It translated the script from the Japanese, with direction and corrections by a human
editor. It also helped with the reverse engineering: the patch code, the redrawn lettering, the build tools, and additional
tooling.

## What is where

| Path | What |
| --- | --- |
| `src/patches/` | The translation, one module per concern, applied in name order. |
| `src/text/` | The English script and the subtitles of the openings and the Mini Drama. |
| `src/font/` | The English variable-width font and the lettering font. |
| `tools/` | Building, script dumping and graphics tools (see [`tools/README.md`](tools/README.md)). |

## Credits

The lettering is [Crimson Pro](src/font/OFL-CrimsonPro.txt) (SIL Open Font License).

*Princess Maker 2* © Gainax, Micro Cabin, NEC Home Electronics. This is an unofficial fan translation, not affiliated with
or endorsed by the rights holders. Never distribute the disc image, original or patched.
