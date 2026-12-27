"""Run with python3 -B from the pinned driver root. Capture stdout and stderr separately."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path("local/vscode-large-save").resolve()))
from large import stage as original


def stage(root, supplemental=False):
    script = original(root)
    subprocess.run(["patch", "-sf", "-p1", "-F0"], cwd=root, check=True,
                   input=Path(__file__).with_name("fixture.diff").read_bytes())
    if supplemental:
        trials = root / "local/desktop-matrix/trials.sh"
        trials.write_text(trials.read_text().replace("in control once exhaust transfer;", "in once once;"))
    assert script.count("worker-test.cpp editor-test.c") == 1
    return script.replace("worker-test.cpp editor-test.c",
                          '"$here/find.c" worker-test.cpp editor-test.c')


if __name__ == "__main__":
    if sys.argv[1:] not in (["first"], ["second"]):
        raise SystemExit("choose first or second")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, CONTROL_CASE="ledger", DIAGNOSTIC="0")
        env.pop("STUDY_DRIFT", None)
        subprocess.run(["sh", "-c", stage(Path(tmp), sys.argv[1] == "second")], cwd=tmp, env=env, check=True)
