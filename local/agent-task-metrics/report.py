"""Offline only. Validate complete schedules before exporting per-mode gate rows."""
import hashlib
import json
import sys
from pathlib import Path

from schedule import schedule

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cu-perf-gate"))
import gate


def checked(rows):
    for row, expected in zip(rows, schedule(), strict=True):
        if tuple(row[k] for k in ("block", "number", "app", "arm", "mode")) != expected:
            raise ValueError("schedule mismatch")
        if type(row["passed"]) is not bool:
            raise ValueError("missing outcome")
        if not row["passed"]:
            continue
        n = row["number"]
        keys = ["we"[n // 10 % 2 == 0], "sn"[n % 2 == 0], "Control+s",
                "lh"[n >= 50], "ab"[n % 3 == 0], "Control+s"]
        tasks = row["tasks"]
        mako = row["arm"] == "client"
        if ([t["task"] for t in tasks] != ["route", "priority"]
                or not all(t["verified"] is True and len(t["steps"]) == 3 for t in tasks)
                or row["calls"]["run" if mako else "press_key"] != 6
                or (mako and row["receipts"] != [[1, 0, 1]] * 6)
                or row["reopen"] <= 0 or row["total"] <= row["to_launch"]):
            raise ValueError("incomplete positive")
        for step, key in zip(steps(row), keys, strict=True):
            if step["key"] != key or min(step[k] for k in (
                    "fresh", "verify", "observe", "action", "key_tokens", "prompt_tokens")) <= 0:
                raise ValueError("bad decision or audit")
            if row["mode"] == "shadow":
                if len(step["generated"]) != step["key_tokens"] or step["inference"] <= 0:
                    raise ValueError("missing inference")
            elif {"generated", "inference", "exact"} & step.keys():
                raise ValueError("script cannot claim inference")


def steps(r):
    return [s for t in r["tasks"] for s in t["steps"]]


def status(r):
    if r["passed"]:
        return "verified"
    if r["error"] in ("RUN refused", "foreground_unavailable"):
        return "refused"
    if r["error"] in ("RUN unknown", "Interrupted") or (
            r["stage"] == "action" and r["error"] != "RUN stale"):
        return "unknown"
    return "failed"


def export(rows, mode, source):
    items = []
    for i, r in enumerate(rows):
        item = dict(v=1, task="pluma-" + mode, session=mode, pair=i // 2 + 1,
                    order=i % 2 + 1, arm="cua" if r["arm"] == "cua" else "mako",
                    status=status(r), wall_ms=r["total"]/1000, cpu_ms=r["cpu"]/1000,
                    bytes=r["pipe_bytes"], peak_bytes=r["peak_kib"] * 1024)
        if "to_launch" in r:
            item["startup_ms"] = r["to_launch"]/1000
        items.append(json.dumps(item) + "\n")
    data = "".join(items).encode()
    plan = dict(v=1, kind="real", scope="end_to_end", tasks=["pluma-" + mode],
                sessions=[dict(id=mode, pairs=6, first="cua")],
                source="raw.jsonl sha256 " + source,
                revision="7f13555fe3006fa262dc2f18aa00b325d2fc559c MD_LINUX_DELTA=1",
                fixture="Debian arm64 Pluma, fresh Xvfb and home",
                method="session.sh checks Linux arm64 CUA archive and version; independent buffer, disk and reopen audits",
                cua_version="0.86.1-nightly.20261225.51723782266", pin_verified=True,
                cua_sha256="b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790",
                rows_sha256=hashlib.sha256(data).hexdigest(), controls="absent",
                load="shared", independent=True, equivalent=True,
                units=dict(wall_ms="setup through teardown", startup_ms="setup through first app launch",
                           cpu_ms="runner plus reaped children", peak_bytes="largest single process maxrss",
                           bytes="driver pipe traffic after MCP initialization"))
    return plan, data, gate.report(plan, data)["tasks"][0]


def metrics(r):
    seq = steps(r)
    def total(field):
        return sum(s.get(field, 0) for s in seq)
    values = {k: total(k) for k in ("bind", "observe", "gate_us", "encode", "plan", "tokenize",
                                     "ipc", "fresh", "action", "verify")}
    values.update({k: r[k] for k in ("total", "to_launch", "model_start", "startup", "launch",
                                     "reopen", "cpu")})
    values["coalesce"] = values.pop("gate_us")
    for role in ("driver", "runner", "model", "app"):
        values[role + " task CPU"] = sum(t[role + "_cpu"] for t in r["tasks"])
    values["read retry time"] = sum(us for s in seq for _, us in s.get("trees", [])[1:])
    values["floor"] = (r["model_start"] + r["launch"] + r["reopen"] +
                       sum(total(k) for k in ("plan", "tokenize", "inference", "fresh", "verify")))
    if r["mode"] == "shadow":
        values["inference"] = total("inference")
    result = {key + " ms": v/1000 for key, v in values.items()}
    result.update(peak_KiB=r["peak_kib"], driver_max_KiB=max(r["peaks_kib"]["driver"]),
                  app_KiB=max(r["peaks_kib"]["app"]), policy_KiB=max(r["peaks_kib"]["model"]),
                  pipe_bytes=r["pipe_bytes"], prompt_tokens=total("prompt_tokens"),
                  key_tokens=total("key_tokens"), read_retries=total("reads") - len(seq))
    return result


def report(raw, out):
    rows = [json.loads(line) for line in raw.splitlines()]
    checked(rows)
    out.mkdir()
    for mode in ("script", "shadow"):
        group = [r for r in rows if r["mode"] == mode]
        plan, data, result = export(group, mode, hashlib.sha256(raw).hexdigest())
        (out / (mode + ".json")).write_text(json.dumps(plan, indent=2) + "\n")
        (out / (mode + ".jsonl")).write_bytes(data)
        print("##", mode, result["wall_screen"] + "\n")
        cols = {}
        for arm in ("cua", "client"):
            attempts = [r for r in group if r["arm"] == arm]
            good = [r for r in attempts if r["passed"]]
            print(arm, f"{len(good)}/{len(attempts)} verified.")
            for r in attempts:
                if not r["passed"]:
                    print("Failed", r["number"], r["stage"], r["error"])
            if mode == "shadow":
                decisions = [s for r in attempts for s in steps(r) if "generated" in s]
                print(sum(len(s["generated"]) for s in decisions), "tokens generated.",
                      sum(s["exact"] for s in decisions), "exact matches of", len(decisions))
            cols[arm] = [metrics(r) for r in good]
        print("\nMetric | CUA p50 | CUA p95 | Mako p50 | Mako p95\n---|---:|---:|---:|---:")
        for key in next((c[0] for c in cols.values() if c), {}):
            cells = []
            for col in cols.values():
                stats = gate.stats([m[key] for m in col])
                cells.extend(str(stats[k]) if stats else "—" for k in ("p50", "p95"))
            print(" | ".join([key, *cells]))
        print()
        session = result["sessions"][0]
        if "wall_cua_over_mako" in session:
            print("Mean CUA/Mako wall ratio %.3f×." % session["wall_cua_over_mako"]["mean"])
            if mode == "script":
                print()


if __name__ == "__main__":
    report(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]))
