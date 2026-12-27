"""From driver root. Provision the same isolated Firefox-only builder."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
prior = Path("local/firefox-modal-scope")
matrix = Path("local/desktop-matrix")
setup = (matrix / "run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
setup = "\n".join(line for line in setup.splitlines() if "code.gz" not in line)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "stage"
    subprocess.run([sys.executable, "-B", prior / "stage.py", root, "refresh"], check=True)
    for src in (prior / "test.py", prior / "cases.c", Path("local/firefox-continuity/fake.c")):
        dest = root / src
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
    control = (root / matrix / "tasks.py").read_bytes()
    subprocess.run(["git", "apply", here / "property.diff"], cwd=root, check=True)
    subprocess.run([sys.executable, "-B", here / "test.py"], cwd=root,
                   stdout=sys.stderr, check=True)
    if sys.argv[1:] == ["--test-only"]:
        sys.exit()
    if len(sys.argv) == 3 and sys.argv.pop() == "--control":
        (root / matrix / "tasks.py").write_bytes(control)
    if len(sys.argv) != 2:
        raise SystemExit("provide an unused output filename for the raw guest console")
    dest = Path(sys.argv[1]).resolve()
    if dest.exists():
        raise FileExistsError(dest)
    subprocess.run(["sh", "-ec", setup + """
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec "$container" python3 -B local/firefox-modal-scope/test.py >&2
docker exec -i "$container" sh -ec "$(cat "$TEST/worker-test.sh")" < "$TEST/worker-test.cpp" >&2
status=0
docker exec -e DIAGNOSTIC=0 "$container" sh "$here/session.sh" || status=$?
docker cp "$container:/tmp/console" "$OUTPUT"
docker exec -i "$container" python3 -B -c "$(cat "$TEST/proofs.py")" < "$OUTPUT" >&2
exit "$status"
"""], cwd=root, env=dict(os.environ, TMPDIR=tmp, OUTPUT=str(dest), TEST=str(here)), check=True)
