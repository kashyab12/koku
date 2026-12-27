"""Run only the Firefox rows of the disconnected desktop matrix."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

matrix = Path("local/desktop-matrix")


def stage(root):
    script = (matrix / "run.sh").read_text()
    marker = 'tar -cf "$tmp/source.tar" '
    paths = script.split(marker)[1].split("\ndocker exec")[0].replace("\\\n", "").replace('"$here/', str(matrix)+"/").replace('"', '')
    for name in paths.split():
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(name, dest)
    # Keep the experimental adapter outside the working tree.
    diff = Path(__file__).resolve().with_name("experiment.diff")
    subprocess.run(["git", "apply", str(diff)], cwd=root, check=True)
    trials = root / matrix / "trials.sh"
    s = trials.read_text().replace("for app in vscode firefox", "for app in firefox")
    s = s.replace('>"$HOME/result"', '>"$HOME/result" 2>"$HOME/observe"')
    s = s.replace("        if test -s", """        grep '^OBS ' "$HOME/observe" || true
        if test -s""")
    s = s.replace('            cat "$HOME/result"', '            cat "$HOME/result"\n'
                  '            if test -f "$HOME/proof.png"; then\n'
                  '                echo OBS proof "$pair" "$(sha256sum < "$HOME/proof.png" | cut -d" " -f1)"\n'
                  '            fi')
    trials.write_text(s.replace("for pair in $pairs;", "export MD_LINUX_FOCUS=1 MD_LINUX_FOCUS_TRACE=1\nfor pair in $pairs;"))
    session = root / matrix / "session.sh"
    s = session.read_text().replace("tar xzf code.gz", "")
    session.write_text(s.replace("grep '^{'", "grep '^OBS ' /tmp/output >&2 || true\ngrep '^{'"))
    return script


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["sh", "-c", stage(Path(folder))], cwd=folder,
                       check=True, env=dict(os.environ, DIAGNOSTIC="0"))
