"""The staff roll and the name on the final report: centred by width (roll.s). Their text is in script-en.json like any other."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
AT, CPU, ROOM = 0x7B30A6, 0xA8A6, 0xA948 - 0xA8A6              # the original's centring and its count of characters


def apply(disc):
    spec = importlib.util.spec_from_file_location('names', HERE / '02-names.py')
    names = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(names)
    kernel = names.names_of_kernel()
    code, _ = names.assemble('roll.s', {n: kernel[n] for n in ('latin', 'wtab')}, CPU, ROOM)
    disc.patch(AT, code + b'\xea' * (ROOM - len(code)), expect=bytes.fromhex('82443b86f8ad9538'))
    print(f'staff roll: {len(code)} of {ROOM} bytes')
