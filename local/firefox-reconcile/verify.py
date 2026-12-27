"""From driver root or staged /work with the reliability checker available."""
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path("local/firefox-reliability-set").resolve()))
import check

assert __debug__
here = Path(__file__).resolve().parent
root = here / "results"
plan = re.search("for item in (.*?); do", (here/"stage.py").read_text())[1].split()
trace = (root/"0.txt").read_text()
assert re.findall("^OBS planned (.*)$", trace, re.M) == plan
check.schedule = lambda _: [("mako", item.split(":")[1]) for item in plan]
rows = list(map(json.loads, (root/"0.jsonl").read_text().splitlines()))
used, slips = set(), {}

def pixels(seed, digest):
    assert re.fullmatch("[a-f0-9]{64}", digest)
    data = (root/(digest+".png")).read_bytes()
    assert check.sha256(data).hexdigest() == digest
    used.add(digest)
    with check.Image.open(check.BytesIO(data)) as image:
        assert image.mode == "RGB" and image.size == (1280,1024)
        x,y = check.tasks.web.locate(image,(22,105,88))
        slip = image.crop((x,y+168,x+256,y+380)).tobytes()
        assert slips.setdefault(seed,slip) == slip
        return check.tasks.inspect(image)

check.check_guest(0,rows,trace,pixels)
assert len(set(slips.values())) == len(slips)
assert used == {p.stem for p in root.glob("*.png")}
for item,row,block in zip(plan,rows,trace.split("OBS fresh ")[1:],strict=True):
    key,seed = item.split(":")
    dropped = re.findall("^OBS dropped (.*)$",block,re.M)
    calls = re.findall("^OBS final key=(.*?) ",block,re.M)
    assert not row["passed"] and row["seed"] == seed
    assert calls == ["End","x","Enter"][:len(calls)]
    if dropped:
        assert dropped == [key] and calls[-1] == row["unknown"] == key
        assert len(re.findall("^OBS dispatch [0-9]+ 1$",block,re.M)) == len(calls)
        assert not re.search("^OBS (final|dispatch|approved) ",block.split("OBS dropped")[1],re.M)
    if "unknown" in row:
        assert row["closed"] and row["failure"].startswith("RUN unknown,")
        assert len(re.findall("^OBS dispatch ",block,re.M)) == len(calls)
        assert calls[-1] == row["unknown"]
        assert row["attempts"] == calls and row["stage"] == row["unknown"]
    obs = row.get("observation",{})
    if obs.get("state") in ("expected","conflicting"):
        key = row["unknown"]
        a,b = obs["samples"]
        assert a == b and a["guard"] == "B"+seed
        assert (obs["state"] == "expected") == (a["text"] == ("memo" if key=="Enter" else "xA"+seed))
        paths = [x[1].split("/")[-1] for x in a["chain"]]
        pin = re.search("^OBS scope End False (.*)$",block,re.M)[1].split()
        assert paths[3:] == pin[3:] and (key=="Enter" or paths==pin)
        assert a["hits"] == [a["chain"][i] for i in ([2,0] if key=="Enter" else [0])]
    print(item,"dropped" if dropped else "no drop",row["failure"],obs.get("state","-"),
          obs.get("reason",row.get("pin_error","-")),row.get("after_failure"),"dispatch checks",calls)
print(len(used),"unique PNGs")
