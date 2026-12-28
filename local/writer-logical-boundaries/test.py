from copy import deepcopy
import json
from pathlib import Path
import sys
from compare import check, compare, one


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(args)


def tests():
    nodes = [{"id": str(i), "value": value, "count": len(value), "focus": not i,
              "showing": not i, "caret": 0, "index": i, "from": ["0"] if i else [],
              "to": [] if i else ["1"]} for i, value in enumerate(["a ", "bc"])]
    raw = dict(nodes=nodes, doc="a")
    m = ["a bc"]
    split = ["a ", "bc"]
    for model in (m, split):
        check(compare(model, raw, raw, model, True) == split, "positive")
    reject(compare, m, raw, raw, split, True)
    reject(compare, split, raw, dict(raw, doc="b"), split, True)
    for model in ([], ["a "], ["a bd"], ["a", " bc"], ["", "a bc"]):
        reject(compare, model, raw, raw, model, True)
    for i, key, value in [(0, "focus", False), (1, "focus", True), (0, "caret", 1),
                          (0, "showing", False), (1, "from", []), (1, "id", "0"),
                          (1, "value", "bd"), (1, "count", 3), (0, "to", ["1", "2"])]:
        changed = deepcopy(raw)
        changed["nodes"][i][key] = value
        reject(compare, m, changed, changed, m, True)
    reject(one, [])
    reject(one, [1, 2])


def audit(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    plan = json.loads(Path(__file__).with_name("plan.json").read_text())
    check([row["case"] for row in rows] == list(plan["cases"]), "schedule")
    p, split, suffix, small, large = rows
    for row in rows:
        case = row["case"]
        size, fragments, paragraphs = plan["cases"][case]
        check([n for n, _ in row["direct"]] == fragments and
              [n for n, _ in row["model"]] == paragraphs and
              row["font"] == [str(size)] * len(fragments), case)
        check(row["sibling"] == p["sibling"] and row["sibling"][0][0] == 26, "protected")
        check(row["original"] == (case not in ("split", "suffix")), case)
        check(row["rejected"] == ["url", "xid", "win", "pipe", "title", "model", "controller",
                                  "frame", "window", "text", "background"], "negative controls")
    check(p["direct"] == split["direct"] == split["model"], "counterexample")
    check(p["model"] == small["model"] == large["model"] != suffix["model"], "logic")
    check(p["direct"][0] == suffix["direct"][0] and p["direct"][1] != suffix["direct"][1], "tail")


tests()
audit(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results.jsonl"))
print("Synthetic refusals and five records passed")
