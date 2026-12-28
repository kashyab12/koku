"""Compose two unchanged runners in one private guest."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
boot = int(sys.argv[2])
assert __debug__ and boot in (1, 2)
dialog = out.parent/'dialog'
for kind, folder, args in [('renewal-workflow',out,[str(boot)]),('dialog-reliability',dialog,[])]:
    subprocess.run([sys.executable,'-B',f'local/chromium-{kind}/stage.py',folder,*args],check=True)
for name in ['witness.js','local/chromium-matrix/matrix.py','local/conformance/suite.py']:
    assert (dialog/name).read_bytes()==(out/name).read_bytes()
cua = out/'local/cua'
cua.mkdir()
for name in ['local/desktop-matrix/tasks.py','local/app-holdout/holdout.py','engine/client.py']:
    (cua/Path(name).name).write_bytes((dialog/name).read_bytes())
matrix = Path('local/chromium-matrix')
session = matrix/'session.sh'
src = (dialog/session).read_text()
p = out/session
p.write_text(p.read_text().replace('for name in driver',src[src.index('sha256sum'):src.index('sh platform/linux')]+'for name in driver'))
slots = (here/'slots.txt').read_text().splitlines()[boot-1]
p = out/matrix/'trials.sh'
src = p.read_text()
src = src[:src.index('for pair')] + f"""for pair in {slots}; do
    export MODE=${{pair%:*}}
    case "$MODE" in
        base) arm=cold; runner=desktop-matrix ;;
        cua) arm=cua; runner=cua ;;
        *) exit 2 ;;
    esac
    export ARM=$arm
    echo "SLOT $pair"
""" + src[src.index('    for app'):]
p.write_text(src.replace('local/desktop-matrix/tasks.py','local/$runner/tasks.py')
             .replace('        setpriv ', '        export runner\n        setpriv ')
             .replace('sh cold ', 'sh "$arm" '))
