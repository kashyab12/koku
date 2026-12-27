"""Apply the original checker to exactly the Firefox subset in order."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop-matrix"))
import check

if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    check.PLAN = [item for item in check.PLAN if item[1] == "firefox"]
    print(json.dumps(check.summary(rows), indent=2))
    sys.exit(int(any(not row["passed"] for row in rows)))
