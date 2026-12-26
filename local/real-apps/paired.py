"""Run three implementations serially in separate disposable desktops."""
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

TASKS = ("edit", "calc", "dialog", "buttons")
ARMS = ("base", "mako", "cua")


def schedule(pairs):
    rng = random.Random(24813)
    for pair in range(pairs):
        for task in rng.sample(TASKS, len(TASKS)):
            order = rng.sample(ARMS, len(ARMS))
            for reverse in range(2):
                for arm in order[::1 - 2 * reverse]:
                    yield pair, reverse, task, arm


def variant(source):
    # Change only fixture literals. Apply the same substitutions to the
    # archived workflow so it retains the original binding and wait logic.
    for before, after in [
        (r'alpha\nbeta', r'violet\ncedar'),
        ('sample.txt', 'alternate name.txt'),
        ('("7", "7"), ("2", "72"), ("Backspace", "7"), ("6", "76")',
         '("8", "8"), ("3", "83"), ("Backspace", "8"), ("9", "89")'),
        ('("7", "7"), ("*", None), ("6", "6"), ("=", "42")',
         '("9", "9"), ("*", None), ("8", "8"), ("=", "72")'),
    ]:
        if source.count(before) != 1:
            raise ValueError("fixture changed")
        source = source.replace(before, after)
    return source


def main():
    if (Path.cwd() != Path("/work") or not Path("/.dockerenv").exists()
            or os.listdir("/sys/class/net") != ["lo"]):
        raise SystemExit("use run.sh --paired")
    for pair, reverse, task, arm in schedule(int(sys.argv[1])):
        legacy = arm == "base"
        script = Path("reference" if legacy else ".", "local/real-apps/flows.py")
        source = script.read_text()
        if legacy:
            source = source.replace('"platform/linux/libmd_linux.so"',
                                    '"reference/platform/linux/libmd_linux.so"')
        with tempfile.TemporaryDirectory() as home:
            path = Path(home, "flows.py")
            path.write_text(variant(source) if pair % 2 else source)
            env = dict(os.environ, HOME=home, XDG_RUNTIME_DIR=home, CUA_DRIVER_RS_HOME=home + "/cua")
            if arm == "mako":
                env.update(MD_LINUX_TRANSITIONS="1")
            result = subprocess.run([
                "timeout", "45", "xvfb-run", "-a", "-s", "-screen 0 1280x1024x24 -noreset",
                "dbus-run-session", "--", "sh", "-ec",
                'openbox >"$HOME/wm.log" 2>&1 &\nexec python3 "$@" >"$HOME/result"',
                "sh", str(path), "mako" if legacy else arm, task,
            ], env=env, stdout=sys.stderr)
            if result.returncode:
                row = dict(task=task, passed=False, error=f"exit {result.returncode}")
            else:
                row = json.loads(Path(home, "result").read_text())
            print(json.dumps(dict(row, pair=pair, reverse=reverse, arm=arm)), flush=True)


if __name__ == "__main__":
    main()
