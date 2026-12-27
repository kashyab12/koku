def fresh(row, driver, key, value, goal, audit, scope):
    # Scope already pinned this exact chain. Nothing below RUN is retried.
    for attempt in range(3):
        measured(row, "read", read, row, driver, value, True)
        audit()
        current = driver.worker.wait()
        require(current.status == 1, "generation unavailable")
        if current.generation == driver.generation:
            scope.finish(key, driver.generation)
            measured(row, key, send, driver, key, value, goal)
            return
        print("OBS discarded", key, driver.generation, current.generation, file=sys.stderr)
        row.setdefault("discarded_tree_match", []).append(row["tree_match"].pop())
    raise RuntimeError("TREE stale")
