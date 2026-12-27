import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("local/desktop-matrix").resolve()))
import check

check.PLAN = [p for p in check.PLAN if p[1] == "vscode"]
check.KEYS = {"vscode": check.KEYS["vscode"]}


def summary(rows, pilot=False):
    result = check.summary(rows, pilot)
    for r in rows:
        if r["passed"] and r["arm"] == "mako":
            if r["tree_match"] != [True, True] or len(r.get("page_bytes", [])) != 2:
                raise ValueError("missing editor observations")
            if sum(a[0] == 3 for a in r["reads"]) != len(r["tree_bytes"]):
                raise ValueError("missing read cost")
    return result


if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    print(json.dumps(summary(rows, sys.argv[1:] == ["pilot"]), indent=2))
    sys.exit(int(any(not r["passed"] for r in rows)))
