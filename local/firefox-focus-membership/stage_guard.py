"""From the pinned driver root, into a new scratch directory."""
from pathlib import Path
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
sp.run([sys.executable, "-B", "local/firefox-guard-trace/stage_guard.py", root], check=True)
sp.run(["git", "apply", here / "membership.diff"], cwd=root, check=True)
seeds = (here / "schedule").read_text().split()
assert len(set(seeds)) == len(seeds) == 6 and all(s.isdecimal() and len(s)==4 for s in seeds)
trials = root / "local/desktop-matrix/trials.sh"
def pairs(values):
    return 'pairs="' + ' '.join('mako:'+seed for seed in values) + '"'
old = pairs(Path("local/firefox-guard-trace/schedule").read_text().split())
text = trials.read_text()
assert text.count(old) == text.count('G |E |overflow') == 1
trials.write_text(text.replace(old, pairs(seeds)).replace('G |E |overflow', 'G |E |M |C |MEnd |overflow'))
