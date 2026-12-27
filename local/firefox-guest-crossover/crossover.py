"""From driver root, use only the original witness, changing its schedule."""
from hashlib import sha256
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, 'local/firefox-dialog-witness')
import stage_witness

plan = (here/'plan.md').read_bytes()
if sha256(plan).hexdigest() != 'c8cc5215ca988121548adfe25ac9a2f7dfd896ff0b7d3a7b1912134a62bbd1d1':
    raise ValueError('changed schedule')


def schedule(guest):
    line, = [s for s in plan.decode().splitlines() if s.startswith(f'{guest} ')]
    fields = line.split()[1:]
    return [({'M': 'mako', 'C': 'cua'}[arm], seed)
            for seed, order in zip(fields[::2], fields[1::2], strict=True) for arm in order]


if __name__ == '__main__':
    stage_witness.plans = [' '.join(f'{arm}:{seed}' for arm, seed in schedule(g)) for g in range(2)]
    stage_witness.build(Path(sys.argv[1]), False)
