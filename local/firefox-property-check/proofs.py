"""Run inside the staged disconnected builder with the raw console on stdin."""
import base64
import hashlib
import json
from pathlib import Path
import re
import sys

from PIL import Image
sys.path.insert(0, "local/desktop-matrix")
import tasks

data = sys.stdin.read().replace("\r", "")
assert "\nCOMPLETE\n" in data
rows = {(r["arm"], r["seed"]): r for r in
        map(json.loads, re.findall("^\\{.*$", data, re.M))}
images = {}
for content in re.findall(r"^PROOF\n(.*?)^PROOFEND", data, re.S | re.M):
    image = base64.b64decode(content)
    images[hashlib.sha256(image).hexdigest()] = image
seen = set()
for arm, seed, digest in re.findall(r"^OBS proof (\w+):(\d+) (\w+)", data, re.M):
    row = rows[arm, seed]
    file = Path("/tmp") / f"{arm}-{seed}.png"
    file.write_bytes(images[digest])
    actual = tasks.inspect(Image.open(file))
    expected = ["edited", "intact", "ymemo"] if row["passed"] else row["after_failure"]
    print(file.name, digest, actual)
    assert actual == expected
    seen.add((arm, seed))
assert seen == rows.keys() and len(seen) == 4
