"""Validate one prospectively scheduled experiment. No driver or network access."""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

PIN = "0.86.1-nightly.20261225.51723782266"
ARMS = ("cua", "mako")
OUTCOMES = ("verified", "failed", "unsupported", "refused", "unknown", "skipped")
REQUIRED = {"v", "task", "session", "pair", "arm", "order", "status"}
METRICS = {"wall_ms", "cpu_ms", "peak_bytes", "bytes", "startup_ms", "final_rss_bytes"}
MIN_PAIRS = 20
MIN_SESSIONS = 3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(fields):
    result = dict(fields)
    require(len(fields) == len(result), "duplicate JSON key")
    return result


def number(token):
    x = float(token)
    require(Decimal(token) == Decimal(str(x)), "lossy JSON number")
    return x


def decode(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_float=number)


def label(value):
    return isinstance(value, str) and value.strip() == value and bool(value)


def version(record):
    return isinstance(record, dict) and type(record.get("v")) is int and record["v"] == 1


def validate(plan, data):
    strings = {"source", "revision", "fixture", "method", "cua_version", "cua_sha256",
               "rows_sha256", "load", "kind", "scope", "controls"}
    flags = {"pin_verified", "independent", "equivalent"}
    require(version(plan) and set(plan) == strings | flags | {"v", "tasks", "sessions", "units"},
            "invalid plan fields/version")
    require(all(label(plan[k]) for k in strings) and all(type(plan[k]) is bool for k in flags),
            "invalid plan metadata")
    require(plan["rows_sha256"] == hashlib.sha256(data).hexdigest(), "row digest mismatch")
    require(re.fullmatch("[a-f0-9]{64}", plan["cua_sha256"]), "invalid CUA SHA-256")
    require(plan["load"] in ("isolated", "shared", "unknown")
            and plan["kind"] in ("real", "synthetic")
            and plan["scope"] in ("end_to_end", "component")
            and plan["controls"] in ("passed", "failed", "absent"), "invalid scope")
    units = plan["units"]
    require(isinstance(units, dict) and "wall_ms" in units and units.keys() <= METRICS
            and all(map(label, units.values())), "describe each metric")
    tasks = plan["tasks"]
    require(isinstance(tasks, list) and tasks and all(map(label, tasks))
            and len(set(tasks)) == len(tasks), "invalid tasks")
    sessions = plan["sessions"]
    require(isinstance(sessions, list) and sessions, "missing sessions")
    schedule = {}
    for s in sessions:
        require(isinstance(s, dict) and set(s) == {"id", "pairs", "first"}
                and label(s["id"]) and s["id"] not in schedule and s["first"] in ARMS
                and type(s["pairs"]) is int and s["pairs"] > 0, "invalid session")
        schedule[s["id"]] = s

    rows = {}
    for i, line in enumerate(data.splitlines(), 1):
        r = decode(line)
        err = f"bad row {i}"
        require(version(r) and REQUIRED <= r.keys() <= REQUIRED | units.keys(), err)
        require(r["task"] in tasks and label(r["session"]) and r["session"] in schedule
                and r["arm"] in ARMS and r["status"] in OUTCOMES, err)
        s = schedule[r["session"]]
        p = r["pair"]
        require(type(p) is int and 1 <= p <= s["pairs"], err)
        first = (r["arm"] == s["first"]) == (p % 2 == 1)
        require(type(r["order"]) is int and r["order"] == (1 if first else 2), err + " order")
        require(r["status"] != "verified" or "wall_ms" in r, err + " missing time")
        for k in units.keys() & r.keys():
            x = r[k]
            require(type(x) in (int, float) and 0 <= x <= 2**53
                    and (x == 0 or x >= 1e-12)
                    and (not k.endswith("bytes") or type(x) is int)
                    and (k not in ("wall_ms", "peak_bytes", "final_rss_bytes") or x > 0),
                    err + " " + k)
        key = r["task"], r["session"], p, r["arm"]
        require(key not in rows, err + " duplicate attempt")
        rows[key] = r
    expected = 2 * len(tasks) * sum(s["pairs"] for s in sessions)
    require(len(rows) == expected, f"incomplete matrix: {len(rows)} of {expected}")
    return rows


def stats(values):
    if not values:
        return None
    xs = sorted(values)
    n = len(xs)
    return dict(n=n, mean=sum(xs) / n, p50=xs[(n-1)//2], p95=xs[(95*n-1)//100])


def summarize(rows, units):
    counts = Counter(r["status"] for r in rows)
    successes = counts["verified"]
    result = dict(planned=len(rows), outcomes={k: counts[k] for k in OUTCOMES})
    for key in sorted(units):
        values = [r[key] for r in rows if key in r]
        metric = dict(recorded=len(values))
        if key in ("cpu_ms", "bytes", "wall_ms"):
            metric["per_verified"] = (sum(values) / successes
                                      if successes and len(values) == len(rows) else None)
        if key in ("peak_bytes", "final_rss_bytes"):
            metric["largest_observed"] = max(values, default=None)
        else:
            metric["verified"] = stats([r[key] for r in rows
                                        if r["status"] == "verified" and key in r])
        result[key] = metric
    return result


def compare(plan, rows, task):
    blocked = []
    if not plan["pin_verified"] or plan["cua_version"] != PIN:
        blocked.append("unverified comparator")
    if not plan["equivalent"]:
        blocked.append("non-equivalent endpoints")
    if plan["controls"] == "failed":
        blocked.append("failed controls")
    runs = []
    for s in plan["sessions"]:
        arms = {a: [rows[task, s["id"], p, a] for p in range(1, s["pairs"]+1)]
                for a in ARMS}
        matched = sum(c["status"] == m["status"] == "verified"
                      for c, m in zip(arms["cua"], arms["mako"]))
        if matched != s["pairs"]:
            blocked.append("unverified attempts in " + s["id"])
        runs.append(dict(session=s["id"], matched=matched,
                         arms={a: summarize(rs, plan["units"]) for a, rs in arms.items()}))

    small = len(runs) < MIN_SESSIONS or any(s["pairs"] < MIN_PAIRS for s in plan["sessions"])
    result = dict(task=task, sessions=runs, insufficient_samples=small, blockers=blocked,
                  wall_screen="blocked", sustained_workflow_10x=False)
    if blocked:
        return result

    minima = {}
    for run in runs:
        ranks = ("mean",) if run["matched"] < MIN_PAIRS else ("p50", "p95")
        cua, mako = (run["arms"][a]["wall_ms"]["verified"] for a in ARMS)
        ratios = {k: Fraction(str(cua[k])) / Fraction(str(mako[k])) for k in ranks}
        run["wall_cua_over_mako"] = {k: float(x) for k, x in ratios.items()}
        for k, x in ratios.items():
            minima[k] = min(minima.get(k, x), x)

    if small or not plan["independent"]:
        result["wall_screen"] = "pilot"
    else:
        result["minimum_wall_ratios"] = {k: float(x) for k, x in minima.items()}
        met = min(minima.values()) >= 10
        result["wall_screen"] = "met" if met else "missed"
        result["sustained_workflow_10x"] = (met and plan["kind"] == "real"
            and plan["scope"] == "end_to_end" and plan["load"] == "isolated"
            and plan["controls"] == "passed")
    return result


def report(plan, data):
    rows = validate(plan, data)
    return dict(plan=plan, tasks=[compare(plan, rows, task) for task in plan["tasks"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("rows", type=Path)
    args = parser.parse_args()
    try:
        result = report(decode(args.plan.read_bytes()), args.rows.read_bytes())
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, OSError, OverflowError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
