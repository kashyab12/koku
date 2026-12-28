"""Host only. Check the pinned Debian archives before creating a fixture."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

h = Path(__file__).parent
cache = Path(sys.argv[1])/"debs"
cache.mkdir()
packages = (h.parent/"writer-reliability/packages").read_text().splitlines()
packages.extend((h/"extra").read_text().splitlines())


def stage(line):
    digest, url = line.split()
    path = cache/url.split("/")[-1]
    subprocess.run(["curl", "-qfsSL", url, "-o", str(path)], check=True)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(path.name)


with ThreadPoolExecutor(8) as pool:
    list(pool.map(stage, packages))
