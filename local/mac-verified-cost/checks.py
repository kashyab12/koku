"""Batch exact read-only conditions on a dedicated worker. No state between reads."""
import json
from adapters import require
from engine.client import PROBE, TREE, condition, words


def verify(fields, expected):
    require(expected and all(k and isinstance(v, str) for k, v in expected.items()), "conditions")
    found = {}
    for key, value in fields:
        if key in expected:
            require(key not in found, "ambiguous")
            found[key] = value
    require(found == expected, "mismatch")


def observe(worker, role, expected, row, separate=False):
    require(expected and all(expected), "conditions")
    generation = None

    def call(op, payload):
        nonlocal generation
        reply = worker.call(op, payload)
        row["bytes"] = row.get("bytes", 0) + 36 + len(reply.data)
        require(reply.status == 1, f"md_{reply.status}")
        require(reply.generation > 0 and generation in (None, reply.generation), "changed")
        generation = reply.generation
        return reply.data

    if separate:
        for key, value in expected.items():
            require(isinstance(value, str), "conditions")
            call(PROBE, condition(role, key, value))
        return
    nodes = json.loads(call(TREE, words(4 << 20)))
    fields = [(x["name"], x.get("value")) for x in nodes if x["role"] == role]
    row["fields"] = sum(name.startswith("Order") and "Item" in name for name, _ in fields)
    row["groups"] = sum(x["role"] == "group" and x["name"].startswith("Order") for x in nodes)
    verify(fields, expected)
