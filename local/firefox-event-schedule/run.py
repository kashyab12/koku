"""For a separate, new experiment from a pinned driver root."""
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
archived = set("9274 6381 4527 7952 3186 8642".split())
if archived.intersection((here / "schedule").read_text().split()):
    raise SystemExit("Archived inputs. Freeze six new pairs in private scratch.")
out.mkdir()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "stage"
    sp.run([sys.executable, "-B", here / "stage.py", root], check=True)
    setup = Path("local/desktop-matrix/run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
    setup = "\n".join(line for line in setup.splitlines()
                       if "code.gz" not in line and "cua.gz" not in line)
    sp.run(["sh","-ec",setup+"""
test "$(docker exec "$container" ls /sys/class/net)" = lo
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec "$container" sh test.sh >"$OUT/test.log" 2>&1
docker exec -e DIAGNOSTIC=0 "$container" sh "$here/session.sh" >"$OUT/rows.jsonl" 2>"$OUT/trace"
docker cp "$container:/tmp/console" "$OUT/console"
"""],cwd=root,env=dict(os.environ,TMPDIR=tmp,OUT=str(out)),check=True)
