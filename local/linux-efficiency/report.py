"""Audit each raw session and summarize complete pairs only for latency."""
from collections import Counter
import json
import math
from pathlib import Path
from statistics import mean
import sys

DRIVERS = ("md", "cua")
TASKS = ("capture", "read", "edit", "press")
GROUPS = (("base", "x11"), ("paced", "x11"), ("base", "wayland"))


def pairs(session):
    by_id = {}
    for row in session["records"]:
        key = (row["task"], row["pair"], row["driver"])
        assert key not in by_id
        by_id[key] = row
    for task in (*TASKS, "stale", "disabled"):
        for i in range(40 if task in TASKS else 1):
            pair = [by_id.pop((task, i, driver)) for driver in DRIVERS]
            first = (i + session["run"] + 1) % 2
            assert [r["position"] for r in pair] == [first, 1-first]
            for row in pair:
                driver = row["driver"]
                expected = {"pass"}
                if task in ("stale", "disabled"):
                    expected = {"stale" if task == "stale" else "refused"}
                elif task == "capture" and session["backend"] == "wayland":
                    expected = {"unsupported" if driver == "md" else "surface_identity_unproven"}
                elif task in ("press", "edit") and driver == "md":
                    expected.add("stale")
                assert row["outcome"] in expected
                assert (row.get("total_us", 0) > 0) == (row["outcome"] == "pass")
                assert min(row[k + "_ns"] for k in (driver, "client", "gtk")) >= 0
                sends = int(driver == "md" and task not in ("read", "capture")
                            and row.get("discarded") != 3)
                assert row["sends"] == sends
                if task in ("edit", "press") and driver == "md":
                    paced = task == "press" and session["policy"] == "paced"
                    assert row["hint"] in ({"skip", "bounds", "expiry"} if paced else {"off"})
                    if sends:
                        assert min(row["bounds"], row["other"]) >= 0
            if task in TASKS:
                yield pair
    assert not by_id


def quantiles(values):
    ordered = sorted(values)
    if not ordered:
        return "-"
    return "/".join(str(ordered[math.ceil(p * len(ordered))-1]) for p in (.5, .95))


def summarize(folder):
    for policy, backend in GROUPS:
        sessions = []
        for run in (1, 2, 3):
            raw = json.loads((folder / f"{policy}-{backend}-{run}.json").read_text())
            assert (raw["policy"], raw["backend"], raw["run"]) == (policy, backend, run)
            assert raw["hz"] > 0
            for checkpoint in raw["checkpoints"].values():
                for driver in DRIVERS:
                    info = checkpoint[driver]
                    assert info["peak_kib"] > 0 and info["cpu_ns"] > 0
            sessions.append(raw)
        data = [pair for s in sessions for pair in pairs(s)]
        print(backend, policy, sessions[0]["sizes"])
        for d in DRIVERS:
            final = [s["checkpoints"]["disabled"][d] for s in sessions]
            print(d, "bind us", [s["bind_us"][d] for s in sessions],
                  "max HWM KiB", max(r["peak_kib"] for r in final),
                  "max mapped bytes", max(r["mapped_bytes"] for r in final),
                  "threads", [r["threads"] for r in final],
                  "max direct children", max(c[d]["children"] for s in sessions
                                             for c in s["checkpoints"].values()))
        print("task driver phase pass pairs wall_us(p50/p95) driver_cpu_us client_cpu_us gtk_cpu_us")
        prev = "bound"
        for task in TASKS:
            rows = [p for p in data if p[0]["task"] == task]
            for cold in (True, False):
                sample = [p for p in rows if (p[0]["pair"] == 0) == cold]
                good = [p for p in sample if all(r["outcome"] == "pass" for r in p)]
                for index, d in enumerate(DRIVERS):
                    print(task, d, "first" if cold else "warm",
                          sum(p[index]["outcome"] == "pass" for p in sample), len(good),
                          quantiles(p[index]["total_us"] for p in good),
                          *(round(mean(p[index][k+"_ns"] for p in sample)/1000)
                            for k in (d, "client", "gtk")))
                print("paired CUA minus md us", quantiles(
                    right["total_us"] - left["total_us"] for left, right in good))
            for d in DRIVERS:
                def delta(s, field):
                    cp = s["checkpoints"]
                    return cp[task][d][field] - cp[prev][d][field]
                print(d, "block us/attempt process + reaped",
                      round(sum(delta(s, "cpu_ns") for s in sessions)/120000),
                      round(sum(delta(s, "child_ticks")/s["hz"] for s in sessions)*1e6/120))
            prev = task
            if task in ("press", "edit"):
                print("discarded", sum(r["discarded"] for r, _ in rows), "md hints", Counter(r["hint"] for r, _ in rows),
                      "stale (bounds, other)", Counter((r.get("bounds"), r.get("other"))
                                                       for r, _ in rows if r["outcome"] == "stale"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    summarize(Path(sys.argv[1]))
