"""From driver root. A new, disposable builder and two disconnected guests."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
prior = Path("local/firefox-property-check").resolve()
out = Path(sys.argv[1]).resolve()
out.mkdir()
matrix = Path("local/desktop-matrix")
setup = (matrix / "run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
setup = "\n".join(line for line in setup.splitlines() if "code.gz" not in line)
with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp).resolve() / "stage"
    subprocess.run([sys.executable, "-B", "local/firefox-modal-scope/stage.py",
                    stage, "refresh"], check=True)
    for src in map(Path, ["local/firefox-modal-scope/cases.c", "local/firefox-modal-scope/test.py",
                          "local/firefox-continuity/fake.c"]):
        dest = stage / src
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
    for patch in [prior / "property.diff", here / "trace.diff"]:
        subprocess.run(["git", "apply", patch], cwd=stage, check=True)
    subprocess.run([sys.executable, "-B", prior / "test.py"], cwd=stage, check=True)
    if os.getenv("STAGE_ONLY") == "1":
        sys.exit()
    subprocess.run(["sh", "-ec", setup + """
COPYFILE_DISABLE=1 tar cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec "$container" python3 -B local/firefox-modal-scope/test.py
docker exec -i "$container" python3 -B - < "$HERE/faults.py"
python3 -B "$HERE/worker.py" "$PRIOR/worker-test.cpp" > "$tmp/worker.cpp"
docker exec -i "$container" sh -ec "$(cat "$PRIOR/worker-test.sh")" < "$tmp/worker.cpp"
for group in A B; do
    if test "$group" = B; then
        docker exec -i "$container" python3 -B - < "$HERE/reverse.py"
    fi
    docker exec -e DIAGNOSTIC=0 "$container" sh "$here/session.sh" >"$OUT/$group.jsonl" 2>"$OUT/$group.txt"
    docker cp "$container:/tmp/console" "$OUT/$group.console"
    docker exec -i "$container" python3 -B -c "$(cat "$PRIOR/proofs.py")" <"$OUT/$group.console" >"$OUT/$group.proofs"
done
"""], cwd=stage, env=dict(os.environ, TMPDIR=tmp, HERE=str(here), OUT=str(out),
                          PRIOR=str(prior)), check=True)
