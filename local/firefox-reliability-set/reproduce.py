"""Run from driver root with TMPDIR in private scratch and a new output path."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from stage import stage, matrix

out = Path(sys.argv[1]).resolve()
out.mkdir()
setup = (matrix / "run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
setup = "\n".join(line for line in setup.splitlines() if "code.gz" not in line)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "stage"
    stage(root)
    prior = Path("local/firefox-property-check").resolve()
    subprocess.run([sys.executable, "-B", prior / "test.py"], cwd=root, check=True)
    subprocess.run(["sh", "-ec", setup + """
COPYFILE_DISABLE=1 tar cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec -i "$container" sh -ec "$(cat "$BIND/test.sh")" < "$BIND/budget.cpp"
docker exec -i "$container" sh -ec "$(cat "$PRIOR/worker-test.sh")" < "$PRIOR/worker-test.cpp"
for guest in 0 1; do
    docker exec "$container" cp "guest$guest" "$here/trials.sh"
    docker exec -e DIAGNOSTIC=0 "$container" sh "$here/session.sh" >"$OUT/$guest.jsonl" 2>"$OUT/$guest.txt" || echo "incomplete guest $guest" >&2
    docker cp "$container:/tmp/console" "$OUT/$guest.console"
    docker exec "$container" rm /tmp/console
done
"""], cwd=root, env=dict(os.environ, TMPDIR=tmp, OUT=str(out), PRIOR=str(prior),
                          BIND=str(Path("local/firefox-bind-proof").resolve())), check=True)
