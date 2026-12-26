"""Summarize monotonic process-local checkpoints. Read only aggregate-safe fields."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import json
import sys


def metrics(row):
    times = defaultdict(list)
    previous = 0
    for name, t in row["marks"]:
        assert t >= previous
        previous = t
        times[name].append(t)
    for name, count in dict(metadata=1, list=1, spawn=6, ready=6, loaded=6,
                            session_begin=8, grant=6).items():
        assert len(times[name]) == count, name
    assert len(times["list_windows.task"]) == 13
    assert row["firstBytes"] > row["repeatBytes"]
    assert row["resetCellBytes"] == row["pureBytes"] > row["pureRepeatBytes"]

    def span(a, b, i=0, j=0):
        dt = times[b][j] - times[a][i]
        assert dt >= 0
        return dt

    result = {
        "launch imports": span("imports", "brokerImport"),
        "host adapter imports": span("brokerImport", "pool"),
        "pool build hash": span("pool", "built"),
        "launch A": span("a.launch", "a.listening"),
        "A request to fork return": span("first", "spawn"),
        "A fork return to loaded": span("spawn", "loaded"),
        "A loaded to ready": span("loaded", "ready"),
        "A ready to lease request at stub": span("ready", "session_begin", j=2),
        "A lease to task read at stub": span("session_begin", "list_windows.task", i=2),
        "A read at stub to result": span("list_windows.task", "first.end"),
        "A grant (overlap)": span("grant", "granted"),
        "A grant start to warm capture request (overlap)": span("grant", "get_window_state.warm"),
        "B spare fork return to loaded": span("spawn", "loaded", 1, 1),
        "D MCP import": span("adapter", "adapter.imported"),
        "D MCP request callback": span("adapter.request", "adapter.reply"),
        "E CLI start to fork return": span("cli", "spawn", j=4),
    }
    for name in ("first", "repeat", "fromSpare", "secondRepeat", "pure", "pureRepeat",
                 "afterPure", "afterPureRepeat", "reset", "resetCell", "sdk", "adapter",
                 "adapterRepeat", "cli", "cliRepeat", "typed", "typedRepeat", "jsAfterTyped"):
        result[name] = span(name, name + ".end")
    for name in ("active", "spare", "typed"):
        result[name+" RSS MiB"] = row["rssKiB"][name] / 1024
    return result


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("trials.jsonl")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows and [r["trial"] for r in rows] == list(range(len(rows)))
    samples = list(map(metrics, rows))
    print(f"{len(rows)} trials. Times in ms except RSS.\n")
    print("| Stage | Min | Median | Max |\n|---|---:|---:|---:|")
    for name in samples[0]:
        x = [sample[name] for sample in samples]
        print(f"| {name} | {min(x):.2f} | {median(x):.2f} | {max(x):.2f} |")
