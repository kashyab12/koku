"""Stage only required files from driver e3b0c05 into empty scratch."""
import shutil
import sys
from pathlib import Path

out = Path(sys.argv[1])
out.mkdir()
matrix = Path("local/chromium-matrix")
for name in """include/md_driver.h include/md_exact.h platform/linux/driver.c
platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh
engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py
local/app-holdout/holdout.py local/desktop-matrix/tasks.py local/chromium-matrix/matrix.py
local/chromium-matrix/init.sh local/chromium-matrix/session.sh local/chromium-matrix/trials.sh""".split():
    (out/name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(name, out/name)


def patch(name, old, new):
    path = out/name
    data = path.read_text()
    assert data.count(old) == 1, old
    path.write_text(data.replace(old, new))


for file in ['witness.js', 'control.js']:
    shutil.copyfile(Path("local/firefox-dialog-witness")/file, out/file)
patch('witness.js', 'seq: ++seq', '''range: [list.children.length, list.firstChild.value, list.lastChild.value],
      seq: ++seq''')
task = 'local/desktop-matrix/tasks.py'
path = out/task
data = path.read_text()
path.write_text(data[:data.index('def firefox(')] + data[data.index('def active('):])
patch(task, 'def active(pid):', '''def chromium(home, seed):
    page = home / "orders.html"
    script = Path("witness.js").read_text()
    if arm == "control":
        script += Path("control.js").read_text()
    page.write_text(orders(seed) + "<script>" + script + "</script>")
    return ["/usr/lib/chromium/chromium", "--user-data-dir=" + str(home/"profile"),
            "--no-first-run", "--disable-background-networking", "--no-default-browser-check",
            "--disable-gpu", "--force-renderer-accessibility", "--ozone-platform=x11",
            "--force-device-scale-factor=1", "--password-store=basic",
            "--enable-logging=stderr", "--app=" + page.as_uri()]


def active(pid):''')
assert path.read_text().count('firefox') == 3
path.write_text(path.read_text().replace('firefox', 'chromium'))
patch(task, '        driver = measured(row, "startup"', '''        if arm == "control":
            launch(stack, log, row)
            web.observe(lambda: "CONTROL_END" in (Path.home()/"log").read_text(),
                        20, "control incomplete")
            return
        driver = measured(row, "startup"''')
patch(task, '            return image\n', '            frames.append(image)\n            return image\n')
patch(task, '    started = monotonic_ns()', '    frames = []\n    started = monotonic_ns()')
patch(task, '    print(json.dumps(row), flush=True)', '''    import base64
    log = (Path.home()/"log").read_bytes()
    row["events"] = [json.loads(base64.b64decode(s)) for s in
                     re.findall(rb'FW1_([a-zA-Z0-9+/=]+)', log)]
    row["dispatch"] = [int(s) for s in re.findall(rb'MW_SEND=(-?\\d+)', log)]
    for index, frame in enumerate(frames):
        frame.save(Path.home()/f"frame-{index}.png")
    print(json.dumps(row), flush=True)''')
patch(task, '    measured(row, key, send, driver, key, value if browser else None, goal)',
      '''    row.setdefault("attempt", []).append(key)
    measured(row, key, send, driver, key, value if browser else None, goal)
    row.setdefault("ack", []).append(key)''')
patch('local/app-holdout/holdout.py', '"platform/linux/libmd_linux.so"))',
      '"platform/linux/libmd_linux.so", stderr=log))')
patch('engine/worker.cpp', '#include <array>', '#include <array>\n#include <cstdio>')
patch('engine/worker.cpp', '        if (sent == MD_REFUSED', '''        std::fprintf(stderr, "MW_SEND=%d\\n", int(sent));
        if (sent == MD_REFUSED''')
session = matrix/'session.sh'
for line in Path(session).read_text().splitlines():
    if 'electron' in line:
        patch(session, line+'\n', '')
patch(session, 'dpkg-query -W chromium', 'dpkg-query -W chromium qemu-system-arm linux-image-cloud-arm64')
init = matrix/'init.sh'
(out/init).write_text(init.read_text().split('for proof')[0] + 'echo COMPLETE\n')
trials = matrix/'trials.sh'
patch(trials, 'cua:4172 mako:4172 mako:8236 cua:8236',
      'control:5021 mako:3614 cua:3614 cua:7928 mako:7928 cua:5643 mako:5643 mako:9285 cua:9285')
patch(trials, 'export GDK_BACKEND', 'export SHELL=/bin/sh GDK_BACKEND')
patch(trials, 'chromium electron', 'chromium')
patch(trials, 'local/chromium-matrix/matrix.py', 'local/desktop-matrix/tasks.py')
patch(trials, '        cat "$HOME/result"', '''        cat "$HOME/result"
        for file in "$HOME"/frame-*.png "$HOME"/proof.png; do
            if test -f "$file"; then
                echo "PNG ${pair%:*}-${pair#*:}-${file##*/}"
                base64 "$file"
                echo ENDPNG
            fi
        done''')
# Trace only when a worker predicate actually terminates the step.
import re
worker = out/'engine/worker.cpp'
lines = worker.read_text().splitlines(True)
for index, line in enumerate(lines):
    if 98 <= index <= 163 and 'if (' in line and ') return ' in line:
        lines[index] = re.sub(r'\) return (.*);', lambda m:
            ') { std::fprintf(stderr, "MW_EXIT=%d\\n", '+str(index)+'); return '+m[1]+'; }', line)
worker.write_text(''.join(lines))
patch(task, '    row["dispatch"] = ', r'''    row["exits"] = [int(s) for s in re.findall(rb'MW_EXIT=(\d+)', log)]
    row["dispatch"] = ''')

if sys.argv[2:] == ['trace']:
    patch(trials, 'control:5021 mako:3614 cua:3614 cua:7928 mako:7928 cua:5643 mako:5643 mako:9285 cua:9285',
          'mako:6432 mako:2719 mako:8157')
    for name, expr in [('open','mw_open(pid, flags, window, birth, lifetime)'), ('verify','mw_probe(slot)')]:
        patch('engine/worker.cpp', 'budget.checked('+expr+')', '''[&] {
            const auto raw = '''+expr+''';
            const auto checked = budget.checked(raw);
            std::fprintf(stderr, "DETAIL '''+name+''' %d %d %d\\n", raw, checked, mw_elapsed());
            return checked;
        }()''')
    patch(task, '    row["dispatch"] = ', r'''    row["details"] = re.findall(r'DETAIL (\w+ -?\d+ -?\d+ -?\d+)', log.decode(errors="replace"))
    row["dispatch"] = ''')
