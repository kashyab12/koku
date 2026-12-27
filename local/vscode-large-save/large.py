"""From the driver root, stage only disposable inputs."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path("local/vscode-holdout").resolve()))
import experiment


def stage(root):
    script = experiment.stage(root)
    subprocess.run(["patch", "-sf", "-p1", "-F0"], cwd=root, check=True,
                   input=Path(__file__).with_name("probe.diff").read_bytes())
    return script


if __name__ == "__main__":
    if sys.argv[1:] not in (["comparison"], ["controls"]):
        raise SystemExit("choose comparison or controls")
    with tempfile.TemporaryDirectory() as tmp:
        script = stage(Path(tmp))
        env = dict(os.environ, CONTROL_CASE="ledger", DIAGNOSTIC=str(int(sys.argv[1] == "controls")))
        env.pop("STUDY_DRIFT", None)
        subprocess.run(["sh", "-c", script], cwd=tmp, check=True, env=env)
