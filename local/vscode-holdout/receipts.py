"""Keep failed sessions in plan order. Reject missing independent witnesses."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("local/vscode-continuity").resolve()))
import report

report.check.PLAN = [(arm, "vscode", case) for arm, case in
                     (("mako", "brief"), ("cua", "brief"), ("cua", "ledger"), ("mako", "ledger"))]
titles = {"brief": "River notes.txt", "ledger": "coast-archive.log"}


def verify(row):
    keys = ["x", "Control+s"]
    calls = row.get("calls", [])
    if calls != keys[:len(calls)]:
        raise ValueError("unexpected RUN sequence")
    trace = [s for s in row.get("trace", []) if not s.startswith("event ")]
    emits = [s for s in trace if s.startswith("emit ")]
    if len(emits) > len(calls):
        raise ValueError("extra dispatch")
    if row["passed"]:
        title = titles[row["seed"]]
        if (calls != keys or row["audits"] != keys or row["titles"] != ["● "+title, title]
                or row["focus"][-5:] != [[1, True]]*5 or row["disk"] != ["edited", True]):
            raise ValueError("incomplete evidence")
        if row["arm"] == "mako":
            if len(emits) != 2 or trace.count("send 1") != 2 or trace.count("outcome 1") != 2:
                raise ValueError("missing verified emission")
            for i, line in enumerate(trace):
                if not line.startswith("emit "):
                    continue
                if trace[i-2:i+3] != ["pre 1", "post 0", line, "send 1", "outcome 1"]:
                    raise ValueError("unverified dispatch")
    return trace


def normal(rows):
    result = report.summary(rows)
    refreshed = []
    for row in rows:
        trace = verify(row)
        if "injection" in row or any(s.startswith("injected ") for s in trace):
            raise ValueError("unexpected injection")
        if row["passed"] and row["arm"] == "mako":
            # OPEN resets the generation. Restrict comparisons to Save.
            save = trace[trace.index("outcome 1")+1:]
            observations = [s.split() for s in save if s.startswith("observe ")]
            for i, (_, old, new, status) in enumerate(observations):
                if status != "1" or int(new) < int(old) or (i and int(new) == int(old)):
                    raise ValueError("invalid observation")
                if new != old:
                    refreshed.append([row["seed"], int(old), int(new)])
            if not observations or save[-3] != "emit "+observations[-1][2]:
                raise ValueError("wrong generation")
    result["spontaneous_verified_save_advances"] = refreshed
    return result


def injected(rows, case="ledger"):
    if [r.get("injection") for r in rows] != ["stop", "refresh"]:
        raise ValueError("diagnostic order")
    for row in rows:
        trace = verify(row)
        if row["arm"] != "mako" or row["seed"] != case or row["calls"] != ["x", "Control+s"]:
            raise ValueError("wrong diagnostic")
        marker, = [i for i, s in enumerate(trace) if s.startswith("injected ")]
        if trace[marker+1] != "pre -3" or sum(s.startswith("emit ") for s in trace[:marker]) != 1:
            raise ValueError("no stale Save sample")
        tail = trace[marker+2:]
        if row["injection"] == "stop":
            if (tail or row["passed"] or row["failure"] != "RUN stale, cause none, verified 0"
                    or row["disk"] != ["clean", True] or row["audits"] != ["x"]):
                raise ValueError("unsafe stop")
        else:
            generation = trace[marker].split()[1]
            for _ in range(3):
                op, old, new, status = tail[0].split()
                if op != "observe" or old != generation or int(new) <= int(old) or status != "1":
                    raise ValueError("invalid refresh generation")
                generation = new
                if tail[1] != "pre -3":
                    break
                tail = tail[2:]
            else:
                raise ValueError("sample budget exceeded")
            if not row["passed"] or tail[1:] != ["pre 1", "post 0", "emit "+new, "send 1", "outcome 1"]:
                raise ValueError("unverified refresh")
    return "stop and refresh verified"


def retained(rows):
    """Check the recorded failure evidence separately from successful controls."""
    if [r.get("injection") for r in rows] != ["stop", "refresh"]:
        raise ValueError("missing failed diagnostic")
    for r in rows:
        trace = verify(r)
        if (r["passed"] or r["arm"] != "mako" or r["seed"] != "ledger"
                or r["disk"] != ["clean", True] or any(s.startswith("injected ") for s in trace)
                or sum(s.startswith("emit ") for s in trace) != 1 or trace.count("outcome 1") != 1):
            raise ValueError("unexpected ledger evidence")
    stop, refresh = rows
    if (stop["calls"] != ["x"] or stop["failure"] != "edit mismatch" or stop["focus"][-1] != [0, False]
            or refresh["calls"] != ["x", "Control+s"] or refresh["trace"][-1] != "pre -1"
            or refresh["failure"] != "RUN refused, cause none, verified 0"):
        raise ValueError("different failure")
    return "two pre-injection failures retained"


if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    print(json.dumps({"normal": normal, "injected": injected, "retained": retained,
                      "brief": lambda r: injected(r, "brief")}[sys.argv[1]](rows), indent=2))
