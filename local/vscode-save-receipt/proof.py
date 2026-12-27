"""Extract guest screenshots, retaining the row sequence."""
import base64
import re
import sys
from pathlib import Path

log = Path(sys.argv[1]).read_bytes()
for i, block in enumerate(re.findall(rb'^PROOF\n(.*?)^PROOFEND$', log, re.S | re.M),1):
    image = base64.b64decode(block)
    assert image.startswith(b'\x89PNG')
    Path(f'{sys.argv[2]}-{i}.png').write_bytes(image)
