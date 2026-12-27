"""Run from the driver root. Disposable ARM64 guest, no desktop mounts."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pilot", here.with_name("firefox-continuity") / "run.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    script = pilot.stage(root)
    subprocess.run(["git", "apply", here / "lifetime.diff"], cwd=root, check=True)
    # Firefox alone needs neither the VS Code archive nor its extraction.
    script = "\n".join(line for line in script.splitlines() if "code.gz" not in line)
    subprocess.run(["sh", "-ec", script], cwd=root, env=dict(os.environ, DIAGNOSTIC="0"),
                   check=True)
