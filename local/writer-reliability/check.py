"""Reject incomplete, reordered or inconsistent Writer evidence."""
import json
from pathlib import Path
import re
import sys

from contract import PLAN, ACTIONS, STEPS, AUDITS, digest, documents
for name in ["office-matrix", "app-holdout"]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / name))
from office import document


def positive(n):
    return type(n) is int and n > 0


def complete(row):
    if (row.get("passed") is not True or "error" in row or row["app"] != "writer"
            or row["stage"] != "teardown" or row["fixture_closed"] is not True
            or row["effects"] != ACTIONS + ["reopen"] or row["decoy_intact"] is not True
            or row["target_after"] != "edited" or row["receipts"] != ["stale refused", "x", "Control+s"]):
        return False
    observations = row["observations"]
    if len(observations) != 3 or not all(
            positive(o["nodes"]) and o["text_visible"] is True and
            (row["arm"] == "cua" or (type(o["stale_reads"]) is int and 0 <= o["stale_reads"] < 5))
            for o in observations):
        return False
    steps = row["steps_us"]
    if ([name for name, us in steps] != STEPS or not all(positive(us) for name, us in steps)
            or not positive(row["workflow_us"]) or not positive(row["total_us"])
            or row["workflow_us"] < sum(us for _, us in steps[2:-2])
            or row["total_us"] < row["workflow_us"] + sum(us for _, us in steps[:2]+steps[-2:])):
        return False
    original, guard, source, protected = documents(row["layout"], row["nonce"], document)
    checks = row["checks"]
    if len(checks) != len(AUDITS):
        return False
    saved = checks[5][2]
    if not re.fullmatch("[0-9a-f]{64}", saved) or saved == digest(source):
        return False
    return checks == [[label, digest((original if i < 3 else "x"+original).encode()),
                       digest(source) if i < 5 else saved, digest(guard.encode()), digest(protected)]
                      for i, label in enumerate(AUDITS)]


def check(rows):
    if [(r["env"], r["layout"], r["arm"]) for r in rows] != PLAN:
        raise ValueError("expected one ordered schedule")
    nonces = [r["nonce"] for r in rows if r.get("stage") != "wrapper"]
    if len(set(nonces)) != len(nonces) or any(not re.fullmatch("[0-9a-f]{16}", s) for s in nonces):
        raise ValueError("missing or repeated fixture identity")
    return [complete(r) for r in rows]


if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    flags = check(rows)
    for trial, row, ok in zip(PLAN, rows, flags):
        print(*trial, "verified" if ok else "incomplete", row["stage"], row.get("error", ""))
    sys.exit(0 if all(flags) else 1)
