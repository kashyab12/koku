"""Read only recorded private-fixture benchmarks. No benchmark code is imported."""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path

NIGHTLY = "0.86.1-nightly.20261225.51723782266"
HERE = Path(__file__).resolve().parent
ORDER = ("cua", "mako", "mako", "cua")
ARMS = ("mako", "cua")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def number(x, positive=False):
    check(type(x) in (int, float) and math.isfinite(x) and
          (x > 0 if positive else x >= 0), f"invalid cost {x!r}")
    return x


def integer(x, positive=False):
    check(type(x) is int, "expected integer")
    return number(x, positive)


def unique(items):
    result = {}
    for key, value in items:
        check(key not in result, f"duplicate {key}")
        result[key] = value
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


class Inputs:
    def __init__(self, root):
        self.root = root
        self.hashes = {}

    def read(self, name):
        data = (self.root / name).read_bytes()
        self.hashes[name] = hashlib.sha256(data).hexdigest()
        return data.decode("utf8")

    def lines(self, name):
        return [decode(line) for line in self.read(name).splitlines()]

    def table(self, name, fields):
        rows = csv.DictReader(io.StringIO(self.read(name)), strict=True)
        check(rows.fieldnames == fields.split(), name + " columns")
        data = list(rows)
        check(all(None not in r and None not in r.values() for r in data), name + " fields")
        return data


def rank(values, p):
    return sorted(values)[(len(values) * p + 99) // 100 - 1]


def stats(rows):
    if not rows:
        return None
    result = {}
    for key in rows[0]["metrics"]:
        values = [number(r["metrics"][key]) for r in rows]
        result[key] = dict(total=math.fsum(values), mean=math.fsum(values)/len(values),
                           p50=rank(values, 50), p95=rank(values, 95), max=max(values))
        if key.endswith("_kib"):
            del result[key]["total"]
    return result


def sample(ms, outcome="pass", **metrics):
    return dict(outcome=outcome, metrics=dict(wall_ms=number(ms, True), **metrics))


def measure(pairs):
    matched = [p for p in pairs if all(r["outcome"] == "pass" for r in p)]
    result = dict(attempts=len(pairs), matched=len(matched))
    for i, arm in enumerate(ARMS):
        rows = [p[i] for p in pairs]
        counts = Counter(r["outcome"] for r in rows)
        costs = stats(rows)
        charged = {k: v["total"]/counts["pass"] for k, v in costs.items()
                   if k.endswith("_ms")} if counts["pass"] else None
        result[arm] = dict(outcomes=dict(counts), all_attempts=costs,
                           matched=stats([p[i] for p in matched]), per_completion=charged)
    return result


def card(task, sessions):
    runs = [measure(s) for s in sessions]
    result = dict(task=task, runs=runs, **measure([p for s in sessions for p in s]))
    if result["matched"] != result["attempts"]:
        result["status"] = "unsupported" if all(
            set(result[a]["outcomes"]) == {"unsupported"} for a in ARMS) else "incomplete"
        result["target"] = None
        return result
    # Keep the least favorable order/session for each endpoint.
    large = min(map(len, sessions)) >= 20
    endpoints = ["p50", "p95"] if large else ["mean"]
    target = {}
    for endpoint in endpoints:
        ratios = []
        for run in runs:
            m, c = (run[a]["matched"]["wall_ms"][endpoint] for a in ARMS)
            ratios.append(c/m)
            run.setdefault("wall", {})[endpoint] = dict(cua_over_mako=c/m,
                budget_ms=c/10, excess_ms=max(0, m-c/10))
        target[endpoint] = dict(min_ratio=min(ratios), factor_needed=max(1, 10/min(ratios)))
    for run in runs:
        metrics = run["mako"]["matched"]
        for k in ("driver_ms", "app_ms", "rss_kib"):
            if k in metrics:
                statistic = "max" if k == "rss_kib" else "mean"
                m, c = (run[a]["matched"][k][statistic] for a in ARMS)
                if c > 0:
                    run.setdefault("resource_goals", {})[k] = dict(
                        statistic=statistic, budget=c/10, excess=max(0, m-c/10))
    result["target"] = target
    if not large or len(runs) < 3:
        result["status"] = "pilot"
    else:
        result["status"] = "both ranks" if all(t["min_ratio"] >= 10 for t in target.values()) else "gap"
    return result


def suite(name, scope, cards, checks, resources=None):
    return dict(name=name, scope=scope, cards=cards, controls=checks, resources=resources)


EFFECTS = {"edit": ["edited", "saved", "reopened"], "calc": ["7", "72", "7", "76"],
           "dialog": ["opened", "closed"], "buttons": ["7", "6", "42"]}
STEPS = {"edit": ["bind", "read", "insert", "read", "save"],
         "dialog": ["bind", "read", "open", "bind dialog", "read", "cancel"],
         "calc": "bind read 7 read 2 read Backspace read 6".split(),
         "buttons": "bind read 7 read * read 6 read =".split()}


def workflow(rows, name):
    check([(r["arm"], r["task"]) for r in rows] == [(a, t) for a in ORDER for t in EFFECTS],
          "workflow matrix")
    groups = {t: [] for t in EFFECTS}
    for r in rows:
        task = r["task"]
        steps = STEPS[task].copy()
        if task == "edit" and r["arm"] == "mako":
            steps.insert(3, "bind modified")
        check(isinstance(r["steps_us"], list) and all(isinstance(step, list)
              and len(step) == 2 for step in r["steps_us"]), "workflow records")
        labels = [k for k, _ in r["steps_us"]]
        passed = r["passed"]
        check(type(passed) is bool and labels and labels == steps[:len(labels)], "workflow steps")
        if passed:
            check("error" not in r and labels == steps and r["effects"] == EFFECTS[task],
                  "workflow proof")
        else:
            check(isinstance(r.get("error"), str) and r["error"] and
                  r["effects"] == EFFECTS[task][:len(r["effects"])], "failure evidence")
        calls = Counter()
        for label, duration in r["steps_us"]:
            category = "bind" if label.startswith("bind") else "read" if label == "read" else "action"
            calls[category] += integer(duration, True)
        groups[task].append(sample(sum(calls.values())/1000,
            "pass" if passed else "failed", driver_ms=integer(r["driver_cpu_ms"]),
            read_ms=calls["read"]/1000, bind_ms=calls["bind"]/1000, action_ms=calls["action"]/1000,
            app_ms=integer(r["app_cpu_ms"]), rss_kib=integer(r["rss_kib"], True)))
    return suite(name, "apps", [card(t, [[(g[1], g[0])], [(g[2], g[3])]])
                                for t, g in groups.items()], "No negative controls")


def smoke(rows, name):
    check(tuple(r["arm"] for r in rows) == ORDER, "smoke order")
    for r in rows:
        values = [integer(t, True) for t in r["click_us"]]
        check(len(values) == 20 and all(integer(r[f"p{p}_us"]) == rank(values, p)
                                         for p in (50, 95)), "smoke timing")
        check(integer(r["click_still_lands"]) == 21 and r["sequential_effects"] is True
              and r["token_without_pid_check"] is True, "smoke controls")
    sessions, resources = [], []
    for pair in ((rows[1], rows[0]), (rows[2], rows[3])):
        sessions.append([(sample(m/1000), sample(c/1000))
                         for m, c in zip(*(r["click_us"] for r in pair))])
        resources.append({arm: dict(driver_ms=integer(r["cpu_ms"], True),
                                    rss_kib=integer(r["rss_kib"], True))
                          for arm, r in zip(ARMS, pair)})
    return suite(name, "smoke", [card("click", sessions)],
                 "4/4 sequential and token checks including unknown token", resources)


LINUX = dict(capture=40, read=40, edit=40, press=40, stale=1, disabled=1)
WIN = dict(read=20, edit=20, press=20, stale=4, minimized=4)


def linux(src, folder, mode, display):
    sessions = {t: [] for t in LINUX if LINUX[t] == 40}
    resources = []
    for run in (1, 2, 3):
        data = decode(src.read(f"{folder}/{mode}-{display}-{run}.json"))
        check((data["mode"], data["backend"], integer(data["run"])) == (mode, display, run),
              "Linux session")
        sizes = data["sizes"]
        adapter = "before.so" if mode == "before" else "platform/linux/libmd_linux.so"
        check(set(sizes) == {"bin/worker", "cua-driver", adapter}, "Linux sizes")
        binary = [integer(sizes["bin/worker"], True) + integer(sizes[adapter], True),
                  integer(sizes["cua-driver"], True)]
        resource = {}
        groups = {task: {} for task in LINUX}
        for arm, driver, size in zip(ARMS, ("md", "cua"), binary):
            memory = data["memory"][driver]
            resource[arm] = dict(binary_bytes=size, mapped_bytes=integer(memory["mapped_bytes"], True),
                                 peak_kib=integer(memory["peak_kib"], True))
        resources.append(resource)
        rows = data["rows"]
        check(len(rows) == 2*sum(LINUX.values()), "Linux count")
        for r in rows:
            task, i, d = r["task"], integer(r["pair"]), r["driver"]
            check(d in ("md", "cua") and i < LINUX[task] and (i, d) not in groups[task],
                  "Linux pair")
            check(integer(r["position"]) == int((i+run) % 2 == int(d == "cua")), "Linux order")
            discarded = integer(r["discarded"])
            check(discarded <= (4 if d == "md" and task != "capture" else 0), "discarded")
            outcome = r["outcome"]
            if task in ("disabled", "stale"):
                check(outcome == "refused", "Linux control")
            elif task == "capture" and display == "wayland":
                check(outcome == "unsupported", "unexpected Wayland capture")
            else:
                check(outcome == "pass" or (outcome == "stale" and d == "md"
                      and task in ("edit", "press")), "Linux outcome")
            clocks = ["driver", "gtk", "client"]
            if folder.startswith("gtk-cpu"):
                clocks.append("bus")
            metrics = {k+"_ms": integer(r[k+"_ns"])/1e6 for k in clocks}
            groups[task][i, d] = sample(integer(r["ns"], True)/1e6, outcome,
                                         discarded=discarded, **metrics)
        for task in sessions:
            g = groups[task]
            sessions[task].append([(g[i, "md"], g[i, "cua"]) for i in range(40)])
    return suite(f"{folder} {mode} {display}", "linux",
                 [card(t, runs) for t, runs in sessions.items()],
                 "6/6 stale and 6/6 disabled refused", resources)


def windows(src, variant, style):
    sessions = {t: [] for t in WIN if WIN[t] == 20}
    resources = []
    for run in (1, 2):
        path = f"windows-cache/raw/{variant}-{run}-{style}"
        audit = ['read ["seed",0]', 'edit ["v0080",0]', 'press ["v0080",40]',
                 'stale ["v0080",40]', 'minimized ["v0080",40]']
        if style == "popup":
            audit.append("modal-frame -1")
        audit.extend(["bounds", "read-only", "disabled -1", "replacement -3", "disabled-root -1",
                      "duplicate -1", "owned blocked", "sticky cancellation", "complete"])
        check(src.read(path+".log").splitlines() == audit, "Windows audit")
        rows = src.table(path+".csv", "platform task run pair driver status total_us prepare_us")
        check(len(rows) == 2*sum(WIN.values()), "Windows count")
        usage = src.table(path+"-usage.csv", "task driver cpu_100ns peak_working_set_bytes")
        costs = unique(((u["task"], u["driver"]), u) for u in usage)
        check(len(costs) == 2*len(WIN), "usage count")
        resource = {a: {} for a in ARMS}
        rows = iter(rows)
        for task, n in WIN.items():
            for a in ARMS:
                u = costs[task, a]
                resource[a][task] = dict(driver_ms=integer(int(u["cpu_100ns"]))/10000,
                    peak_bytes=integer(int(u["peak_working_set_bytes"]), True))
            pairs = []
            for i in range(n):
                pair = {}
                for a in (ARMS if i%2 else reversed(ARMS)):
                    r = next(rows)
                    label = "popup-"+task if style == "popup" else task
                    check((r["platform"], r["task"], int(r["run"]), int(r["pair"]), r["driver"])
                          == ("windows", label, run, i, a), "Windows matrix")
                    expected = "ok" if n == 20 else (
                        "refused" if task == "minimized" and a == "cua" else "stale")
                    check(r["status"] == expected, "Windows result")
                    ms = number(float(r["total_us"]), True)/1000
                    if task == "read":
                        check(not r["prepare_us"], "read preparation")
                    else:
                        check(number(float(r["prepare_us"]), True)/1000 <= ms, "preparation")
                    pair[a] = sample(ms)
                pairs.append((pair["mako"], pair["cua"]))
            if task in sessions:
                sessions[task].append(pairs)
        resources.append(resource)
    return suite(f"windows-cache {variant} {style}", "win",
                 [card(t, runs) for t, runs in sessions.items()],
                 "16/16 stale, 16/16 minimized, 2/2 audit logs", resources)


def shuffled(rows, arms):
    check(len(rows) == len(arms) and [int(r["order"]) for r in rows] == list(range(len(arms)))
          and {r["arm"] for r in rows} == set(arms)
          and len({integer(int(r["seed"]), True) for r in rows}) == 1, "shuffled block")


def ax(src):
    data = src.table("ax-cost/reads.csv",
        "layout size run pair order arm seed total observe cpu_us fixture_us server_ax_walk complete")
    arms = ("base", "rich", "values", "compact", "full")
    layouts = ("flat8", "flat40", "grouped40", "grouped96")
    check(len(data) == 2*4*31*5, "AX count")
    index = {}
    flags = Counter()
    for j in range(0, len(data), 5):
        block = data[j:j+5]
        shuffled(block, arms)
        run, rem = divmod(j//5, 4*31)
        layout, pair = divmod(rem, 31)
        for r in block:
            a = r["arm"]
            key = (layouts[layout], (47, 193)[run], pair)
            check((r["layout"]+r["size"], int(r["run"]), int(r["pair"])) == key, "AX order")
            total = number(float(r["total"]), True)
            check(number(float(r["observe"]), True) <= total, "AX timing")
            if a in ("compact", "full"):
                check(r["complete"] in ("0", "1"), "AX metadata")
                number(float(r["server_ax_walk"]))
                flags[layouts[layout], a] += int(r["complete"])
            else:
                check(not r["complete"] and not r["server_ax_walk"], "AX metadata")
            index[key, a] = sample(total, driver_ms=number(float(r["cpu_us"]))/1000,
                                   app_ms=number(float(r["fixture_us"]))/1000)
    for layout in layouts:
        for cua in ("compact", "full"):
            cards = []
            for arm in arms[:3]:
                for phase, ids in (("first", [0]), ("warm", range(1, 31))):
                    runs = [[(index[(layout, run, i), arm], index[(layout, run, i), cua])
                             for i in ids] for run in (47, 193)]
                    cards.append(card(f"{arm} {phase}", runs))
            yield suite(f"ax-cost {layout} vs {cua}", "ax", cards,
                        "Ledger audit required by writer. No separate negative rows. "
                        f"CUA marked {flags[layout, cua]}/62 metadata sets complete")


def startup(src):
    rows = src.table("native-startup/startup.csv",
        "pair order arm seed status socket init ready bind first verified second first_bytes "
        "second_bytes cleanup cpu_ms rss footprint peak_sum idle_ms idle_cpu_ms idle_footprint")
    check(len(rows) == 36, "startup count")
    pairs = []
    for i in range(12):
        block = rows[3*i:3*i+3]
        shuffled(block, ("pin", "night", "worker"))
        by_arm = {}
        for r in block:
            check(int(r["pair"]) == i+1 and r["status"] == "ok", "startup status")
            for field in list(r)[5:]:
                missing = ((field in ("socket", "init") and r["arm"] == "worker")
                           or (field.startswith("idle") and (i+1)%4 != 0))
                if missing:
                    check(not r[field], "startup scope")
                else:
                    number(float(r[field]), field != "idle_cpu_ms")
            by_arm[r["arm"]] = sample(float(r["verified"]), driver_ms=float(r["cpu_ms"]),
                rss_kib=float(r["rss"])/1024, ready_ms=float(r["ready"]), bind_ms=float(r["bind"]))
        pairs.append((by_arm["worker"], by_arm["night"]))
    return suite("native-startup historical worker", "startup", [card("verified", [pairs])],
                 "36/36 launch audits including excluded older pin. No negative rows")


def collect(src):
    suites = [workflow(src.lines("real-apps/"+name+".jsonl"), "real-apps "+name)
              for name in ("results", "gtk-workflows", "gtk-workflows-repeat")]
    for name in ("conformance/results", "conformance/integrated", "gtk-cpu/raw/smoke"):
        suites.append(smoke(src.lines(name+".jsonl"), name))
    for folder, modes in (("linux-cpp/integrated", ("before", "pipeline", "layout")),
                          ("gtk-cpu/raw", ("before", "candidate"))):
        for mode in modes:
            for display in ("x11", "wayland"):
                if mode != "layout" or display == "x11":
                    suites.append(linux(src, folder, mode, display))
    suites.append(linux(src, "gtk-cpu/raw/layout", "candidate", "wayland"))
    for i, case in enumerate(("disabled", "duplicate", "replacement"), 1):
        check(src.read(f"windows-cache/raw/race-{i}.log").splitlines() ==
              [case+" refused", "complete"], "race control")
    for variant in ("legacy", "modern", "batch"):
        for style in ("standard", "popup"):
            suites.append(windows(src, variant, style))
    suites.extend(ax(src))
    suites.append(startup(src))
    return dict(schema=1, comparator=NIGHTLY, sha256=src.hashes, suites=suites,
                installed_storage_bytes=None, production_workflows=None,
                windows_race_refusals=3)


# Hash the sorted manifest so a plausible, valid edit cannot silently replace the snapshot.
SNAPSHOT = "cee4693a56af3b0da46e34613f922d15b402388d7673a21f05da2d14075ff68c"


def build(root, review=False):
    data = collect(Inputs(root))
    digest = hashlib.sha256(json.dumps(data["sha256"], sort_keys=True).encode()).hexdigest()
    check(review or digest == SNAPSHOT, f"unexpected evidence digest {digest}")
    data.update(manifest=digest, recorded=digest == SNAPSHOT)
    if not data["recorded"]:
        data["comparator"] = "unverified (expected " + NIGHTLY + ")"
    return data


SCOPES = {
    "apps": """## GTK applications

Driver call sums including bind. Launch, registration, external verification and relaunch are outside.
CPU through checks includes 10 ms ticks. RSS sums driver snapshots. No storage data.
The first run stops at failures. Each later file is a separate two-order pilot.
Matched app effects do not establish equivalent metadata or a full desktop workflow.""",
    "smoke": """## GTK conformance smoke

Twenty warm helper calls per order after setup. Iterations align by index within opposite-order
blocks. CPU includes extra reads outside the timer. RSS sums driver processes after the loop.
The Mako token check includes test translation. No client CPU, fixture CPU or storage.""",
    "linux": """## Linux GTK fixture

Fresh lookup through final audit including discarded preparations. Binding, setup and reference
byte comparison are outside. Driver CPU excludes client and GTK. JSON separates those clocks and
includes buses for gtk-cpu only. Session peak RSS spans every task and refusal. Mapped file lengths
and worker plus adapter versus driver binary bytes exclude installation overhead and shared costs.
Wayland capture records unsupported attempts. Modes and revisions are separate experiments.""",
    "win": """## Private Win32 adapter

Tree through native audit. Usage is coarse process CPU per task batch excluding Node and fixture.
Peak working set accumulates across tasks. No storage. Each variant uses only its own CUA trials.
Three injected races refused. Worker, WPF and phase traces have no matched CUA workflow here.""",
    "ax": """## macOS AX ledger

Post-bind observation through decision and audit, excluding reset and client CPU. First reads are
separate. Values omits action hints. Only the ledger answer matches. CUA metadata completeness
is a separate flag. Each CUA mode reuses the same worker rows. No RSS or storage.""",
    "startup": """## Historical macOS startup

Fresh process through verified ledger answer, uncontrolled caches. CUA had a version preflight.
CPU and summed RSS span two reads. No storage. The older CUA pin is excluded.
The current C++ worker and production Control startup remain unmeasured here."""
}


def fmt(x):
    return f"{x:.3f}"


def both(values):
    return " / ".join(fmt(v) for v in values)


def wall(c, subset):
    if not c["mako"][subset]:
        return "—"
    values = [c[a][subset]["wall_ms"] for a in ARMS]
    if min(r["attempts"] for r in c["runs"]) < 20:
        return both(v["mean"] for v in values)
    return " / ".join(f'{fmt(v["p50"])}·{fmt(v["p95"])}' for v in values)


def cpu(c, subset):
    if not c["mako"][subset] or "driver_ms" not in c["mako"][subset]:
        return "—"
    return both(c[a][subset]["driver_ms"]["mean"] for a in ARMS)


def resources(s):
    scope = s["scope"]
    if scope == "linux":
        labels = {"peak_kib": "Peak KiB", "mapped_bytes": "mapped bytes", "binary_bytes": "binary bytes"}
        return "Session maxima. " + ", ".join(
            label+" "+" / ".join(str(max(r[a][k] for r in s["resources"])) for a in ARMS)
            for k, label in labels.items())+"."
    if scope == "smoke":
        return "\n\n".join(f'Order {i} CPU ms '+both(r[a]["driver_ms"] for a in ARMS)
            +", RSS KiB "+both(r[a]["rss_kib"] for a in ARMS)
            for i, r in enumerate(s["resources"], 1))
    if scope == "win":
        return "Peak bytes through controls "+" / ".join(str(
            max(r[a]["minimized"]["peak_bytes"] for r in s["resources"])) for a in ARMS)+"."
    if scope in ("apps", "startup"):
        return "Max sampled RSS KiB across attempts "+" / ".join(str(
            max(c[a]["all_attempts"]["rss_kib"]["max"] for c in s["cards"])) for a in ARMS)+"."
    return ""


def markdown(data):
    label = "Recorded snapshot" if data["recorded"] else "Unverified input • check provenance before use"
    lines = ["# Offline local scorecard", "", f'{label} · comparator {data["comparator"]}',
             "", f'Manifest SHA-256 `{data["manifest"]}`', "",
             """**No universal result.** No suite measures full installed size or production replacement.
See local/scorecard/README.md to regenerate this file and the per-session score.json.

1. Require all effects and controls. Failed or unsupported attempts carry costs but get no ratio.
2. Screen each task at 10× on both p50 and p95 in every session. Require at least three sessions
   with 20 pairs each. Pilot gaps guide experiments only.
3. Measure end-to-end workflows, startup, CPU, resident memory and installed bytes separately.
   Each needs a Mako budget of CUA ÷ 10 on equivalent completed work for a tenfold result.

All pairs of costs read **Mako / CUA** in ms unless marked. Wall shows nearest-rank p50·p95
or means for sessions under 20 pairs. CPU shows mean driver cost. Win32 uses batch totals
divided by attempts. Matched means both succeeded. Ratios use the least favorable session per
rank, CUA divided by Mako. Need is the largest further divisor required to meet the wall target.
A dash means unavailable or ineligible. Tables never pool configurations or files from different suites."""]
    previous = None
    for s in data["suites"]:
        if s["scope"] != previous:
            previous = s["scope"]
            lines.extend(["", SCOPES[previous]])
        lines.extend(["", "### "+s["name"], "", s["controls"]+".", "",
          "| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"])
        for c in s["cards"]:
            ok = " / ".join(str(c[a]["outcomes"].get("pass", 0)) for a in ARMS)
            ratios = need = "—"
            if c["target"]:
                targets = c["target"].values()
                ratios = "·".join(fmt(t["min_ratio"]) for t in targets)
                need = fmt(max(t["factor_needed"] for t in targets))+"×"
            all_cpu, matched_cpu = cpu(c, "all_attempts"), cpu(c, "matched")
            if previous == "win":
                all_cpu = both(sum(r[a][c["task"]]["driver_ms"] for r in s["resources"])
                               / c["attempts"] for a in ARMS)
                if c["attempts"] == c["matched"]:
                    matched_cpu = all_cpu
            cells = [c["task"], ok+" of "+str(c["attempts"]), str(c["matched"]),
                     wall(c, "all_attempts"), wall(c, "matched"), all_cpu, matched_cpu,
                     ratios, need, c["status"]]
            lines.append("| "+" | ".join(cells)+" |")
        summary = resources(s)
        if summary:
            lines.extend(["", summary])
        if previous == "apps":
            lines.extend(["", "| Matched task | Mean bind | Mean reads | Mean actions |",
                          "|---|---:|---:|---:|"])
            for c in s["cards"]:
                times = [both(c[a]["matched"][k]["mean"] for a in ARMS)
                         if c["matched"] else "—" for k in ("bind_ms", "read_ms", "action_ms")]
                lines.append("| "+" | ".join([c["task"], *times])+" |")
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="local evidence directory")
    parser.add_argument("--review", action="store_true", help="accept a new digest for review")
    parser.add_argument("--out", type=Path, required=True, help="fresh output directory")
    args = parser.parse_args()
    try:
        data = build(args.root, args.review)
        report = markdown(data)
        payload = json.dumps(data, sort_keys=True, allow_nan=False, indent=2)+"\n"
        args.out.mkdir(parents=True)
        (args.out/"score.json").write_bytes(payload.encode())
        (args.out/"SCORE.md").write_bytes(report.encode())
    except (ValueError, KeyError, IndexError, TypeError, OverflowError, OSError, csv.Error) as exc:
        parser.error(f"cannot score evidence: {exc}")


if __name__ == "__main__":
    main()
