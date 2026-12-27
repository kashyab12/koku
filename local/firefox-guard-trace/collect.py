"""Only keep serial-verified evidence. The raw console stays in scratch."""
from pathlib import Path
from hashlib import sha256
import base64
import re
import sys

source, dest = map(Path, sys.argv[1:])
dest.mkdir()
serial = (source / "console").read_bytes().replace(b"\r", b"")
assert __debug__ and serial.count(b"\nCOMPLETE\n") == 1
for prefix, file in [(b"OBS ", "trace"), (b"{", "rows.jsonl")]:
    data = (source / file).read_bytes()
    assert [x for x in data.splitlines() if x.startswith(prefix)] == [
        x for x in serial.splitlines() if x.startswith(prefix)]
    (dest / file).write_bytes(data)
for content in re.findall(rb"^PROOF\n(.*?)^PROOFEND", serial, re.S | re.M):
    data = base64.b64decode(b"".join(content.split()), validate=True)
    (dest / (sha256(data).hexdigest() + ".png")).write_bytes(data)
