"""Run from the driver root in the disposable Linux build container."""
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
pilot = Path("local/firefox-continuity")
with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp)
    for name in ("test.py", "experiment.diff", "fake.c", "cases.c", "run.py"):
        (target / name).write_bytes((pilot / name).read_bytes())
    # Bookworm's build-essential includes patch and lacks Git.
    run = target / "run.py"
    run.write_text(run.read_text().replace('["git", "apply", str(diff)]',
                                           '["patch", "-F0", "-p1", "-i", str(diff)]'))
    def test():
        subprocess.run(["python3", "-B", target / "test.py"], check=True)
    test()
    cases = target / "cases.c"
    src = cases.read_text()
    assert src.count("int main(void) {") == 1
    cases.write_text(src.replace("int main(void) {", (here / "lifetime.c").read_text()
                                 + "\nint main(void) {\n    lifetime_cases();"))
    test()
