"""Tiny scripted control. The only model input is the task and visible line."""
import json
import re
import sys
from time import monotonic_ns


def decide(task, line):
    match = re.fullmatch(r"([a-z]*)order ([0-9]{2})", line)
    if not match or task not in ("route", "priority"):
        raise ValueError("invalid observation")
    prefix, digits = match.groups()
    route = "ew"[int(digits[0]) % 2] + "ns"[int(digits[1]) % 2]
    priority = "hl"[int(digits) < 50] + "ab"[int(digits) % 3 == 0]
    goal = route if task == "route" else route + priority
    if not goal.startswith(prefix) or (task == "priority" and len(prefix) < 2):
        raise ValueError("unexpected edit")
    return goal[len(prefix)] if prefix != goal else "Control+s"


if __name__ == "__main__":
    print("ready", flush=True)
    for packet in sys.stdin.buffer:
        start = monotonic_ns()
        action = decide(**json.loads(packet))
        print(action, monotonic_ns() - start, flush=True)
