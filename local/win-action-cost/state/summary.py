"""Check the numbered sessions and summarize nearest-rank times."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import mean
import sys

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "raw"

broad = base.name == "broad"

def lines(name):
    return (base / name).read_text().splitlines()

def stats(xs):
    return "/".join(f"{sorted(xs)[math.ceil(len(xs)*q)-1]:.2f}" for q in (.5,.95)) if xs else "-"

def report(label, data):
    print(f"{label:15}", *(f"{stats(data[k]):>17}" for k in ("read","edit","press","launch")),
          f"{mean(data['cpu']):8.2f} {max(data['peak'])/2**20:6.2f}",
          f"{max(data['bytes'],default='-'):>7}")

assert lines("checks/checks.log") == "compile resolve hit resolve resolve resolve resolve".split()
assert lines("checks/passed.log")[0].startswith("one plan")
for name in ["nested-state-"+i for i in ("modal","duplicate","self")] + [f"race-{i}" for i in range(1,6)]:
    log = lines(name+".log")
    assert "refused" in log[0] and log[-1]=="complete"
print("p50/p95 ms, mean CPU ms/session, max peak MiB, max wire bytes/session")
print(f"{'arm':15}", *(f"{k:>17}" for k in ("read","edit","press","launch")), "     CPU   peak   bytes")
for style in ("standard","wpf","large"):
    large = style == "large"
    count = 2 if large and not broad else 10
    print(style, count*2, "per positive task per arm")
    for variant in ("action","state"):
        data = defaultdict(lambda:defaultdict(list))
        for session in ((33,35) if large else (32,34)):
            run = session if broad else session+10
            tag = f"{variant}-{run}-{style}"
            log = lines(tag+".log")
            assert log[-1]=="complete"
            drivers = ["mako"] if large else ["mako","cua"]
            if not large:
                data["cua"]["bytes"].append(sum(int(x.split()[-1]) for x in log if "cuaBytes" in x))
            tasks = ["read","edit","press"]
            if style=="standard":
                tasks += ["stale","minimized"]
                for test in ("hidden","duplicate","replacement","owned blocked","disabled","read-only","sticky cancellation"):
                    assert any(x.startswith(test) for x in log)
            sample = iter(csv.DictReader(lines(tag+".csv")))
            for task in tasks:
                positive = task in ("read","edit","press")
                for pair in range(count if positive else 4):
                    for pos,driver in enumerate(drivers if pair%2 else reversed(drivers),1):
                        r = next(sample)
                        assert [r[k] for k in ("task","run","pair","order","driver")] == [
                            task,str(run),str(pair),str(pos),driver]
                        status = "refused" if task=="minimized" and driver=="cua" else "stale"
                        assert r["status"] == ("ok" if positive else status)
                        if positive:
                            data[driver][task].append(float(r["total_us"])/1000)
            assert next(sample,None) is None
            usage=list(csv.DictReader(lines(tag+"-usage.csv")))
            for driver,entry in zip(drivers,log):
                group=[r for r in usage if r["driver"]==driver]
                assert [r["task"] for r in group]==tasks
                data[driver]["launch"].append(float(entry.split()[-1]))
                data[driver]["cpu"].append(sum(int(r["cpu_100ns"]) for r in group)/10000)
                data[driver]["peak"].append(max(int(r["peak_working_set_bytes"]) for r in group))
            if (broad and large and variant=="state") or tag in ("state-44-wpf","state-45-large"):
                failure=lines(tag+"-worker.failure" if not broad else f"state{run}failure.log")
                assert any("-6," in x for x in failure)
                assert not (base/(tag+"-worker.log")).exists()
                continue
            worker=lines(tag+"-worker.log")
            assert worker[0].endswith("exit 0") and worker[-1]=="complete"
            w=json.loads(worker[1])
            assert w["clicks"]==count and w["changes"]==2*count
            d=data["worker"]
            for task in ("edit","press"):
                assert len(w[task])==count
                d[task].extend(w[task])
            d["launch"].append(w["launch"])
            d["cpu"].append((w["end"][0]-w["idle"][0])/10000)
            d["peak"].append(w["end"][1])
            d["bytes"].append(w["pipeBytes"])
        for driver in drivers+["worker"]:
            if driver in data:
                if driver=="worker" and len(data[driver]["edit"])!=2*count:
                    print("One failed session. Worker timings below cover",len(data[driver]["edit"]),"per task.")
                report(variant+" "+driver,data[driver])
            else:
                print(variant,driver,"two failed sessions, no timings")
if not broad:
    assert (base/"direct.failure").exists()
    print("Direct session failed without final audit. No timings.")
    sys.exit(0)
direct=json.loads((base/"direct/direct.json").read_text())
assert direct["clicks"]==60
print("Win32 refresh, probe, press and independent audit, 30 pairs")
for name,w in direct["results"].items():
    assert len(w["press"])==30
    d=defaultdict(list,press=w["press"],launch=[w["launch"]],peak=[w["end"][1]],
                  cpu=[(w["end"][0]-w["idle"][0])/10000])
    report(name,d)
print("State faster pairs",sum(b<a for a,b in zip(*(direct["results"][v]["press"] for v in ("action","state")))))
