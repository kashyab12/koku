"""Stage only the matrix allowlist. Never patch the real driver."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

matrix = Path("local/desktop-matrix")
study = Path("local/desktop-verification")


def stage(root, experiment):
    script = (matrix / "run.sh").read_text()
    marker = 'tar -cf "$tmp/source.tar" '
    files = script.split(marker)[1].split("\ndocker exec")[0].replace("\\\n", "").replace('"$here/', str(matrix)+"/").replace('"', '')
    for name in files.split() + [str(study / "quiet.h")]:
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(name, dest)
    for name in (["trace", "experiment"] if experiment else ["trace"]):
        subprocess.run(["patch", "-f", "-s", "-p1", "-F0"], cwd=root,
                       input=(study / (name+".diff")).read_bytes(), check=True)
    trials = root / matrix / "trials.sh"
    s = trials.read_text().replace('>"$HOME/result"', '>"$HOME/result" 2>"$HOME/observe"')
    s = s.replace('        if test -s', '        grep "^OBS " "$HOME/observe" >&2 || true\n        if test -s')
    if not experiment:
        s = s.replace("for app in vscode firefox", "for app in firefox")
    trials.write_text(s)
    session = root / matrix / "session.sh"
    session.write_text(session.read_text().replace("grep '^{'", "grep '^OBS ' /tmp/output >&2 || true\ngrep '^{'"))
    return script.replace(marker, marker + str(study / "quiet.h") + " ")


if __name__ == "__main__":
    if sys.argv[1:] not in (["trace"], ["experiment"]):
        raise SystemExit("expected trace or experiment")
    experiment = sys.argv[1] == "experiment"
    with tempfile.TemporaryDirectory() as tmp:
        script = stage(Path(tmp), experiment)
        subprocess.run(["sh", "-c", script], cwd=tmp, check=True,
                       env=dict(os.environ, DIAGNOSTIC="0" if experiment else "1"))
