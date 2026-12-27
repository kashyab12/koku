def fresh(row, driver, key, value, goal, audit, scope):
    # Charge probes, renewal and RUN to one admission deadline.
    deadline = monotonic_ns() + 20_000_000_000
    def left():
        ms = (deadline - monotonic_ns()) // 1_000_000
        require(ms > 0, "preflight timeout")
        return ms

    floor = 0
    for attempt in range(3):
        left()
        measured(row, "read", read, row, driver, value, True)
        issued = driver.generation
        require(issued >= floor and row["tree_match"][-1], "TREE mismatch")
        audit()
        current = driver.worker.wait()
        require(current.status == 1, "generation unavailable")
        approved = current.generation == issued
        if approved:
            left()
            if attempt:
                scope.check(key, again=True)
            try:
                scope.finish(key, issued)
                scope.check(key, again=True)
                current = driver.worker.wait()
                require(current.status == 1, "generation unavailable")
                if current.generation == issued:
                    pre = client.condition("focused-textbox", "Reference", value)
                    current = driver.worker.call(client.PROBE, pre, budget=min(5000, left()))
                    print("OBS preflight", key, issued, current.status, current.generation,
                          file=sys.stderr)
                    if current.status == 1 and current.generation == issued:
                        measured(row, key, send, driver, key, value, goal, left)
                        return
                    # Native negative returns can skip the trailing observation.
                    # A later WAIT cannot attribute such a refusal to churn.
                    require(current.status == -3 and current.generation > issued,
                            "preflight refused")
            finally:
                (Path.home() / "decision").unlink(missing_ok=True)
        require(current.generation > issued, "generation regressed")
        floor = current.generation
        print("OBS discarded", key, issued, floor, "approved", approved, file=sys.stderr)
        row.setdefault("discarded_tree_match", []).append(row["tree_match"].pop())
    raise RuntimeError("TREE stale")
