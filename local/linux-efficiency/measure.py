
# Appended after the upstream bind and oracle functions.
from pathlib import Path
import time

policy = os.environ["POLICY"]
pids = {"md": adapter.pid, "cua": int(os.environ["CUA_PID"]), "gtk": app.pid,
        "client": os.getpid()}
# Linux MAKE_PROCESS_CPUCLOCK(pid, CPUCLOCK_SCHED). Includes all threads.
def cpu(pid):
    return time.clock_gettime_ns((~pid << 3) | 2)


def footprint(pid):
    root = Path("/proc") / str(pid)
    status = dict(line.split(":", 1) for line in (root / "status").read_text().splitlines())
    fields = (root / "stat").read_text().rsplit(")", 1)[1].split()
    maps = {row.split(None, 5)[5] for row in (root / "maps").read_text().splitlines()
            if len(row.split(None, 5)) == 6 and row.split(None, 5)[5].startswith("/")}
    children = sum(len(f.read_text().split()) for f in root.glob("task/*/children"))
    return dict(peak_kib=int(status["VmHWM"].split()[0]), threads=int(status["Threads"]),
                child_ticks=int(fields[13]) + int(fields[14]), children=children,
                mapped_bytes=sum(os.stat(p).st_size for p in maps if os.path.isfile(p)),
                cpu_ns=cpu(pid))


def snapshot():
    data = {key: footprint(pid) for key, pid in pids.items()}
    # Shared infrastructure, attributed only to the whole session.
    shared = {}
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            name = (proc / "comm").read_text().strip()
            if name in ("Xvfb", "weston", "openbox", "dbus-daemon", "at-spi-bus-laun",
                        "at-spi2-registr", "weston-desktop-", "weston-keyboard"):
                shared[name] = shared.get(name, 0) + cpu(int(proc.name))
        except ProcessLookupError:
            continue
        except FileNotFoundError:
            continue
    data["shared_ns"] = shared
    return data


original_md = md
def md(method, **args):
    if method == "observe":
        args["pace"] = policy == "paced" and task == "press"
    reply = original_md(method, **args)
    for key in ("hint", "bounds", "other"):
        if key in reply:
            stats[key] = reply[key]
    if method in ("edit", "press"):
        stats["sends"] += 1
    return reply


records = []
checkpoints = {"bound": snapshot()}
presses = 0
round_id = int(os.environ["ROUND"])
for task in ("capture", "read", "edit", "press", "stale", "disabled"):
    if task == "disabled":
        audit(b"d")
    for i in range(40 if task in ("capture", "read", "edit", "press") else 1):
        if task == "read":
            assert audit(b"r")[0] == f"read-{i+1:03}"
        order = ["md", "cua"] if (i + round_id) % 2 else ["cua", "md"]
        for position, driver in enumerate(order):
            stats = dict(sends=0)
            clocks = {k: cpu(pids[k]) for k in (driver, "gtk", "client")}
            if task in ("stale", "disabled"):
                sample = negative(driver, task)
            else:
                sample = measure(driver, task, f"sample-{i:03}-{position}")
            costs = {k + "_ns": cpu(pids[k]) - start for k, start in clocks.items()}
            if task == "press" and sample["outcome"] == "pass":
                presses += 1
            records.append(dict(task=task, pair=i, position=position, driver=driver,
                                **costs, **sample, **stats))
    checkpoints[task] = snapshot()
    print(backend, policy, round_id, task, audit(), flush=True)
assert audit()[1] == presses
with open("result.json", "w") as output:
    json.dump(dict(policy=policy, backend=backend, run=round_id, records=records,
                   bind_us=dict(md=(md_bound-bind_start)//1000, cua=(cua_bound-md_bound)//1000),
                   checkpoints=checkpoints, hz=os.sysconf("SC_CLK_TCK"),
                   sizes={p: os.stat(p).st_size for p in
                          ("cua-driver", "cua.gz", "platform/linux/libmd_linux.so",
                           "events.so", "server.py")}), output)
app.stdin.close()
assert app.wait(timeout=5) == 0
