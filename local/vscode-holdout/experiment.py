"""Run from the pinned driver root. Never patch the checkout."""
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.with_name("vscode-save-proof")))
import study


def stage(root):
    script = study.stage(root, "drift")
    subprocess.run(["patch", "-p1", "-f", "-F0", "-s"], cwd=root, check=True,
                   input=(here / "holdout.diff").read_bytes())
    shutil.copyfile(here / "identity-test.c", root / "identity-test.c")
    script = study.run.replace(script, 'docker exec -e DIAGNOSTIC=',
                               'docker exec -e CONTROL_CASE="${CONTROL_CASE:-ledger}" -e DIAGNOSTIC=')
    return study.run.replace(script, "worker-test.cpp editor-test.c ",
                             "worker-test.cpp editor-test.c identity-test.c ")


if __name__ == "__main__":
    if sys.argv[1:] not in (["normal"], ["injected"], ["brief"]):
        raise SystemExit("choose normal, injected or brief")
    with tempfile.TemporaryDirectory() as tmp:
        script = stage(Path(tmp))
        env = dict(os.environ, CONTROL_CASE="brief" if sys.argv[1] == "brief" else "ledger",
                   DIAGNOSTIC=str(int(sys.argv[1] != "normal")))
        env.pop("STUDY_DRIFT", None)
        subprocess.run(["sh", "-c", script], cwd=tmp, env=env, check=True)
