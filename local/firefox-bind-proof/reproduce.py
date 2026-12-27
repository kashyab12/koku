"""From driver root. A new, disposable builder and three disconnected guests."""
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
    subprocess.run(["sh", "-ec", setup + """
COPYFILE_DISABLE=1 tar cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec -i "$container" sh -ec "$(cat "$HERE/test.sh")" < "$HERE/budget.cpp"
docker exec -i "$container" sh -ec "$(cat "$PRIOR/worker-test.sh")" < "$PRIOR/worker-test.cpp"
for group in discovery paired extra; do
    if test "$group" = extra; then
        docker exec -i "$container" python3 -B - <"$HERE/extra.py"
    fi
    diagnostic=0
    if test "$group" != paired; then diagnostic=1; fi
    docker exec -e DIAGNOSTIC=$diagnostic "$container" sh "$here/session.sh" >"$OUT/$group.jsonl" 2>"$OUT/$group.txt"
    docker cp "$container:/tmp/console" "$OUT/$group.console"
    docker exec -i "$container" python3 -B -c "$(cat "$HERE/proof.py")" <"$OUT/$group.console" >"$OUT/$group.proofs"
done
"""], cwd=stage, env=dict(os.environ, TMPDIR=tmp, HERE=str(here), OUT=str(out),
                          PRIOR=str(prior)), check=True)
