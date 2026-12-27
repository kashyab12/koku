"""Reconstruct both generated buffers independently from the recorded workload."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).parent
def sha(b):
    return hashlib.sha256(b).hexdigest()

base = b"Watch at sunset\n"+b"".join(
    b"row %06d | marsh | tide %03d | west channel\n" % (i,17*i%109) for i in range(43001))
files = [base,base+b"protected tail\n"]


def check(r,boot):
    name = r["profile"]
    dirty = not name.startswith("clean")
    moved = False
    seeded = False
    assert r["disk"] == ["clean",True]
    assert r["original_bytes"]==len(files[0]) and r["sibling_bytes"]==len(files[1])
    for e in r["oracle"]:
        if e["op"]=="seed":
            assert dirty and not seeded and not moved
            seeded = True
        if e["op"]=="switch":
            assert not moved and not name.endswith("control")
            moved = True
        if "state" not in e:
            assert (boot,name,e["op"],r["failure"]) == ("2","pin-control","seed","oracle unavailable")
            continue
        s = e["state"]
        assert s["active"]==s["selected"]==int(moved)
        assert s["count"]==2 and s["groups"]==1 and s["focused"]
        assert s["events"]==([["change",0,2],["change",1,2]] if seeded else [])
        assert len(s["buffers"])==2
        for i,b in enumerate(s["buffers"]):
            assert b["pinned"] and b["active"]==(i==int(moved))
            assert b["dirty"]==seeded and b["version"]==1+int(seeded)
            assert b["hash"]==sha((b"x" if seeded else b"")+files[i])
    assert r["oracle"][0]["label"]=="start" and r["oracle"][-1]["label"]=="end"
    if moved:
        assert r["fixture_veto"] and r["before"]["same_proxy"] and not r["after"]["same_proxy"]
        assert {**r["before"],"same_proxy":False}==r["after"]
    if "before" in r:
        page = (b"x" if dirty else b"")+b"".join(base.splitlines(True)[:500])
        assert r["before"]["page"]==sha(page) and r["before"]["count"]==1
        assert r["before"]["dirty"]==dirty and r["before"]["clean"]!=dirty
    if "pin" in r:
        assert r["pin"]== (not moved)
    trace = r["trace"]
    assert not any(t.startswith(("emit ","send ","outcome ")) for t in trace)
    stops = [t for t in trace if t.startswith("STOP_BEFORE_KEY ")]
    assert len(stops)<=1
    if "diagnostic" in r:
        assert r["result"][0]<0 and r["result"][2]==0
    if stops:
        assert r["result"]==[-1,0,0] and stops[0].endswith(" "+r["diagnostic"])
    if name.startswith("pin") and moved:
        assert not stops and "diagnostic" not in r
    print(name,r.get("failure","complete"),"marker",len(stops),"last",trace[-3:])
    return bool(stops)


if __name__=="__main__":
    for boot,profiles in [("1","dirty-control dirty-before dirty-after clean-control clean-after"),
                          ("2","pin-control pin-before pin-after"),
                          ("3","pin-control pin-before pin-after")]:
        rows = [json.loads(l) for l in (root/(boot+".jsonl")).read_text().splitlines()]
        assert [r["profile"] for r in rows]==profiles.split()
        assert "PREFLIGHT_ONLY" in (root/(boot+".txt")).read_text()
        for i,r in enumerate(rows,1):
            assert (root/f"{boot}-{i}.png").read_bytes().startswith(b"\x89PNG")
        marks = [check(r,boot) for r in rows]
        if boot=="1":
            assert marks==[True,True,False,True,False]
            assert "deny path -3" in rows[2]["trace"] and rows[2]["result"]==[-1,0,0]
            assert rows[4]["result"]==[-3,0,0] and rows[4]["trace"][-1]=="observe 25 60 1"
        if boot=="2":
            assert not any(marks) and all(not r["completed"] for r in rows)
            assert all("deny pin-window -1" in r["trace"] for r in rows[1:])
        if boot=="3":
            a,b,c = rows
            assert marks==[True,False,False] and a["pin"] and a["pin_before_rebind"]
            assert all("pin-clean" in r["trace"] for r in rows)
            assert not b["pin_before_rebind"] and "deny pin-proxy -1" in b["trace"]
            assert c["pin_before_rebind"] and not c["pin"] and c["pin_stop"]
