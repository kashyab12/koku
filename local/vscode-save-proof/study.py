"""Run from the driver root. All patching happens inside a temporary directory."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
pilot = here.with_name("vscode-continuity")
sys.path.insert(0, str(pilot))
import run


def stage(root, mode):
    os.environ["FIREFOX_PATCH"] = str(pilot / "firefox-next.diff")
    script = run.stage(root)
    subprocess.run(["patch", "-p1", "-f", "-F0", "-s"], cwd=root, check=True,
                   input=(here / (("trace" if mode == "trace" else "proof") + ".diff")).read_bytes())
    if mode == "drift":
        subprocess.run(["patch", "-p1", "-f", "-F0", "-s"], cwd=root, check=True,
                       input=(here / "drift.diff").read_bytes())
    if mode != "trace":
        for name in ("worker-test.cpp", "editor-test.c"):
            shutil.copyfile(here / name, root / name)
        script = run.replace(script, 'tar -cf "$tmp/source.tar" ',
                             'tar -cf "$tmp/source.tar" worker-test.cpp editor-test.c ')
    return script


if __name__ == "__main__":
    if sys.argv[1:] not in (["trace"], ["proof"], ["drift"]):
        raise SystemExit("choose trace, proof or drift")
    mode = sys.argv[1]
    with tempfile.TemporaryDirectory() as tmp:
        script = stage(Path(tmp), mode)
        subprocess.run(["sh", "-c", script], cwd=tmp, check=True,
                       env=dict(os.environ, DIAGNOSTIC=str(int(mode != "proof"))))
