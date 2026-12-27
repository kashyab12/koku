"""Check the archived observations only. New runs may differ."""
from pathlib import Path
import json
import re

here = Path(__file__).parent
for name in ("paired", "control"):
    trace = (here / (name + ".txt")).read_text()
    rows = list(map(json.loads, (here / (name + ".jsonl")).read_text().splitlines()))
    assert [(r["arm"], r["seed"]) for r in rows] == [
        ("cua", "4172"), ("mako", "4172"), ("mako", "8236"), ("cua", "8236")]
    for row in rows:
        for key in ("End", "x", "Enter", "y", "Escape"):
            assert sum(k == key for k, _ in row["steps_us"]) <= 1
    for start, end in ([(194, 196)] if name == "paired" else [(153, 198), (151, 196)]):
        stop = (f"OBS discarded y {start} {end} approved True" if name == "paired" else
                f"OBS stop phase=observed issued={start} latest={end} result=-3")
        segment = trace.split(f"OBS approved y {start}\n")[1]
        assert stop in segment
        burst = segment.split(stop)[0]
        assert all("OBS " + word not in burst for word in ("probe", "final", "dispatch"))
        matches = re.findall(
            rf"OBS property sender=:1\.1 bound=:1\.1 path=/org/a11y/atspi/accessible/(\d+) "
            rf"detail=accessible-parent gen=(\d+)->(\d+) tree={start} chain=0 sealed=0 sent=0 outside=0", burst)
        assert [(int(a), int(b)) for _, a, b in matches] == [(i, i+1) for i in range(start, end)]
        assert burst.count("OBS event ") == end-start
        if name == "paired":
            assert [p for p, _, _ in matches] == ["150", "151"]
            assert trace.count("OBS final key=y ") == 1 and trace.count("OBS dispatch ") == 5
            assert "OBS approved y 196" in segment.split(stop)[1]
            assert rows[2]["passed"] and rows[2]["discarded_tree_match"] == [True]
        else:
            assert "OBS final key=y " not in trace
        print(name, start, end, len(matches), "parent changes")
