"""Validate order and receipts, including all failures."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path("local/vscode-continuity").resolve()))
import report


def validate(rows):
    result = report.summary(rows)
    for row in rows:
        calls = row.get("calls", [])
        if calls != ["x", "Control+s"][:len(calls)]:
            raise ValueError("unexpected key sequence")
        native = row["arm"] == "mako"
        events = row.get("trace", [])
        emits = [line for line in events if line.startswith("emit ")]
        sends = [line for line in events if line.startswith("send ")]
        if len(emits) > len(calls) or len(sends) > len(calls):
            raise ValueError("duplicate dispatch")
        if row["passed"]:
            title = "A" + row["seed"] + ".txt"
            if len(calls) != 2 or row.get("titles") != ["● " + title, title]:
                raise ValueError("missing call or title witness")
            if native:
                stages = [line.split()[0] for line in events
                          if line.split()[0] in ("emit", "send", "outcome")]
                if stages != ["emit", "send", "outcome"] * 2 or sends != ["send 1"] * 2 or events.count("outcome 1") != 2:
                    raise ValueError("missing delivery or verification")
    return result


def drift(rows):
    if [r.get("injection") for r in rows] != ["stop", "refresh"]:
        raise ValueError("missing controlled sessions")
    for r in rows:
        if (r["arm"], r["seed"], r["calls"]) != ("mako", "4172", ["x", "Control+s"]):
            raise ValueError("wrong fixture or duplicate RUN")
        stages = [s for s in r["trace"] if not s.startswith("event ")]
        start = [i for i, s in enumerate(stages) if s.startswith("injected ")]
        if len(start) != 1 or stages[start[0]+1] != "pre -3":
            raise ValueError("no stale precondition")
        tail = stages[start[0]+2:]
        if sum(s.startswith("emit ") for s in stages[:start[0]]) != 1:
            raise ValueError("unexpected input before drift")
        if r["injection"] == "stop":
            if (tail or r["passed"] or r["failure"] != "RUN stale, cause none, verified 0"
                    or r["disk"] != ["clean", True] or r["audits"] != ["x"]):
                raise ValueError("unsafe stop")
        else:
            _, old, new, status = tail[0].split()
            if (not r["passed"] or r["disk"] != ["edited", True]
                    or r["titles"] != ["● A4172.txt", "A4172.txt"]
                    or r["audits"] != r["calls"] or int(new) <= int(old) or status != "1"
                    or tail[1:] != ["pre 1", "post 0", "emit " + new, "send 1", "outcome 1"]):
                raise ValueError("unsafe refresh")
    return "stop and refresh verified"


if __name__ == "__main__":
    rows = [json.loads(line) for line in sys.stdin]
    if sys.argv[1:] == ["drift"]:
        print(drift(rows))
    else:
        print(json.dumps(validate(rows), indent=2))
        sys.exit(int(any(not r["passed"] for r in rows)))
