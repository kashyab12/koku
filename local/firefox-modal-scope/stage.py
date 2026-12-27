"""Run from driver root, targeting a fresh scratch directory."""
import importlib.util
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
base = Path("local/firefox-continuity")
spec = importlib.util.spec_from_file_location("pilot", base / "run.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
root = Path(sys.argv[1]).resolve()
root.mkdir()
pilot.stage(root)
subprocess.run(["git", "apply", Path("local/firefox-lifetime/lifetime.diff").resolve()],
               cwd=root, check=True)
matrix = root / pilot.matrix
session = matrix / "session.sh"
session.write_text("\n".join(line for line in session.read_text().splitlines()
                             if not line.endswith("  code.gz")) + "\n")
tasks = matrix / "tasks.py"
live = "if not __debug__:\n    raise SystemExit(2)\n" + (here / "observe_live.py").read_text()
mode = sys.argv[2]
if mode == "observer":
    init = matrix / "init.sh"
    init.write_text(init.read_text().replace("tmp.*/proof.png", "tmp.*/*-view.png"))
    trials = matrix / "trials.sh"
    trials.write_text(trials.read_text().replace("for pair in $pairs;", "for pair in observe:4172;")
                      .replace("grep '^OBS '", "cat"))
    tasks.write_text(tasks.read_text().split("    row = dict(arm=")[0] + "\n" +
                     live + "\n" + (here / "observer.py").read_text())
elif mode in ("paired", "early", "refresh"):
    subprocess.run(["git", "apply", here / "scope.diff"], cwd=root, check=True)
    # Run only in the worker arm. Keep original CUA transport and audits.
    from textwrap import indent
    policy = live + "\n" + (here / "approve.py").read_text()
    s = tasks.read_text().replace('    row = dict(arm=', '    if arm == "mako":\n' +
                                  indent(policy, "        ") + '\n    row = dict(arm=')
    s = s.replace('    previous = ["first"', '''    scope = Scope(pid) if driver.worker else None
    previous = ["first"''')
    s = s.replace('        def audit():\n            require(inspect', '''        def audit():
            if scope:
                scope.check(key, driver.generation)
            require(inspect''')
    s = s.replace('        row["audits"].append(key)\n        if key == "y":', '''        if scope and key in ("Enter", "Escape"):
            scope.check("opened" if key == "Enter" else "returned")
        row["audits"].append(key)
        if key == "y":''')
    if mode in ("early", "refresh"):
        s = s.replace("        def audit():\n            if scope:", """        if scope:
            scope.check(key)
        def audit():
            if scope:""").replace("scope.check(key, driver.generation)", "scope.finish(key, driver.generation)")
    if mode == "refresh":
        s = s.replace("            if scope:\n                scope.finish(key, driver.generation)\n", "")
        s = s.replace("def browser_task(", (here / "refresh.py").read_text() + "\n\ndef browser_task(")
        s = s.replace("        act(row, driver, key, value, goal, True, audit)", """        if scope:
            fresh(row, driver, key, value, goal, audit, scope)
        else:
            act(row, driver, key, value, goal, True, audit)""")
    tasks.write_text(s)
else:
    raise ValueError(mode)
