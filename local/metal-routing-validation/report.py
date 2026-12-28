"""Validate paired order and report all rounds including startup probes."""
import csv
import statistics
import sys

for file in sys.argv[1:]:
    with open(file) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2520
    print(file, "width phase variant count p50_us p95_us mean_us metal_count")
    for w in ("1919","3839"):
        by_size = [r for r in rows if r["width"] == w]
        setup = {r["setup_us"] for r in by_size}
        assert len(setup) == 1
        print(w, "setup_us", setup.pop())
        for phase in "sparse dense late dense2 still sparse2 alternating total".split():
            for j, v in enumerate(("cpu","legacy","adaptive")):
                group = [r for r in by_size if r["variant"] == v and
                         (phase == "total" or r["phase"] == phase)]
                assert len(group) == (420 if phase == "total" else 60)
                for n, r in enumerate(group):
                    i = n % 60
                    order = int(r["order"])
                    assert i == int(r["round"]) and 0 <= order < 3
                    assert ((2-order if i//3%2 else order)+i)%3 == j
                    assert r["path"] == "cpu" or (j and r["path"] == "metal")
                    if v == "adaptive" and (phase.startswith("dense") or
                                            (phase == "alternating" and i%2)):
                        assert r["path"] == "cpu"
                us = sorted(float(r["us"]) for r in group)
                print(w,phase,v,len(us),round(statistics.median(us),2),
                      us[len(us)*95//100-1],round(statistics.mean(us),2),
                      sum(r["path"]=="metal" for r in group))
