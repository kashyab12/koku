"""Run once on a new schedule in private scratch from the pinned driver root."""
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
if sys.argv[2:] in (["detail"], ["edges"]):
    here = here / sys.argv[2]
else:
    assert not sys.argv[2:]
out = Path(sys.argv[1]).resolve()
if set((here / "schedule").read_text().split()) & set("6238 9581 7413 2864 5397 8146 4971 3528 9183 6372 9825 4169".split()):
    raise SystemExit("Archived schedule. Choose new fixture values in scratch.")
out.mkdir()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "stage"
    sp.run([sys.executable, "-B", here / "stage_guard.py", root], check=True)
    setup = Path("local/desktop-matrix/run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
    setup = "\n".join(line for line in setup.splitlines()
                      if "code.gz" not in line and "cua.gz" not in line)
    sp.run(["sh", "-ec", setup + """
test "$(docker exec "$container" ls /sys/class/net)" = lo
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec "$container" sh -ec '
    sh platform/linux/build.sh
    python3 -B local/firefox-modal-scope/test.py
    python3 -B test.py
    sh worker-test.sh < worker-test.cpp
    sh worker-test.sh < verification.cpp
    python3 -B parity.py
' >"$OUT/test.log" 2>&1
docker exec -e DIAGNOSTIC=0 "$container" sh "$here/session.sh" >"$OUT/rows.jsonl" 2>"$OUT/trace"
docker cp "$container:/tmp/console" "$OUT/console"
"""], cwd=root, env=dict(os.environ, TMPDIR=tmp, OUT=str(out)), check=True)
