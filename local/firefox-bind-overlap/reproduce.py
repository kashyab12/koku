"""From driver root. A new, disposable builder and three disconnected guests."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
trace = Path("local/firefox-bind-proof").resolve()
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
    for patch in [prior / "property.diff", trace / "trace.diff", here / "overlap.diff"]:
        subprocess.run(["git", "apply", patch], cwd=stage, check=True)
    if os.getenv("STAGE_ONLY"):
        import shutil
        shutil.copytree(stage, out, dirs_exist_ok=True)
        sys.exit()
    with (out / "scripted.txt").open("w") as log:
        script = (prior / "test.py").read_text().replace("row = dict(arm=", "row = dict(overlap=")
        subprocess.run([sys.executable, "-B", "-c", script], cwd=stage, stdout=log, check=True)
    subprocess.run(["sh", "-ec", setup + """
COPYFILE_DISABLE=1 tar cf "$tmp/source.tar" .
docker exec -i "$container" tar xf - < "$tmp/source.tar"
for group in discovery paired; do
    diagnostic=0
    if test "$group" = discovery; then diagnostic=1; fi
    docker exec -e DIAGNOSTIC=$diagnostic "$container" sh "$here/session.sh" >"$OUT/$group.jsonl" 2>"$OUT/$group.txt"
    docker cp "$container:/tmp/console" "$tmp/$group.console"
done
. "$HERE/finish.sh"
"""], cwd=stage, env=dict(os.environ, TMPDIR=tmp, HERE=str(here), OUT=str(out),
                          TRACE=str(trace), PRIOR=str(prior)), check=True)
