"""For the disconnected session only. Refuse incomplete or ambiguous trials."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import perf_counter_ns as clock, sleep

from client import TREE, Worker, condition, step, words

ADAPTER = "platform/linux/libmd_linux.so"


def audit(app, cmd=b"?"):
    app.stdin.write(cmd)
    app.stdin.flush()
    value, count = app.stdout.readline().decode().rstrip("\n").split("\t")
    return value, int(count)


def cpu_us():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e6 * (usage.ru_utime + usage.ru_stime))


def memory(worker):
    lines = Path(f"/proc/{worker.proc.pid}/status").read_text().splitlines()
    return {s.split(":")[0]: int(s.split()[1]) for s in lines if s.startswith(("VmRSS:", "VmHWM:"))}


def tree(w, text, count, row):
    for discarded in range(5):
        r = w.call(TREE, words(65536))
        if r.status != -3:
            break
        assert not r.data and not r.verified
    row["discarded"].append(discarded)
    assert r.status == 1 and r.generation > 0 and len(r.data) == r.used, r
    items = json.loads(r.data)
    for key, expected in [(("button", "Add"), None), (("textbox", "Input"), text),
                          (("label", "Count"), str(count))]:
        assert [n.get("value") for n in items if (n["role"], n["name"]) == key] == [expected], items
    return r.generation


def action(w, app, request, before, expected=None):
    start = clock()
    r = w.run(request)
    reply = clock()
    observed = audit(app)
    if r.status == -3:
        assert (r.cause, r.verified, observed) == (0, 0, before)
    else:
        assert expected and (r.status, r.cause, r.verified, observed) == (1, 0, 1, expected), (r, observed)
    return reply - start, [r.status, r.cause, r.verified, *observed]


def trial(app, row, last):
    text, count = audit(app, b"r")
    assert (text, count) == (f"read-{row['serial']:03}", last)
    row["discarded"] = []
    used = cpu_us()
    start = clock()
    with Worker("./" + row["lang"], ADAPTER) as w:
        opened = w.bind(app.pid, "Matched GTK")
        assert opened.status == 1, opened
        bound = clock()
        tree(w, text, count, row)
        row.update(first_ns=clock()-start, bind_ns=bound-start)
        row["idle_kib"] = memory(w)["VmRSS"]
        row["warm_ns"] = []
        for _ in range(3):
            t = clock()
            gen = tree(w, text, count, row)
            row["warm_ns"].append(clock()-t)

        value = f"edit-{row['serial']:03}"
        edit = step(gen, 2, condition("textbox", "Input", text), condition("textbox", "Input", value),
                    role="textbox", name="Input", value=value)
        row["edit_ns"], row["edit"] = action(w, app, edit, (text, count), (value, count))
        value = row["edit"][3]
        previous = gen
        gen = tree(w, value, count, row)
        assert gen > previous

        def press(g):
            return step(g, 1, condition("label", "Count", str(count)),
                        condition("label", "Count", str(count+1)), role="button", name="Add")

        _, row["stale"] = action(w, app, press(previous), (value, count))
        row["press_ns"], row["press"] = action(w, app, press(gen), (value, count), (value, count+1))
        count = row["press"][4]
        tree(w, value, count, row)
        row.update(value=value, clicks=count, peak_kib=memory(w)["VmHWM"])
    assert w.proc.returncode == 0
    row["cpu_us"] = cpu_us()-used


def main(round_id):
    assert __debug__ and os.environ["XDG_RUNTIME_DIR"].startswith("/tmp/")
    backend = os.environ["GDK_BACKEND"]
    with open(f"{backend}-{round_id}.jsonl", "x") as out, subprocess.Popen(
            ["./fixture"], stdin=-1, stdout=-1) as app:
        sleep(.6)  # Same registration interval as experiments/linux-latest-benchmark.
        assert audit(app) == ("start", 0)
        last = 0
        for pair in range(13):
            order = ("cpp", "zig") if (pair+round_id) % 2 else ("zig", "cpp")
            for pos, lang in enumerate(order):
                row = dict(backend=backend, run=round_id, pair=pair, serial=pair*2+pos+1, lang=lang)
                try:
                    trial(app, row, last)
                    last = row["clicks"]
                    row["ok"] = True
                finally:
                    print(json.dumps(row), file=out, flush=True)
        assert audit(app) == (row["value"], last)
        app.stdin.close()
        assert app.wait(timeout=5) == 0


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main(int(sys.argv[1]))
