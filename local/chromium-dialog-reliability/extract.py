import base64
import json
from pathlib import Path
import re
import sys

root = Path(sys.argv[2])
root.mkdir()
log = Path(sys.argv[1]).read_bytes().replace(b'\r', b'')
with (root/'results.jsonl').open('w') as f:
    for line in log.splitlines():
        if line.startswith(b'{'):
            print(json.dumps(json.loads(line)), file=f)
for name, payload in re.findall(rb'^PNG ([a-z0-9-]+\.png)\n([A-Za-z0-9+/=\n]+?)\nENDPNG$', log, re.M):
    with (root/name.decode()).open('xb') as f:
        f.write(base64.b64decode(payload.replace(b'\n', b''), validate=True))
assert b'\nCOMPLETE\n' in log
