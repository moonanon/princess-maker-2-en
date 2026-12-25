"""Everything that belongs to this game alone. The other tools are shared with the sister repo (Princess Maker 1 and 2 on PC
Engine CD print text with the same family of code): to port, copy tools/ and rewrite this file and src/patches/."""
import re
from pathlib import Path

from text.marks import Marks

REPO = Path(__file__).resolve().parents[1]
NAME = 'Princess Maker 2 (Japan)'
BASE = REPO / 'roms/base'
CUE = BASE / f'{NAME}.cue'
TRACK = f'{NAME} (Track 02).bin'
MD5 = 'b62e680d7816fcd80ed7cbc207088d3e'            # Track 02
OUT = REPO / 'build/disc'
BUILT = OUT / CUE.name

BOOT = (0x70800, 0x71800)                          # boot sectors with the notice the System Card checks: never written

# --- text -------------------------------------------------------------------------------------------------------------
# Codes longer than one byte: {code: bytes in all}, the table at $36F2
LENS = {0x01: 2, 0x02: 2, 0x03: 2, 0x04: 2, 0x05: 2, 0x07: 2, 0x08: 4, 0x0E: 5}
NEWLINE, PAGE = 0x0D, 0x06
# Codes that print something, at their widest (px): 18 and 19 numbers (five digits of 6 px, as `number` in vwf.s counts them; full-width
# only after Japanese), 1A daughter, 1B father (8 letters of 6 px), 1C another name or item
PRINTS = {0x18: 30, 0x19: 30, 0x1A: 48, 0x1B: 48, 0x1C: 117}
# The engine breaks a printed name at its spaces: the widest there is. Paintings (205 px) and dishes (289) are wider, in the contests only
NAMES = {0x1C: b'Two-Handed Iron Sword'}
PAD = 0x1D                                         # prints nothing: fills a run up to its length
PAIRS = 60                                         # letter codes from A0 on (tools/text/pairs.py, src/patches/vwf.s)
# Empty stretches of the Arcade Card's copy of the disc, in two 64 KB banks of the card: stored text (tools/text/pairs.py)
STORE = [(0x24D800, 0x24F000), (0x25A000, 0x25B000), (0x25C800, 0x25D800), (0x25D800, 0x25E000), (0x269800, 0x26A000), (0x26B800, 0x26D000)]
WORDS = True                                       # the engine moves a whole word to the next row (src/patches/vwf.s, word): no space in a pair code
APART = True                                       # two strings may share a row: a space after a sentence (insert.apart)
LAYOUT = {0x0D}                                    # codes the English may use more or less often than the Japanese
FORBIDDEN = '{|}~' + '[\\]^_`'                     # no glyph; the cells of a typed name's marks (names.s)
WRAP, EDGE = 'own', 0                              # how the engine breaks a line (tools/text/wrap.py)
LINE = 16                                          # px a newline costs in the Latin font: 15 in the original, 16 in 01-vwf.py
# The print loop: `lda ($0E)` at $3424. info: window width ($4C/$4D) and height ($4E), font ($3894), indent flag ($56)
TEXT_HOOK = 'fetch=3424 sig=b20e ptr=200e x=2050 y=2052 info=204c,204d,204e,3894,2056 skip=4ec3'


def window(info):
    """(width px, rows) of a logged string, None where the engine does not say."""
    lo, hi, height, _, _ = info
    return lo + 256 * hi or None, height // LINE or None


def dialogue(jp):
    return '「' in jp or '{08:' in jp


def menus(read, entries):
    """[(offset of the frame, (x, y, width, height) in tiles, [(offset, Japanese) of each item])] of every menu; entries: {offset: run}.
    The frame stands in front of the first item: x, y, w, h, 0, 0, 0, 0, 01."""
    out = []
    for at, e in sorted(entries.items()):
        frame = read(at - 8, 8) if e['jp'].startswith('{01}') else b''
        if frame[4:] != bytes(4) or not frame[2] or not frame[3]:
            continue
        items = []
        while at in entries and len(items) < (frame[3] * 8 - 8) // 13:       # 13 px a row
            items.append((at, entries[at]['jp']))
            at += len(bytes.fromhex(entries[at]['bytes']))
        out.append((items[0][0] - 8, tuple(frame[:4]), items))
    return out


# Classes, jobs and rests of the schedule: a scrolling list of 96 px (seen in play) names them besides the talk box that windows.py finds.
PLANS = (0x1EB6ED, 0x1EB71F, 0x1EB761, 0x1EB78D, 0x1EB7AF, 0x1EB7CB, 0x1EB7FF, 0x1EB82B, 0x1EB863, 0x1EB887,
         0x1EBB14, 0x1EBB32, 0x1EBB56, 0x1EBB6C, 0x1EBB8E, 0x1EBBA8, 0x1EBBC6, 0x1EBBF2, 0x1EBC1A, 0x1EBC3C, 0x1EBC62, 0x1EBC84, 0x1EBCA8, 0x1EBCCA, 0x1EBD06,
         0x1EC0C5, 0x1EC0F7, 0x1EC127, 0x1EC161, 0x1EC179)
# The report after the ending (0x7B2800) prints from x 58 on a page of 320, at $A74D and $A77C: "Top Lesson ....", and right behind it the lesson.
REPORT = 120                                       # px left behind the wider of the two labels, rounded down
# Lines that look like speech and that nothing prints. A piece of code ends inside its last sector, and the rest of that sector still
# holds what the one before it held, 0x800 back (the first row; the 0xA38000 ones belong to no screen at all). No code names the
# addresses of the others: a day of housework made for an older library ($4411, $442C), two rows of the makers' test menu, a signpost, leftovers.
UNPRINTED = {0x1D37FC, 0x1E17E6, 0x33FFE3, 0x346FD3, 0x3CDFDF, 0x3E57C0, 0x3ED79F, 0x3F1FC5, 0x3F3FE2, 0x3F9FBC, 0x3FE7C7, 0x4027F5, 0x56F4B2, 0x5815DB, 0x5B97EC,
             0x6897EC, 0x68BFB7, 0x6907E2, 0x6F6FBC, 0x7A2117, 0xA38471, 0xA38C71, 0xA3C7DE, 0xA3EFB3,
             0x1D3802, 0x1D3C41, 0x1E39D0, 0x1EE200, 0x1EE213, 0x24A1A8, 0x24A232, 0x24A277, 0x24A292, 0x346436, 0x3EB603, 0x3F62A5, 0x3F62EB, 0x55E09F}
# The same leftovers where a line is cut in the middle; the
# second row stands behind the last table of its piece, a few bytes on from the copy
UNPRINTED |= {0x1AF586, 0x1C425E, 0x1ED2BC, 0x3E50FF, 0x3EC6A2, 0x3F0FDE, 0x4024A5, 0x5615F9, 0x5655C1, 0x5674ED, 0x5694C6, 0x56B4CE, 0x56D5C7, 0x575526, 0x579481,
              0x57B4D2, 0x57D5E1, 0x583573, 0x5894E5, 0x58B4EF, 0x58D44E, *range(0x5937E8, 0x5A3800, 0x2000), 0x5936A8, 0x599647, 0x59D6D7, 0x59F6E1, 0x5A1682, 0x5A3682,
              0x5A5616, 0x5B53C4, 0x5B77F8, 0x5B97E2, 0x624D3C, 0x78F755, 0x78F7F4, 0x7927F3, 0x7940A2, 0x7947F8, 0x79A106, 0x79E0F6, 0x79C145, 0x79C7F2, 0x7A60C9,
              0x3272ED, 0x346EF8, 0x3E7984, 0x3F9E6C, 0x24A171}
# Whole lines whose neighbours the code names one by one, and these not: messages for the console's own save memory (only the memory card's
# are used), "Set up camp?" of the four quests; and the names the program itself is stored with, before a new game puts in the player's
UNPRINTED |= {0x1E3FC4, 0x1E405D, 0x1E4087, 0x1E40C9, 0x5502FE, 0x5542FE, 0x5582FE, 0x55C2FE, 0x7D009, 0x7D01C}
# Words the code picks from a table and puts into a line through code 1C, (first, last + 1): (px, rows). Her letter ($C190-$C282 of 0x78B800): lessons, jobs,
# people and what she might become, as wide as PRINTS counts a 1C. The bridegroom ($A2B2 of 0x78F800): five pieces copied one behind the
# other to $A587, 80 bytes, and printed as one 1C at the end of a line of 272x4: his nature, his trade, "and", a second trait, the end.
SPLICED = {(0x78F0C6, 0x78F754): (117, 1), (0x78FB2D, 0x78FC06): (120, 1), (0x5B5D64, 0x5B5D65): (144, 2),      # the last: the egg behind "3000 G"
           (0x3E16A7, 0x3E16A8): (184, 3)}                                                  # no word: window 28, opened at $A215, and again in a way windows.py loses


def boxes(read, entries):
    """{offset: [(width, rows)]} read from the disc: the menus, and the labels of the gauges, whose addresses the code puts at $59, $5B ...
    for $7F2A: a label is drawn at x 3, its number at x 52. Other windows: tools/text/windows.py."""
    out = {at: [(w * 8 - 16, 1)] for _, (_, _, w, _), items in menus(read, entries) for at, _ in items}
    for disc, cpu, size, _ in screen_code(read):
        for m in re.finditer(rb'\xa9(.)\x85([\x59\x5b\x5d\x5f\x61\x63])\xa9(.)\x85([\x5a\x5c\x5e\x60\x62\x64])', read(disc, size), re.S):
            at = disc + (m[1][0] | m[3][0] << 8) - cpu
            if m[4][0] == m[2][0] + 1 and at in entries:
                out.setdefault(at, [(48, 1)])
    out.update({at: [(96, 2)] for at in PLANS})
    out.update({at: [box] for (lo, hi), box in SPLICED.items() for at in entries if lo <= at < hi})
    out.update({at: [(REPORT, 1)] for at in range(0x7B3721, 0x7B3899, 15)})
    out.update({at: [(320, 1)] for at in entries if 0x7B3B8A <= at < 0x7B4800})                 # the staff roll: one line each, the whole screen
    return out



# --- windows read from the code (tools/text/windows.py) ---------------------------------------------------------------
# open: A = number of the window ($4D06 clears the screen first, $4D83 does not); raw: $F8 points at the window itself
FLOW = {'open': {0x4D06, 0x4D83}, 'raw': {0x3F42, 0x3F66}, 'print': {0x4CE7, 0x341C, 0x3420}, 'table': 0x5316, 'windows': 30,
        'load': {0x3F8B}}                          # reads sectors from the CD: $F8 points at four bytes (sector, count), the code goes on behind them
# The ending puts a library of its own at $5000 (disc 0x6E7800) and loads the scenes in pieces of 8 KB at $8000;
# $A01F opens window 8 and calls their second half at $9000
ENDINGS = 0x6E7000
ENDING = {'open': {0x5003, 0x5009}, 'raw': {0x3F17, 0x3F3B, 0x3F42, 0x3F66}, 'print': {0x5000, 0x341C, 0x3420}, 'table': 0x552E, 'windows': 13, 'library': 0x6E7800}
SCREENS_AT = (0x7B76A, 164)                        # the table at $846A


def screen_code(read):
    """(disc offset, CPU address, bytes, changes to FLOW) of every piece of code that prints."""
    out = {}
    for n in range(SCREENS_AT[1]):
        sector, _, size = int.from_bytes(read(SCREENS_AT[0] + 4 * n, 2), 'little'), 0, read(SCREENS_AT[0] + 4 * n + 3, 1)[0]
        if size:
            out[(sector + 0xE1) * 2048] = size * 2048
    out = [(at, 0xA000, size, ENDING if at >= ENDINGS and at != 0x6F6000 else {}) for at, size in sorted(out.items())]    # 6F6000: her death
    out += [(at, 0x8000, 0x2000, {**ENDING, 'entered': {0x9000: 8}}) for at in (0x6E8000, *range(0x6F7800, 0x78B800, 0x2000))]
    out += [(0x77300, 0x4000, 0x6000, {}), (0x24A000, 0x8000, 0x800, {}), (0x7B2800, 0xA000, 0x2000, ENDING)]     # resident; a day of housework; the credits
    return out + [(0x78F800, 0xA000, 0x3000, ENDING)] + [(at, 0xA000, 0x2000, ENDING) for at in range(0x792800, 0x7A6800, 0x2000)]


def piece_flow(read, disc, cpu, size):
    """More of FLOW for one piece: the four quests print on the map through a library of their own (disc 0x549000, $8000), called by a row of
    short routines: the first opens its one window (144x64 at $8092), the third prints."""
    m = re.search(rb'\x62\x80.\xa9\x01\x80.\xa9\x02\x80', read(disc, size), re.S) if 0x54F800 <= disc < 0x55F800 else None
    if disc == 0x1C4800:
        return {'data': range(0xAD20, 0xAD38)}               # numbers in front of the routine at $AD38, no code
    return {'fixed': {cpu + m.start(): (144, 64)}, 'print': FLOW['print'] | {cpu + m.start() + 7}} if m else {}


def resident(read, flow):
    """[(CPU address, bytes)] of the code that stays in memory; the first that has an address wins."""
    fixed = [(0x5000, read(flow['library'], 0x800))] if 'library' in flow else []
    return fixed + [(0x4000, read(0x77300, 0x2000)), (0x3000, read(0x72800, 0x1000))]


FIELDS = {'typed names': ('8 letters', '17 bytes at $420B (daughter) and $421C (father): 8 full-width characters and 00')}


# --- memory -----------------------------------------------------------------------------------------------------------
# Where the disc's bytes stay in RAM, so refresh.py can bring an old state up to date: (disc offset, length, field, offset)
CACHE = (0x7D800, 0x200000, 'mapper.ram', 0)       # copied whole at power-on
RESIDENT = [(0x72800, 0x1000, 'memoryManager.workRam', 0x1000),    # code with its variables: only bytes the build changes
            (0x73800, 0x4000, 'cdrom.cdromRam', 0xC000), (0x77300, 0x4000, 'cdrom.cdromRam', 0)]      # with the item names and effects
CPU = {0x3000: 0x72800, 0x4000: 0x77300, 0x6000: 0x73800}           # CPU page -> disc offset: kernel, text library (bank $86)

# --- the drive --------------------------------------------------------------------------------------------------------
ROUTES = {
    'newgame': ('down i none none', 'from the title menu: the family-name screen'),
    'town': ('up left i none none', 'from the HUD: the town prompt'),
    # Shops, from the HUD, at --every 90
    'weapons': ('town i none none none', 'weapon shop: greeting and menu'),
    'tailor': ('town down i none none none', 'tailor: greeting and menu'),
    'eatery': ('town down*2 i none none none', 'eatery: greeting and menu'),
    'general': ('town down*3 i none none none i none none', 'general store: greeting and menu (buy, sell, leave)'),
    'church': ('town down*4 i none none none', 'church: greeting'),
    'clinic': ('town down*5 i none none none', 'clinic: greeting (sends a healthy girl away)'),
    'buy': ('i none none i none none i none none i none none', 'from a shop menu: list, comment, price, buy the first item'),
    'too-dear': ('i none none right*5 none i none none i none none i none none', 'from the weapon shop menu, 500 G: the 1200 G sword'),
    # From the HUD, whose cursor stands on Schedule, at --every 60
    'plan': ('none i none*5', 'the schedule: what to do with her (train, work, quest, day off)'),
    'agree': ('i none*4 i none*4 i none*5 i none*3 i none*5', 'from that menu: the first entry, into the schedule, carry it out'),
    'days': (' '.join(['i none none'] * 14), 'the month begins: food costs, the teacher or master, the first days'),
    'stats': ('up up left i none', 'from the HUD: the status screen'),
}
# Every screen is a piece of code the game loads and runs by number and entry ($83D7, bank $82; table at $846A: sector + E1, number of
# sectors). FORCE: buttons from the HUD to the settings icon, and the two operands there that name its screen. drive.py --run
FORCE = ('up right right i', 0x4722, 0x4726)
SCREENS = {
    'birthday': ('17', 'her birthday'),
    'birthday-gift': ('17:1', 'the second entry of the same'),
    'town': ('12', 'the town'),
    'castle': ('13', 'the castle'),
    'festival': ('1a', 'the harvest festival, choice of event'),
    'art': ('25', 'the art contest'),
    'dance': ('26', 'the dance party'),
    'cooking': ('27', 'the cooking contest'),
    'tournament': ('28', 'the tournament'),
    'trip': ('3d', "the warrior's trip"),
    'fortune': ('65', 'the fortune-teller calls'),
    'dragon': ('7b', 'the old dragon'),
    'demon': ('7c', 'the demon in his cave'),
    'ruins': ('7d', 'the dragon at the ruins'),
    'ending': ('a1', 'the ending from her 18th birthday on'),
    'debug': ('15', "the makers' own test menu: gold, a month or a year on, hidden values, conditions of events"),
}
CHEATS = {'wide-names': (','.join(f'{at + i:x}={b}' for at in (0x420B, 0x421C) for i, b in enumerate(b'\x82\x76' * 8 + b'\0')),
                         'both names as wide as they can be'),
          'named': (','.join(f'{at + i:x}={b}' for at, name in ((0x420B, 'Olive'), (0x421C, 'Hart'))
                             for i, b in enumerate(''.join(chr(ord(c) + 0xFEE0) for c in name).encode('cp932') + b'\0')),
                    'names in the letters the entry screen types: the test states hold a girl named in kana')}
RUNS = {
    'boot-names': ('run none*41 i none*7 i none*4 newgame none*3 i up i none*5', '--every 60 --wait 600'),
    'boot-drama': ('run none*41 i none*7 i none*4 up none i none*28 i none*4', '--every 60 --wait 600'),       # only from power-on: see MUST
}
# What a run has to print, or it fails (playall.py). The Mini Drama fell into the game itself at its first subtitle, from power-on only:
# a savestate of the title menu is past the loader that wrote into its code
MUST = {'boot-drama': 'brought to you by Micro Cabin'}
# Played by playall.py from a state, name: (state, words, options). They begin by leaving the open screen.
SHOP = '--every 90'
TALK = ' '.join(['none*4 i'] * 24)
SCENES = {
    'setup': ('menu', 'newgame none*3 i up i none*5 i up i none*6 i none i none*6 right i none i none*6 i none i none*6 i none i none*6', ''),
    'class-days': ('hud-en', 'plan agree days ' + 'i none none ' * 30, '--cheat named'),
    'job-days': ('hud-en', 'plan down agree days', ''),
    'status': ('hud-en', 'stats none none ii none none', ''),
    'shop-weapons': ('hud-en', 'weapons buy ii ii none', SHOP),
    'shop-too-dear': ('hud-en', 'weapons too-dear ii ii ' + 'i none none ' * 10, SHOP + ' --cheat named'),
    'shop-tailor': ('hud-en', 'tailor buy ii ii none', SHOP),
    'shop-eatery': ('hud-en', 'eatery buy ii ii none', SHOP),
    'shop-general': ('hud-en', 'general buy ii ii none', SHOP),
    'shop-church': ('hud-en', 'church i none none i none none', SHOP),
    'shop-clinic': ('hud-en', 'clinic i none none i none none', SHOP),
    # Screens the game is made to run (SCREENS): every page of ours must survive them
    'run-ending': ('hud-en', ' '.join(['none*4 i'] * 110), '--run ending --cheat named'),
    'run-birthday': ('hud-en', TALK, '--run birthday'),
    'run-art': ('painted', TALK, '--run art'),
    'run-dance': ('hud-en', TALK, '--run dance'),
    'run-cooking': ('hud-en', TALK, '--run cooking'),
    'quest-fight': ('trip-meet', ' '.join(['i none*2'] * 80), ''),                     # on the quest map: a traveler, a merchant, a fight with a condor
    'run-trip': ('hud-en', 'none*4 i none*12 run none*3 i none*8 i none*8 right*8 ' + TALK, '--run trip'),
    'run-fortune': ('hud-en', TALK, '--run fortune'),
    'run-dragon': ('hud-en', TALK, '--run dragon'),
    'run-demon': ('hud-en', TALK, '--run demon'),
    'run-ruins': ('hud-en', TALK, '--run ruins'),
}

# --- measured ---------------------------------------------------------------------------------------------------------
MESSAGE = (144, 4)                                 # the box beside the portrait: $4C = 144, $4E = 64


def widths(read):
    """Advance of the single bytes from 20 on, from the table on the disc (src/patches/vwf.s, wtab)."""
    return [*read(0x73800 + 0x7C3B - 0x6000, 91)] + [8] * 133


# tools/text/wrap.py --test: (string hex, window, (widest row, rows)) from text.log
MEASURED = [
    ('456174657279', 96, (34, 1)),
    ('526577696e642020', 144, (40, 1)),
    ('496e746f20746f776e2077697468206865722e0d576865726520746f3f2020', 176, (95, 2)),
]
TAKEN = None
# Where src/patches/01-vwf.py puts code and tables, (first, last, bank, disc offset): playall.py fails a run in which the game writes there
OURS = [(0x7137, 0x7176, 0x86, 0x74937), (0x77BB, 0x7C37, 0x86, 0x74FBB), (0x7C3B, 0x7CCC, 0x86, 0x7543B), (0x342E, 0x3430, 0xF8, 0x72C2E), (0x348B, 0x34A7, 0xF8, 0x72C8B), (0x3591, 0x35AB, 0xF8, 0x72D91),
        (0x35FB, 0x3619, 0xF8, 0x72DFB), (0x3712, 0x37C7, 0xF8, 0x72F12), (0x37FB, 0x3834, 0xF8, 0x72FFB),
        (0x343D, 0x343D, 0xF8, 0x72C3D), (0x3450, 0x3466, 0xF8, 0x72C50), (0x4E40, 0x4EC1, 0x80, 0x78140)]

# Runs of the dump that only look like text (tools/text/insert.py, is_text), and short ones that are text all the same.
COVERED = [(0x1EABB3, 0x1EAE42)]                   # text there is a stray copy under the code of the Mini Drama's subtitles (09-drama.py)
# Tables, leftovers and code: never written over
SCRAPS = Marks('''
    0801f12e58 089b315c5b 14136eaf26 1e97c65b8a 1efa1ace28 2becea1482 2ce005560b 46b255d3a8 4c6e352080 51bb4f936d 5524d032f4
    5e484a8001 606a530b4b 6411f2c2e0 65cae6899d 7a58ad0bbf 875d089a7e 8af290bd4f 8cc8428c76 96c70785f7 9e14d47a73 b1dc5f5687
    b3d1968443 c259bb9f26 c87fea3961 ccf446b4c7 d415e43082 da694ad006 dc55cf5956 e1cbc982eb eb95ffb3b3 ee25c86b2c f448b1ea27
    f46253e1ca''')
# Text without a kana or kanji: growls, silence, units, names in Latin letters, a name behind an opening quote
LINES = Marks('''
    005d8c61ec 13cfb03384 1b76cabf64 1d28dbb4a5 244abab79c 2480ebf135 25189a7ef8 2b7d3c5580 3a09952f98 3d2cba1f4b 3dfa779cce
    40d8c0d314 4636d7afff 5451766eb6 5754a488bc 57eea3ec95 5b17df8ccf 5c6305e498 5db093d58a 667bc50501 69d4269137 6c70ea5e3a
    6e81e99025 6ee58a6c85 715852c625 719b278988 74d3a70517 82f6eef3c6 8ccae43870 8ecb42b9a7 99404bff60 a9ce337274 b146ec11fc
    bc02158c29 bdf6a0e776 c438527e7e d25e3dd325 d46b854816 d4c1748553 dbd4e18745 e06d1b88a5 e48964d0f2 eaadc6df7c ed058a5a70
    ee562a975d f817e969a6''')
# Lines whose first character is the end of the code or data before them, or a pointer (insert.py); where two are, both forms
HEADS = Marks('''
    12ed4dfe1a 29ad0c4b2c 2a3ac05a0e 31c674841a 3e04709086 4c86359535 5fc732a85d 68452d69c1 794834c355 8c2e6adf7b a57f7607f4
    b2fa578a71 d53c9d8d60 f09361fd9e f1ed5dad51''')
# {disc offset: bytes} of strings the dump missed: half-width letters, or text behind the bytes of a window, a table or code
EXTRA = {0x7ACE5: 7, 0x1B0D72: 7, 0x1B0D79: 7, 0x1B0D80: 7, 0x1B0D87: 7, 0x1B0D8E: 7, 0x1E0859: 3, 0x1E085C: 5, 0x1E1109: 3,
         0x1E110C: 3, 0xA38471: 71, 0xA38C71: 71, 0x1E3E2A: 33, 0x56F4B2: 45, 0x5815DB: 46, 0x62497A: 82, 0x6F670A: 178, 0x1D2266: 18,
         0x32D001: 43, 0x3850B2: 29, 0x3CD9D9: 5, 0x3DDA8E: 7, 0x5A4E16: 9, 0x5A5616: 9, 0x623D43: 21, 0x6243C1: 21, 0x62453C: 11}
PINNED = {}                                        # codes the game itself writes into a line (pairs.py)
