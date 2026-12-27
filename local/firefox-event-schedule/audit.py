"""From the driver root with Python 3 and Pillow. Read-only."""
from collections import Counter
from pathlib import Path
from statistics import median
import json

here = Path(__file__).resolve().parent
root = here / "results"
plan = [l.split() for l in (here / "schedule").read_text().splitlines()]
seeds = [s for arm,s in plan[::2]]
assert __debug__ and len(set(seeds)) == len(seeds) == 6
assert plan == [[a,s] for i,s in enumerate(seeds) for a in
                (("event","serial") if i%2 else ("serial","event"))]
# Use every guard-trace audit, replacing only its six-singletons input contract.
prior = Path("local/firefox-guard-trace/audit.py").read_text()
old = '''seeds = (here / "schedule").read_text().split()
assert len(set(seeds)) == len(seeds) == 6'''
assert prior.count(old) == 1
exec(prior.replace(old, 'seeds = [s for arm,s in plan]'),
     {"__file__": __file__, "plan": plan})
rows = list(map(json.loads, (root / "rows.jsonl").read_text().splitlines()))
blocks = (root / "trace").read_text().split("OBS fresh ")[1:]
keys = ["End", "x", "Enter", "y", "Escape"]
wins = Counter()
for i in range(0,12,2):
    won = [plan[j][0] for j in (i,i+1) if rows[j]["passed"]]
    wins[won[0] if len(won)==1 else "both" if won else "neither"] += 1
print("pairs", wins)
for arm in ("serial", "event"):
    attempted, ok, totals, decisions = (Counter() for _ in range(4))
    durations = []
    for (label, seed), row, block in zip(plan, rows, blocks):
        if label != arm:
            continue
        lines = block.splitlines()
        assert [l for l in lines if l.startswith("OBS arm ")] == ["OBS arm "+arm]
        assert seed == row["seed"]
        stages = [s for s,us in row["steps_us"]]
        for stage in ("launch","bind",*keys,"final"):
            attempted[stage] += int(stage=="final" or stage in stages)
            ok[stage] += int({"launch":"initial" in stages,"bind":bool(row.get("bound")),
                              "final":row["passed"]}.get(stage,stage in row["audits"]))
        if "workflow_us" in row:
            durations.append(row["workflow_us"])
        events = sum(l.startswith("OBS E ") for l in lines)
        totals["events"] += events
        cost = last = 0
        verify = Counter()
        for l in lines:
            if l.startswith("OBS G "):
                _,_,seq,key,phase,n,g,h,status,*rest = l.split()
                totals[phase] += 1
                if phase == "send" and status == "1":
                    totals["delivered"] += 1
                if phase == "verify":
                    verify[key] += 1
            if not l.startswith("OBS S "):
                continue
            _,_,key,phase,first,end,age,span,wakes,us,choice,status = l.split()
            first,end,age,span,wakes,us,status = map(int,(first,end,age,span,wakes,us,status))
            assert phase in ("tree","verify") and 1 <= int(key) <= 5
            assert last <= first <= end <= events and 100000 <= span <= 200000
            assert (choice=="control") == (arm=="serial")
            assert choice in ("control","silent","guard","cap","quiet","deadline")
            assert (status==1) == (choice not in ("guard","deadline"))
            assert wakes >= 0 and us >= 0 and (wakes or first==end)
            if choice in ("control","silent"):
                assert not wakes
            if phase == "verify":
                verify[key] -= 1
                assert verify[key] >= 0
            last = end
            cost += us
            decisions[phase,choice] += 1
            totals[phase+"_us"] += us
            totals[phase+"_wakes"] += wakes
            totals[phase+"_waited"] += int(wakes>0)
            totals[phase+"_callbacks"] += end-first
        print(arm,seed,"scheduler_us",cost,"workflow_us",row.get("workflow_us"),
              row.get("failure","pass"))
    for stage in ("launch","bind",*keys,"final"):
        print(arm,stage,ok[stage],"/",attempted[stage])
    print(arm,totals,decisions,"median workflow_us",median(durations) if durations else None)
