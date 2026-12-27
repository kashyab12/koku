import json
from collections import defaultdict
from pathlib import Path
from classify import flags, change, scope

groups = defaultdict(list)
for line in Path("rows.jsonl").read_text().splitlines():
    record = json.loads(line)
    groups[record["case"]].append(record)
assert list(groups) in (["plain","list","nested","blank"], ["timer","submit","delayed"])
for case, records in groups.items():
    footer = records.pop()
    assert footer["complete"]
    old = []
    last = 0
    print(case, len(records), "samples")
    for i, r in enumerate(records):
        assert r["seq"] == i+1 and last <= r["begin"] <= r["end"]
        last = r["end"]
        hits = r["hits"]
        assert len(hits) <= 3 and change(old,hits) == r["kind"]
        rows = r.get("rows", [])
        if rows or old != hits or len(hits)==3:
            assert sorted(hits) == sorted(a["id"] for a in rows)
        for a in rows:
            assert last <= a["at"] and a["path"][0][0] == a["id"]
            last = a["at"]
            assert flags(a["words"]) == a["flags"]
            assert scope(a["path"],1,None if r["phase"] == "load" else r["doc"]) == a["scope"]
        for a in rows:
            assert last <= a["done"]
            last = a["done"]
        if hits != old or r["phase"] in ("before","blank","open-late","close-late"):
            print(i+1,r["phase"],r["end"],hits,r["kind"])
            for a in rows:
                print(a["id"],a["path"][0][1],a["scope"],[k for k,v in (a["flags"] or {}).items() if v] if a["flags"] else "missing",a["at"]-r["end"])
        if r["kind"] == "gain":
            new, = set(hits)-set(old)
            assert rows[0]["id"] == new
            print("first subsequent omission",next((s["seq"] for s in records[i+1:] if new not in s["hits"]),None))
        old = hits
