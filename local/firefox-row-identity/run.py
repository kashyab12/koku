from pathlib import Path
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
matrix = Path("local/desktop-matrix")
out = Path(sys.argv[1]).resolve()
out.mkdir()
container = sys.stdin.read().strip()
assert len(container) == 64 and container.isalnum()


def docker(*args, **kwargs):
    sp.run(["docker", "exec", "-i", container, *args], check=True, **kwargs)


with tempfile.TemporaryDirectory() as folder:
    stage = Path(folder)
    dest = stage / matrix
    dest.mkdir(parents=True)
    for name in ["observe.py", "classify.py"]:
        (stage/name).write_bytes((here/name).read_bytes())
    tasks = (matrix/"tasks.py").read_text()
    page = Path("local/chromium-matrix/matrix.py").read_text().split("PAGE = ",1)[1].split("def locate")[0]
    fixture = "from types import SimpleNamespace\nweb=SimpleNamespace(PAGE="+page+")\n"
    fixture += "def firefox"+tasks.split("def firefox")[1].split("def active")[0]
    fixture += "LIST = "+tasks.split("LIST = ")[1].split("def inspect")[0]
    (stage/"fixture.py").write_text(fixture)
    live = Path("local/firefox-modal-scope/observe_live.py").read_text().split("def focused")[0]
    (stage/"live.py").write_text(live.replace("0, 3000", "0, 15000"))
    (dest/"init.sh").write_bytes((matrix/"init.sh").read_bytes())
    trials = (matrix/"trials.sh").read_text().split("export CUA")[0]+"""
for pair in plain:4621 list:7654 nested:1935 blank:8543; do
    export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
    export XDG_RUNTIME_DIR="$HOME"
    setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 150 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
        export ACCESSIBILITY_ENABLED=1
        openbox >"$HOME/wm.log" 2>&1 &
        python3 -B observe.py "$@" >"$HOME/result"
    ' sh "${pair%:*}" "${pair#*:}" || { cat "$HOME/result"; exit 1; }
    cat "$HOME/result"
done
"""
    (dest/"trials.sh").write_text(trials)
    source = sp.check_output(["tar","-cf","-","observe.py","fixture.py","live.py","classify.py","local"], cwd=stage, env={"COPYFILE_DISABLE":"1","PATH":"/usr/bin:/bin"})
    docker("tar","xf","-",input=source)
    session = (matrix/"session.sh").read_text()
    session = session.split("sha256sum")[0]+"dpkg-query"+session.split("dpkg-query")[1]
    with (out/"rows").open("wb") as results, (out/"log").open("wb") as log:
        try:
            docker("sh","-ec",session.replace("timeout 2700","timeout 680"), stdout=results, stderr=log)
        finally:
            with (out/"console").open("wb") as console:
                docker("cat","/tmp/console",stdout=console)
