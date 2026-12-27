"""Apply child and property links to a fresh serial stage."""
from pathlib import Path
import subprocess as sp
import sys
here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
sp.run([sys.executable, "-B", here.parent / "detail" / "stage_guard.py", root], check=True)
sp.run(["git", "apply", here / "edges.diff"], cwd=root, check=True)
trials = root / "local/desktop-matrix/trials.sh"
def pairs(folder, n):
    seeds = (folder / "schedule").read_text().split()
    assert len(set(seeds)) == len(seeds) == n and all(len(s)==4 and s.isdecimal() for s in seeds)
    return 'pairs="' + ' '.join('mako:'+seed for seed in seeds) + '"'
old = pairs(here.parent / "detail", 3)
text = trials.read_text()
assert text.count(old) == 1
trials.write_text(text.replace(old, pairs(here, 3)).replace("M |C |", "M |C |L |P |"))
