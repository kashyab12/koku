import sys
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0, str(Path("local/firefox-reliability-set").resolve()))
import stage as prior
import subprocess

out = Path(sys.argv[1]).resolve()
prior.stage(out)
m = out / prior.matrix
subprocess.run(["patch", "-p1", "-i", here/"terminal.diff"], cwd=out, check=True)
(m/"observe.py").write_bytes((here/"observe.py").read_bytes())
session = m/"session.sh"
s = session.read_text()
session.write_text(s[:s.index("sha256sum")] + s[s.index("sh platform/linux/build.sh"):])
trials = m/"trials.sh"
s = trials.read_text()
trials.write_text(s[:s.index("pairs=")] + """export MD_LINUX_FOCUS=1 MD_LINUX_FOCUS_TRACE=1
for item in x:4027 Enter:6193 Enter:7952 x:1468 x:8691 Enter:3874 Enter:5129 x:9537; do
    export DROP="${item%:*}" READ_PAGE="${item#*:}" READ_REVIEW="${item#*:}"
    pair="mako:${item#*:}"
    echo OBS planned "$item"
""" + s[s.index("    echo OBS fresh"):])
