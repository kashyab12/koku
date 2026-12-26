"""Validate and condense the separate signal trace. Includes warmups."""
import csv
import sys

writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["task", "pair", "position", "status", "generation_delta", "events"])
pending = None
count = 0
for line in sys.stdin:
    if line.startswith("PAIR "):
        assert pending is None
        _, pair, position = line.split()
        pending = []
    elif line.startswith("EVENT "):
        pending.append(line.strip().split(" ", 1)[1])
    elif line.startswith("SEND "):
        _, task, status, delta = line.split()
        assert int(delta) == len(pending) + (status == "1")
        writer.writerow([task, pair, position, status, delta, "|".join(pending)])
        pending = None
        count += 1
assert pending is None and count == 168
