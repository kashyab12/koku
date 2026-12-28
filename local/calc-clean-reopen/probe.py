from launcher import path, launch, check
from lifecycle import shutdown
from hashlib import sha256
import json

before = path.read_bytes()
probe = launch(path)
events = []
try:
    shutdown(probe, path, True, events)
    check(path.read_bytes()==before, 'probe drift')
    print('STABLE',sha256(before).hexdigest())
finally:
    print('LIFE', json.dumps(events))
