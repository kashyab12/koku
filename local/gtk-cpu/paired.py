# Appended to the shared linux-cpp helpers by paired.sh.

if not __debug__:
    raise RuntimeError("Assertions required")
backend = os.environ["GDK_BACKEND"]
run = int(os.environ["ROUND"])
rows = []
with subprocess.Popen(["./fixture"], stdin=-1, stdout=-1) as app, \
        Worker("bin/worker", "before.so") as old, \
        Worker("bin/worker", "platform/linux/libmd_linux.so") as new:
    time.sleep(0.6)  # Initial registration only, as in linux-cpp.
    assert audit() == ("start", 0)
    for worker in (old, new):
        assert worker.bind(app.pid, "Matched GTK").status == 1
    buses = [int(p.parent.name) for p in Path('/proc').glob('[0-9]*/comm')
             if p.read_text().strip() == 'dbus-daemon' and (p.parent / 'cmdline').read_bytes()]
    assert len(buses) == 2
    for i in range(60):
        order = (old, new) if (i+run) % 2 else (new, old)
        for pos, worker in enumerate(order):
            pids = {"md": worker.proc.pid}
            idle = order[1-pos].proc.pid
            start = cpu(idle)
            row = measure("md", "press", i, pos)
            row["idle_ns"] = cpu(idle)-start
            row["driver"] = "before" if worker is old else "candidate"
            rows.append(row)
    assert audit()[1] == sum(r["outcome"] == "pass" for r in rows)
    app.stdin.close()
    assert app.wait(timeout=5) == 0
assert old.proc.returncode == new.proc.returncode == 0
(Path(os.environ["RESULTS"]) / f"paired-{backend}-{run}.json").write_text(json.dumps(rows))
