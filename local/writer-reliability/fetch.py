"""Host-side preparation only. No connection from the fixture."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

cache = Path(sys.argv[1])
(cache / "debs").mkdir(parents=True, exist_ok=True)
version = "0.86.1-nightly.20261225.51723782266"
commit = "6d0ed90e7ed372a47125dd87e5144eb5b814a46c"


def fetch(item):
    expected, url, path = item
    if not path.exists():
        subprocess.run(["curl", "-qfsSL", url, "-o", str(path)], check=True)
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(str(path))


files = [
    ("b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790",
     f"https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v{version}/cua-driver-rs-{version}-linux-arm64-binary.tar.gz",
     cache / "cua.gz"),
    ("94c9501d7a255bd0d14e39d602c550c9211b9ab675590e481bd0938f7fb121e6",
     f"https://raw.githubusercontent.com/trycua/cua/{commit}/scripts/ci/cua-driver-live-smoke/smoke.py",
     cache / "smoke.py"),
]
for line in Path(__file__).with_name("packages").read_text().splitlines():
    checksum, url = line.split()
    files.append((checksum, url, cache / "debs" / url.split("/")[-1]))
if set((cache / "debs").iterdir()) - {path for _, _, path in files}:
    raise ValueError("unexpected package")
with ThreadPoolExecutor(8) as pool:
    list(pool.map(fetch, files))
