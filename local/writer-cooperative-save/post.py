"""Disk-only comparison after the second session exited."""
from pathlib import Path
import json
from forensic import inspect_saved, content, fingerprint, require, o

nonce = json.loads(Path(__file__).with_name("plan.json").read_text())["nonce"]
expected = "x"+content("long", nonce)
guard = "protected "+nonce
folders = [p.parent for p in Path("/tmp").glob("tmp.*/order-10.fodt") if p.stat().st_size > 10000]
require(len(folders) == 2, "copies")
records = []
for folder in folders:
    a, b = inspect_saved(folder, expected, guard)
    require((folder/"order-01.fodt").read_bytes() == o.document(folder/"order-01.fodt", guard), "guard")
    records.append(dict(xml=fingerprint([expected]), marker=3788, file=a[1], guardFile=b[1]))
require(records[0] == records[1], "copies differ")
print(json.dumps(records))
