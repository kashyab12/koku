from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.with_name("vscode-focus-loss")))
import loss


def stage(root, boot):
    script = loss.stage(root)
    subprocess.run(["patch", "-sf", "-p1", "-F0"], cwd=root, check=True,
                   input=(here/("fixture.diff" if boot=="boot5" else boot+".diff")).read_bytes())
    for name in ("controller.js", "gate.py"):
        source = "original.js" if boot != "boot5" and name == "controller.js" else name
        shutil.copyfile(here/source, root/name)
    return script.replace("worker-test.cpp editor-test.c", "controller.js gate.py worker-test.cpp editor-test.c")


if __name__ == "__main__":
    if sys.argv[1:] not in (["boot1"], ["boot2"], ["boot3"], ["boot4"], ["boot5"]):
        raise SystemExit("choose boot1 through boot5")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, CONTROL_CASE="ledger", DIAGNOSTIC="0")
        env.pop("STUDY_DRIFT", None)
        subprocess.run(["sh", "-c", stage(Path(tmp),sys.argv[1])], cwd=tmp, env=env, check=True)
