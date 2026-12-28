set -eu
w=$(cd "$(dirname "$0")" && pwd)
(cd "$w" && shasum -a 256 -c frozen.sha256)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/chromium-guest-scheduling"
t=$tmp/chromium-guest-scheduling
cp local/chromium-form-readiness/check.py "$t/"
cp "$w/slots.txt" "$t/"
ln -s "$w/results" "$t/results"
python3 -B "$t/check.py" --archive > "$tmp/summary"
diff "$w/summary.txt" "$tmp/summary"
python3 -B - "$w" <<'PY'
import base64,gzip,json,statistics,sys
from pathlib import Path
assert __debug__
w=Path(sys.argv[1])
launch={4:[],2:[]}
print('boot cpu slot startup_us title_us bind_us network_timeout storage_timeout restart passed')
for boot,cpu in enumerate([4,2,2,4],1):
    root=w/f'results/boot{boot}'
    assert (root/'exit').read_text()=='0\n'
    log=(root/'console').read_text()
    assert log.startswith(f'BOOT\nONLINE 0-{cpu-1}\nPASS pin and proof\nPASS plan boundaries\n')
    assert 'SLOT_FAILED' not in log
    for part in log.split('\nSLOT ')[1:]:
        slot=part.splitlines()[0]
        row,=[json.loads(s) for s in part.splitlines() if s.startswith('{')]
        steps=dict(row['steps_us'])
        data=gzip.decompress(base64.b64decode(part.split('\nLOG_GZIP\n')[1].split('\nENDLOG')[0]))
        assert b'Terminating current process after 15 seconds with no connection' not in data
        assert b'Network service crashed or was terminated' not in data
        for role in ('network.mojom.NetworkService','storage.mojom.StorageService'):
            assert role in part
        assert row['passed'] and len(row['audits'])==5
        print(boot,cpu,slot,steps['startup'],steps['launch'],steps['bind'],0,0,0,row['passed'])
        launch[cpu].append(steps['launch'])
for cpu,times in launch.items():
    assert len(times)==6
    print(cpu,'median_us',statistics.median(times))
print('2 minus 4 us', [b-a for a,b in zip(launch[4],launch[2])])
PY
