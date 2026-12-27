import json
from pathlib import Path
from classify import flags

data = [json.loads(line) for line in Path("timed/rows.jsonl").read_text().splitlines()]
assert [(r["case"], r["seq"]) for r in data if r.get("kind") == "gain"] == [("submit",357),("delayed",214)]
for case, seq, omitted, bit in [("submit",357,358,"stale"), ("delayed",214,217,"modal")]:
    records = {r["seq"]:r for r in data if r["case"]==case and "seq" in r}
    assert records[seq-1]["hits"] == records[omitted]["hits"] == [9,10]
    assert all(records[i]["hits"] == [9,10,12] for i in range(seq,omitted))
    new, entry, dialog = records[seq]["rows"]
    for a, expected in [(new,bit),(entry,"focused"),(dialog,"modal")]:
        for words in (a["words"],a["after"]):
            assert [k for k,v in flags(words).items() if v] == [expected]
        assert all(n == 1 for _,_,n in a["path"][:-1])
    assert entry["path"][2:] == dialog["path"]
    if case == "submit":
        assert new["path"][0][1] == "document web"
        assert new["path"][-2:] == dialog["path"][-2:]
        assert {x[0] for x in new["path"]} & {x[0] for x in dialog["path"]} == {8,1}
    else:
        assert new["path"][0][1] == "dialog" and new["path"][1:] == dialog["path"]
print("PASS both archived gains and subsequent omissions")
