"""From driver root, with a new absolute path in scratch."""
import sys
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
prior = Path("local/firefox-reliability-set")
sys.path.insert(0, str(prior))
from stage import stage, matrix, replace

root = Path(sys.argv[1]).resolve()
stage(root)
linux = root / "platform/linux"
(linux / "original.c").write_bytes((linux / "driver.c").read_bytes())
subprocess.run(["git", "apply", here / "guard.diff"], cwd=root, check=True)
seeds = (here / "schedule").read_text().split()
assert len(set(seeds)) == len(seeds) == 6 and all(s.isdecimal() for s in seeds)
trials = root / matrix / "trials.sh"
pairs = " ".join("mako:" + seed for seed in seeds)
replace(trials, "for pair in $pairs;", f'pairs="{pairs}"\nfor pair in $pairs;')
replace(trials, 'grep \'^OBS \' "$HOME/observe"',
        '''grep -E '^OBS (G |E |overflow |discarded |stop )' "$HOME/observe"''')
session = root / matrix / "session.sh"
session.write_text("\n".join(line for line in session.read_text().splitlines()
                             if not line.endswith(" cua.gz") and "cua-driver" not in line)+"\n")
for name in ("test.py", "worker-test.cpp", "worker-test.sh"):
    (root / name).write_bytes((Path("local/firefox-property-check") / name).read_bytes())
for name in ("parity.py", "inject.c", "verification.cpp"):
    (root / name).write_bytes((here / name).read_bytes())
