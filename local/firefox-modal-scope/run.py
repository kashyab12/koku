"""From the driver root, reuse the pinned matrix provisioning and VM launcher."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
matrix = Path("local/desktop-matrix")
setup = (matrix / "run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
setup = "\n".join(line for line in setup.splitlines() if "code.gz" not in line)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "stage"
    subprocess.run([sys.executable, "-B", here / "stage.py", root, sys.argv[1]], check=True)
    if sys.argv[1] != "observer":
        for src in (here / "test.py", here / "cases.c", Path("local/firefox-continuity/fake.c")):
            dest = root / "local" / src.parent.name / src.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(src.read_bytes())
    subprocess.run(["sh", "-ec", setup + """
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
if test -f local/firefox-modal-scope/test.py; then
    docker exec "$container" python3 -B local/firefox-modal-scope/test.py >&2
fi
docker exec -e DIAGNOSTIC=0 "$container" sh "$here/session.sh"
"""], cwd=root, env=dict(os.environ, TMPDIR=tmp), check=True)
