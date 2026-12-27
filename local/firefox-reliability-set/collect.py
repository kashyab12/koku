"""Extract each serial PNG losslessly. Retain original session rows and traces."""
import base64
import hashlib
import re
import shutil
import sys
from pathlib import Path

source, dest = map(Path, sys.argv[1:])
dest.mkdir()
for guest in range(2):
    serial = (source / f"{guest}.console").read_bytes().replace(b"\r", b"")
    if b"\nCOMPLETE\n" not in serial:
        raise ValueError("incomplete serial log")
    for suffix in ("jsonl", "txt"):
        path = source / f"{guest}.{suffix}"
        shutil.copyfile(path, dest / path.name)
        prefix = b"{" if suffix == "jsonl" else b"OBS "
        lines = [line for line in serial.splitlines() if line.startswith(prefix)]
        if lines != [line for line in path.read_bytes().splitlines() if line.startswith(prefix)]:
            raise ValueError("session disagrees with serial")
    for content in re.findall(rb"^PROOF\n(.*?)^PROOFEND", serial, re.S | re.M):
        data = base64.b64decode(b"".join(content.split()), validate=True)
        (dest / (hashlib.sha256(data).hexdigest() + ".png")).write_bytes(data)
