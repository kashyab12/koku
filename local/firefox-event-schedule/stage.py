from pathlib import Path
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
sp.run([sys.executable, "-B", "local/firefox-guard-trace/stage_guard.py", root], check=True)
sp.run(["git", "apply", here / "schedule.diff"], cwd=root, check=True)
shutil.copyfile(here / "burst.h", root / "platform/linux/burst.h")
for name in ("controls.c", "test.sh"):
    shutil.copyfile(here / name, root / name)
plan = [line.split() for line in (here / "schedule").read_text().splitlines()]
seeds = [s for arm,s in plan[::2]]
assert __debug__ and len(set(seeds)) == len(seeds) == 6
assert all(s.isdecimal() and len(s)==4 for s in seeds)
assert plan == [[a,s] for i,s in enumerate(seeds) for a in
                (("event","serial") if i%2 else ("serial","event"))]
trials = root / "local/desktop-matrix/trials.sh"
text = trials.read_text()
start = text.index('pairs="mako:8763')
stop = text.index('    if test', start)
pairs = " ".join(":".join(pair) for pair in plan)
text = text[:start] + f'pairs="{pairs}"\n' + '''for pair in $pairs; do
    export STUDY_ARM="${pair%:*}"
    pair="mako:${pair#*:}"
''' + text[stop:]
trials.write_text(text.replace('OBS (G ', 'OBS (S |G ').replace(
    '    for app in firefox;', '    echo OBS arm "$STUDY_ARM"\n    for app in firefox;'))
