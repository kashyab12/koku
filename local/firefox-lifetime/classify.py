"""Identify which removal, if any, revoked P9b. Never use this to authorize input."""
from collections import Counter
from pathlib import Path
import sys


def classify(line):
    _, _, source, signature, *fields = line.split()
    data = dict(field.split("=", 1) for field in fields)
    if signature != "((so))":
        return "malformed"
    if data["sender"] != data["bound"] or data["owner"] != data["bound"]:
        return "owner mismatch"
    for role in ("page", "doc", "verified", "validating"):
        if data[role] == "1":
            return role
    if data["change"] == "0" and data["chain"] == "1":
        return "chain"
    return "unrelated"


def report(lines):
    counts = Counter()
    for number, line in enumerate(lines, 1):
        if line.startswith("OBS remove "):
            cause = classify(line)
            counts[cause] += 1
            if cause == "unrelated":
                continue
        elif line.startswith("OBS proof "):
            print(line.split()[2], dict(counts))
            counts.clear()
            continue
        elif not line.startswith(("OBS enter ", "OBS lost ", "OBS after ", "OBS dispatch ")):
            continue
        print(number, line)
    if counts:
        raise ValueError("unattributed removal")


if __name__ == "__main__":
    report(Path(sys.argv[1]).read_text().splitlines())
