"""Run from the pinned driver root with an unused output directory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__:
    raise SystemExit(2)
root = Path.cwd()
here = Path(__file__).resolve().parent
scope = root / "local/firefox-modal-scope"
prop = root / "local/firefox-property-check"
out = Path(sys.argv[1]).resolve()
out.mkdir()
setup = (root / "local/desktop-matrix/run.sh").read_text().split("COPYFILE_DISABLE=1")[0]
setup = "\n".join(line for line in setup.splitlines() if "code.gz" not in line)
with tempfile.TemporaryDirectory() as temp:
    for group in "ABC":
        stage = Path(temp) / group
        subprocess.run([sys.executable, "-B", scope / "stage.py", stage, "refresh"], check=True)
        def run(*cmd, **kwargs):
            subprocess.run(cmd, cwd=stage, check=True, **kwargs)
        for src in (scope / "test.py", scope / "cases.c", root / "local/firefox-continuity/fake.c"):
            dst = stage / src.relative_to(root)
            dst.parent.mkdir(exist_ok=True, parents=True)
            dst.write_bytes(src.read_bytes())
        run("git", "apply", prop / "property.diff")
        if group != "A":
            run("git", "apply", here / "ready.diff")
            if group == "B":
                run(sys.executable, "-B", root / "local/firefox-first-key/reverse.py")
        tests = stage / "local/firefox-dialog-ready"
        tests.mkdir()
        for name in ("cases.c", "events.c", "test.py"):
            (tests / name).write_bytes((here / name).read_bytes())
        run(sys.executable, "-B", prop / "test.py")
        with (out / (group + ".key")).open("x") as key:
            run(sys.executable, "-B", here / "trace.py", stdout=key)
    if os.getenv("STAGE_ONLY") == "1":
        sys.exit()
    subprocess.run(["sh", "-ec", setup + """
for group in A B C; do
    cd "$TMPDIR/$group"
    sh "$READY/guest.sh" "$container" "$OUT/$group" "$DRIVER"
    if test "$group" = A; then
        docker exec -i "$container" python3 -B - local/firefox-dialog-ready < "$READY/control.py"
    fi
done
docker exec "$container" python3 -B local/firefox-modal-scope/test.py
docker exec "$container" python3 -B local/firefox-dialog-ready/test.py local/firefox-dialog-ready
docker exec -i "$container" sh -ec "$(cat "$PROP/worker-test.sh")" < "$PROP/worker-test.cpp"
"""], env=dict(os.environ, TMPDIR=temp, READY=str(here), OUT=str(out),
              DRIVER=str(root), PROP=str(prop)), check=True)
