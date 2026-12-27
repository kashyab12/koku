"""Check archived trials without requiring VS Code."""
import hashlib
import json
from pathlib import Path

home = Path(__file__).resolve().parent
target = "coast-archive.log"
a = b"Watch at sunset\n" + b"".join(
    b"row %06d | marsh | tide %03d | west channel\n" % (i, i*17 % 109)
    for i in range(43001))
b = a + b"protected tail\n"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def buffers(s, moved, changed, saved):
    assert s["active"] == s["selected"] == int(moved)
    assert s["count"] == 2 and s["groups"] == 1 and s["focused"]
    assert s["events"] == [["change",0,2],["save",0,2]][:int(changed)+int(saved)]
    x,y = s["buffers"]
    assert x["pinned"] and y["pinned"]
    assert x["active"] is not moved and y["active"] is moved
    assert x["hash"] == sha(b"x"+a if changed else a) and y["hash"] == sha(b)
    assert x["dirty"] is (changed and not saved) and not y["dirty"]
    assert x["version"] == 1+int(changed) and y["version"] == 1


def verify(r):
    mode = r["profile"]
    ordinary = mode == "control"
    seeded = mode == "seeded"
    keys = ["x","Control+s"][:{"control":2,"save":1,"edit":0,"seeded":0}[mode]]
    assert r.get("calls",[]) == r["audits"] == keys
    assert r["passed"] is ordinary
    assert r["disk"] == ["edited" if ordinary else "clean", True]
    assert r.get("page_bytes",[]) == [22471,22472][:0 if seeded else 1+ordinary]
    assert r["tree_match"] == [True]*len(r.get("page_bytes",[]))
    trace = [e for e in r["trace"] if e.startswith(("emit ","send ","outcome "))]
    assert len(trace) == 3*len(keys)
    for i,key in enumerate(keys):
        emit,sent,result = trace[3*i:3*i+3]
        assert emit.startswith("emit ") and emit.split()[2:] == [key]
        assert sent == "send 1" and result == "outcome 1"
    labels = ["start","edit"]
    if seeded:
        labels.append("seed")
    if mode != "edit":
        labels.append("save")
    if not ordinary:
        labels += ["moved","recheck"]
        assert r["failure"] == "identity" and r["fixture_veto"] == ("save" if seeded else mode)
        for side in ("before","after"):
            v = r[side]
            dirty = mode in ("save","seeded") and side == "before"
            assert v["count"] == 1 and v["name"] == target
            assert v["same_proxy"] is (side == "before")
            assert v["clean"] is not dirty and v["dirty"] is dirty
            assert v["title"] == ("● " if dirty else "")+target
            assert v["files"] == ["clean", True]
            assert v["page"] == sha((b"x" if dirty else b"")+a[:22471])
    history = collapse(r)
    for item,label in zip(history,labels+["end"],strict=True):
        assert item["label"] == label
        assert item["op"] == ("switch" if label == "moved" else "seed" if label == "seed" else "read")
        buffers(item["state"], not ordinary and label in ("moved","recheck","end"),
                (bool(keys) or seeded) and label not in ("start","edit"), ordinary and label == "end")


def collapse(r):
    # A generation change may invalidate an acquisition. Repeated reads
    # must be identical, with no extra switch, mutation or replacement.
    history = []
    for item in r["oracle"]:
        if item["label"] in ("edit","save") and history and item == history[-1]:
            continue
        history.append(item)
    return history


def stopped(r, kind):
    assert not r["passed"] and r["disk"] == ["clean",True]
    assert r["failure"] == kind and "fixture_veto" not in r
    if kind == "extension unavailable":
        assert not r["trace"] and "calls" not in r and "oracle" not in r
        return
    edited = len(r["calls"]) == 2 or kind == "Error"
    assert r["calls"] == (["x","Control+s"] if edited and kind != "Error" else ["x"])
    assert r["audits"] == (["x"] if edited else [])
    trace = [e for e in r["trace"] if e.startswith(("emit ","send ","outcome "))]
    if edited:
        assert trace[0].split()[2:] == ["x"] and trace[1:] == ["send 1","outcome 1"]
        if kind == "Error":
            assert "before" not in r and r["profile"] == "save"
        else:
            assert "deny invalidated -1" in r["trace"]
    else:
        assert not trace
        if kind.startswith("RUN refused"):
            assert r["trace"][-1] == "pre -1"
    for item,label in zip(collapse(r),["start","edit"]+(["save"] if edited else [])+["end"],strict=True):
        assert item["label"] == label and item["op"] == "read"
        buffers(item["state"],False,edited and label in ("save","end"),False)


def boot(n, cases):
    name = f"boot{n}"
    lines = (home/(name+".jsonl")).read_text().splitlines()
    markers = (home/(name+".txt")).read_text().splitlines()
    for marker in ("WORKER_OK","EDITOR_OK","IDENTITY_OK","code.gz: OK"):
        assert markers.count(marker) == 1
    for i,(line,(mode,reason)) in enumerate(zip(lines,cases,strict=True),1):
        r = json.loads(line)
        assert r["profile"] == mode and r["target"] == target
        assert r["original_bytes"] == len(a) and r["sibling_bytes"] == len(b)
        assert (home/f"{name}-{i}.png").read_bytes().startswith(b"\x89PNG")
        if reason:
            stopped(r,reason)
        else:
            verify(r)
        print(name,i,mode,reason or r.get("fixture_veto","saved"),"OK")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    stale = "RUN stale, cause none, verified 0"
    refused = "RUN refused, cause none, verified 0"
    boot(1,[(m,"extension unavailable") for m in ("control","save","edit")])
    boot(2,[("control",refused),("save",stale),("edit",None)])
    boot(3,[("save",stale),("control",stale),("save","Error")])
    boot(4,[("save",refused),("control",None),("save",refused),("control",refused)])
    boot(5,[("save",None),("save",None),("seeded",None)])
