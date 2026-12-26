"""Manual macOS RSS check for a fake 1080p session. Use a --with-fake build."""
from pathlib import Path
from statistics import median
import subprocess
import sys

from client import CLOSE, FRAME, Worker, words


def sample(directory):
    with Worker(str(directory / "worker"), str(directory / "md_fake.so")) as worker:
        def rss():
            return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(worker.proc.pid)]))

        if worker.bind(42, "1080p").status != 1:
            raise RuntimeError("fake bind failed")
        before = rss()
        size = 1920 * 1080 * 4
        if len(worker.call(FRAME, words(size)).data) != size:
            raise RuntimeError("incomplete frame")
        ready = rss()
        if worker.call(CLOSE).status != 1:
            raise RuntimeError("close failed")
        return before, ready, rss()


if __name__ == "__main__":
    if sys.platform != "darwin" or len(sys.argv) != 2:
        raise SystemExit("macOS only: check_residency.py FAKE_BUILD_DIRECTORY")
    path = Path(sys.argv[1]).resolve()
    rows = [sample(path) for _ in range(8)]
    print("Median RSS KiB at bind, frame and close:", *map(median, zip(*rows)))
