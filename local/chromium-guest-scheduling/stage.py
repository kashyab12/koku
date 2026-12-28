"""Stage the original diagnostic fixture for a matched boot pair."""
import hashlib, runpy, sys
from pathlib import Path
assert __debug__
here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
boot = int(sys.argv[2])
assert 1 <= boot <= 4
cpu = (4,2,2,4)[boot-1]
pair = (boot+1)//2
lines = (here/'slots.txt').read_text().splitlines()
assert len(lines)==4 and lines[::2]==lines[1::2]
orig = Path('local/chromium-form-readiness')
sys.argv[2] = str(pair)
runpy.run_path(str(orig/'stage.py'))
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
for line in (orig/f'results/boot{pair}/stage.txt').read_text().splitlines():
    sha,phase,name = line.split()
    if phase != "final": continue
    assert digest(out/name)==sha
def replace(name, old, new):
    p = out/'local/chromium-matrix'/name
    data = p.read_text()
    assert data.count(old)==1
    p.write_text(data.replace(old,new))
replace('session.sh','-smp 4 ',f'-smp {cpu} ')
replace('init.sh','echo BOOT\n','echo BOOT\necho ONLINE $(cat /sys/devices/system/cpu/online)\n')
old = (orig/'slots.txt').read_text().splitlines()[pair-1]
replace('trials.sh','for pair in '+old+';', 'for pair in '+lines[boot-1]+';')
for p in sorted(out.rglob('*')):
    if p.is_file():
        print(digest(p),'scheduled',p.relative_to(out))
