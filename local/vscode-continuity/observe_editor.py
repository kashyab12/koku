"""Read-only acquisition. RUN stays outside the loop."""
import json
from time import monotonic

import client
from holdout import STATUS, unique


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def bind(driver, pid, title):
    worker = driver.worker
    if not worker:
        return driver.bind(pid, title)
    if worker.binding:
        need(worker.call(client.CLOSE).status == 1, "close binding failed")
    # Match the adapter's five-second opening budget, including on rebind.
    reply = worker.call(client.OPEN, client.words(pid, 1) + client.string(title), budget=5000)
    need(reply.status == 1, f"bind {STATUS.get(reply.status)}")


def acquire(row, driver, prefix, check, seconds=45):
    worker = driver.worker
    deadline = monotonic() + seconds
    candidate = None
    history = row.setdefault("reads", [])

    def observe(command, payload):
        left = int(1000 * (deadline - monotonic()))
        need(left > 0, "TREE timeout")
        result = worker.call(command, payload, budget=min(5000, left))
        history.append([command, result.status, result.generation])
        return result

    for _ in range(16):
        tree = observe(client.TREE, client.words(1048576))
        row["tree_bytes"].append(len(tree.data))
        if tree.status in (-2, -3, -6):
            continue
        need(tree.status == 1, f"TREE {STATUS.get(tree.status)}")
        node = unique((n for n in json.loads(tree.data) if n["role"] == "textbox"
                       and n.get("value", "").partition("\n")[0] == prefix), "editor")
        # A virtual page is the entire accessibility predicate. The file
        # itself is checked separately, including the invisible tail.
        pre = client.condition("focused-textbox", node["name"], node["value"])
        need(candidate is None or pre == candidate, "focus changed")
        candidate = pre
        # RUN repeats the focused read under this generation before input.
        check()
        current = worker.wait()
        need(current.status == 1, "generation unavailable")
        if current.generation == tree.generation:
            need(monotonic() < deadline, "TREE timeout")
            driver.generation, driver.pre = tree.generation, pre
            row["tree_match"].append(True)
            row.setdefault("page_bytes", []).append(len(node["value"].encode()))
            return
    raise RuntimeError("TREE stale")
