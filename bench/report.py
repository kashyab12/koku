"""Read JSONL trials. Missing stages stay absent. Never combine tasks."""
import argparse
import collections
import json
import math
import statistics
import sys

STAGES = """total observe decision guard execute verify oracle json_encode rpc_inclusive
json_decode server_ax_walk server_capture_total server_encode server_total server_preflight
generation capture tree send render_rpc render png receive_tail image_decode pipe_round_trip
received_bytes image_bytes""".split()


def stats(xs):
    xs = sorted(xs)
    return {"n": len(xs), "p50": statistics.median(xs), "p95": xs[math.ceil(.95 * len(xs)) - 1],
            "max": xs[-1]}


def paired(baseline, candidate):
    def index(rows):
        return {(r["run"], r["i"], r["seed"]): r for r in rows}

    if not baseline or not candidate or any(not r.get("run") for r in baseline + candidate):
        return None
    left, right = index(baseline), index(candidate)
    if len(left) != len(baseline) or len(right) != len(candidate) or left.keys() != right.keys():
        return None
    ratios = []
    for k, a in left.items():
        b = right[k]
        if (not a["ok"] or not b["ok"] or not a.get("fixture_safe") or not b.get("fixture_safe")
                or not a.get("image_identity", True) or not b.get("image_identity", True)
                or a.get("dimensions") != b.get("dimensions") or a["order"] == b["order"]):
            return None
        ratios.append(a["total"] / b["total"])
    # Equal-tail distribution-free order statistic interval for the paired median.
    n = len(ratios)
    summary = stats(ratios)
    coverage = 0
    for i in range(n // 2):
        coverage += math.comb(n, i) / 2 ** n
        if coverage > .025:
            break
        summary["median_95_interval"] = [sorted(ratios)[i], sorted(ratios)[-1-i]]
    return summary


def summarize(rows, current_version="0.86.0"):
    groups = collections.defaultdict(list)
    failed_warmups = collections.defaultdict(list)
    for row in rows:
        group = row["task"], row["driver"]
        if row["i"] >= 0:
            groups[group].append(row)
        elif not row["ok"]:
            groups.setdefault(group, [])
            failed_warmups[group].append(row["error"])
    for (task, driver), group in groups.items():
        ok = [r for r in group if r["ok"]]
        metrics = {name: stats([r[name] for r in ok if name in r])
                   for name in STAGES if any(name in r for r in ok)}
        result = dict(task=task, driver=driver, successes=len(ok), attempts=len(group),
                      failed_warmups=failed_warmups[task, driver],
                      errors=dict(collections.Counter(r["error"] for r in group if not r["ok"])),
                      metrics=metrics)
        baseline = groups.get((task, current_version))
        if (baseline and driver not in (current_version, "render")
                and not failed_warmups[task, driver] and not failed_warmups[task, current_version]):
            result["baseline_version"] = current_version
            result["current_over_driver"] = paired(baseline, group)
        yield result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-version", default="0.86.0")
    for result in summarize(map(json.loads, sys.stdin), parser.parse_args().current_version):
        print(json.dumps(result))
