from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, 'local/firefox-reliability-set')
import stage

plans = ['mako:5714 cua:5714 cua:8307 mako:8307 mako:9426 cua:9426',
         'cua:3681 mako:3681 mako:7253 cua:7253 cua:4869 mako:4869']


def build(root, controls):
    stage.stage(root)
    matrix = root / stage.matrix
    tasks = matrix / 'tasks.py'
    stage.replace(tasks, 'user_pref("browser.startup.page", 0);',
                  'user_pref("browser.startup.page", 0);\nuser_pref("devtools.console.stdout.content", true);')
    script = (here / 'witness.js').read_text()
    if controls:
        script += (here / 'control.js').read_text()
        stage.replace(tasks, '    arm, app, seed = sys.argv[1:]', '''    arm, app, seed = sys.argv[1:]
    with ExitStack() as stack:
        log = stack.enter_context((Path.home() / "log").open("w"))
        proc = subprocess.Popen(firefox(Path.home(), seed), stdout=log, stderr=log)
        stack.callback(close_app, proc)
        web.observe(lambda: "CONTROL_END" in (Path.home() / "log").read_text(),
                    120, "control log unavailable")
        print('{"control":"finished"}', flush=True)
    sys.exit(0)''')
    stage.replace(tasks, 'page.write_text(orders(seed))',
                  f"page.write_text(orders(seed) + {('<script>'+script+'</script>')!r})")
    trials = matrix / 'trials.sh'
    stage.replace(trials, '        grep \'^OBS \' "$HOME/observe" || true',
                  '''        grep '^OBS ' "$HOME/observe" || true
        grep -oE 'FW1_[A-Za-z0-9+/=]+' "$HOME/log" | sed 's/^/OBS /' ''')
    for guest, pairs in enumerate(plans):
        if controls:
            pairs = 'control:6102'
        (root / f'guest{guest}').write_text(trials.read_text().replace(
            "for pair in $pairs;", f'pairs="{pairs}"\nfor pair in $pairs;'))


if __name__ == '__main__':
    build(Path(sys.argv[1]), sys.argv[2] == 'control')
