"""Only change trial order and retain existing observations."""
from pathlib import Path
import subprocess
import sys
from plan import schedule

matrix = Path("local/desktop-matrix")


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(old)
    path.write_text(text.replace(old, new))


def stage(root):
    subprocess.run([sys.executable, "-B", "local/firefox-modal-scope/stage.py",
                    root, "refresh"], check=True)
    for src in map(Path, ["local/firefox-modal-scope/cases.c", "local/firefox-modal-scope/test.py",
                          "local/firefox-continuity/fake.c"]):
        dest = root / src
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
    for patch in ("firefox-property-check/property.diff", "firefox-bind-proof/trace.diff"):
        subprocess.run(["git", "apply", Path("local", patch).resolve()], cwd=root, check=True)
    tasks = root / matrix / "tasks.py"
    replace(tasks, '    started = monotonic_ns()\n    try:\n        execute(row)',
            '    frames = []\n    started = monotonic_ns()\n    try:\n        execute(row)')
    replace(tasks, 'if row["last"] == expected:\n            return image',
            'if row["last"] == expected:\n            frames.append(image)\n            return image')
    replace(tasks, '            measured(row, "bind", driver.bind, pid, title)',
            '            measured(row, "bind", driver.bind, pid, title)\n            row["bound"] = True')
    replace(tasks, '    print(json.dumps(row), flush=True)', '''    import hashlib
    row["frames"] = []
    for index, image in enumerate(frames):
        dest = Path.home() / f"frame-{index}.png"
        image.save(dest)
        row["frames"].append(hashlib.sha256(dest.read_bytes()).hexdigest())
    print(json.dumps(row), flush=True)''')
    replace(root / matrix / "init.sh", "/tmp/tmp.*/proof.png", "/tmp/tmp.*/proof.png /tmp/tmp.*/frame-*.png")
    for guest in range(2):
        trials = root / matrix / "trials.sh"
        plan = " ".join(f"{arm}:{seed}" for arm, seed in schedule(guest))
        (root / f"guest{guest}").write_text(trials.read_text().replace(
            "for pair in $pairs;", f'pairs="{plan}"\nfor pair in $pairs;'))
