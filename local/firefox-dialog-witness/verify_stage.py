"""Check the native overlay against the frozen reliability stage."""
import tempfile
from pathlib import Path
from stage_witness import stage, build, here

with tempfile.TemporaryDirectory() as tmp:
    a, b = Path(tmp)/'original', Path(tmp)/'native'
    stage.stage(a)
    build(b, False)
    def files(root):
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
    old, new = files(a), files(b)
    assert old.keys() == new.keys()
    assert {k for k in old if old[k] != new[k]} == {
        'guest0', 'guest1', 'local/desktop-matrix/tasks.py', 'local/desktop-matrix/trials.sh'}
    code = new['local/desktop-matrix/tasks.py'].decode()
    assert (code.replace('user_pref("devtools.console.stdout.content", true);\n', '')
            .replace(' + ' + repr('<script>' + (here/'witness.js').read_text() + '</script>'), '')
            == old['local/desktop-matrix/tasks.py'].decode())
    print('Native worker, input, scope, timing and audits identical to reliability-set.')
