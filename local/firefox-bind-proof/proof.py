"""Read a single guest console in the disconnected builder."""
import base64
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, "local/desktop-matrix")
import tasks

data = sys.stdin.read().replace("\r", "")
assert "\nCOMPLETE\n" in data and __debug__
images = {}
for content in re.findall(r"^PROOF\n(.*?)^PROOFEND", data, re.S | re.M):
    image = base64.b64decode(content)
    images[hashlib.sha256(image).hexdigest()] = image
rows = list(map(json.loads, re.findall(r"^\{.*$", data, re.M)))
refs = re.findall(r"^OBS proof (\w+):(\d+) (\w+)", data, re.M)
assert len(rows) == len(refs)
for i, (row, (arm, seed, digest)) in enumerate(zip(rows, refs)):
    assert (arm, seed) == (row["arm"], row["seed"])
    name = f"{i}-{arm}-{seed}.png"
    pixels = tasks.inspect(Image.open(io.BytesIO(images[digest])))
    expected = ["edited", "intact", "ymemo"] if row["passed"] and not row.get("diagnostic") else row["after_failure"]
    print(name, digest, pixels)
    assert pixels == expected
    (Path("/tmp") / name).write_bytes(images[digest])
