"""FeatherPad launch only, in the disconnected session fixture."""
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic_ns

if (not Path("/.dockerenv").exists() or Path.cwd() != Path("/work")
        or os.listdir("/sys/class/net") != ["lo"] or os.getuid() == 0):
    raise SystemExit("use run.sh")

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi
import holdout as h
from suite import stop

h.Atspi = Atspi
row = {"arm": sys.argv[1], "window": False}
files = [Path.home() / name for name in ("ledger-10.txt", "ledger-01.txt")]
for path in files:
    path.write_text("order 27\n")
start = monotonic_ns()
if row["arm"] == "ready":
    Atspi.get_desktop(0).get_child_count()
p = subprocess.Popen(["featherpad", *files], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    h.until(lambda: h.windows(p.pid), "no accessible window")
    row["window"] = True
except RuntimeError:
    row["alive"] = p.poll() is None
    row["registered"] = any(app.get_process_id() == p.pid for app in h.children(Atspi.get_desktop(0)))
finally:
    row["us"] = (monotonic_ns() - start) // 1000
    stop(p)
    row["bus_warning"] = b"accessibility bus" in p.stderr.read().lower()
print(json.dumps(row))
