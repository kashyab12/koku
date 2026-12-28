import json
import os
from pathlib import Path
from audit import disk, require
from run import launch, direct, Atspi
from observe import read
from lifecycle import shutdown

require(os.getuid() == 65534 and os.listdir("/sys/class/net") == ["lo"]
        and Path("/.dockerenv").is_file() and Path.cwd() == Path("/work"), "guest")
path = Path.home()/"order-10.fodt"
text, _, data, _ = direct.fixture("primary", "0123456789abcdef")
with path.open("xb") as stream:
    stream.write(data)
stamp = disk(path, [text])
events = []
try:
    Atspi.get_desktop(0)
    instance = launch(path, "probe")
    require(read(instance, True)[:2] == ([text], [text[:3787], text[3787:]]), "content")
    shutdown(instance, path, "probe", True, events)
    require(disk(path, [text]) == stamp, "drift")
    events[0]["stable"] = stamp[1]
finally:
    print(json.dumps(dict(probe=events)), flush=True)
