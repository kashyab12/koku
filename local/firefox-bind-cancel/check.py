"""Run at driver root with Pillow installed. Uses the original Mako audit rules."""
import json
from pathlib import Path
import re
import sys

from stage import module, here

plan = module("fixed", here/"plan.py")
prior = module("previous", "local/firefox-reliability-set/check.py")
root = Path(sys.argv[1]) if len(sys.argv) > 1 else here/"results"
require = prior.require


def schedule(index):
    for entry in plan.pairs[index].split():
        yield tuple(entry.split(":")[1:])


def rows(i):
    return list(map(json.loads, (root/f"{i}.jsonl").read_text().splitlines()))


def trace(i):
    return (root/f"{i}.txt").read_text()


def controls():
    probes = rows(2)
    require([(r["candidate"],r["probe"],r["seed"]) for r in probes] ==
            [(1,"pid","5173"),(1,"title","8052")], "control order")
    for r in probes:
        require(r.get("failure") == "bind unmet" and not r.get("bound") and
                not r["passed"] and r["stage"] == "bind" and not r["audits"] and
                r["after_failure"] == prior.STATES[0], "wrong target")
    print("Wrong PID and title refused")


controls()
if len(sys.argv) > 2 and sys.argv[2] == "controls":
    sys.exit()
# Reuse check_guest, check_row and state decoding. Extend only the set of
# referenced PNGs to account for the two additional refusal probes.
prior.schedule = schedule
original = prior.check_guest
def guest(index, group, log, pixels):
    original(index, group, log, pixels)
    expected = [int(e[0]) for e in plan.pairs[index].split()]
    require([r["candidate"] for r in group] == expected ==
            list(map(int,re.findall(r"^OBS candidate (\d)$",log,re.M))), "order")
    for row, block in zip(group, log.split("OBS fresh ")[1:]):
        if row["passed"]:
            require(re.findall(r"^OBS after \S+ \S+ (.+)$",block,re.M) == [
                "org.freedesktop.DBus.Error.UnknownObject","document web","frame"], "lifetime")
        if row.get("bound"):
            require(re.search(r"OBS budget limit=1000 .* first=1 end_ms=\d{1,3}\n",block), "budget")
    if not index:
        for row in rows(2):
            seed = row["seed"]
            proof, = re.findall(r"^OBS proof mako:"+seed+r" (\w+)$",trace(2),re.M)
            for digest in [*row["frames"],proof]:
                require(pixels(seed,digest) == prior.STATES[0], "refusal pixels")

prior.check_guest = guest
data = prior.load(root)
for arm in (0,1):
    group = [r for r in data if r["candidate"] == arm]
    print("candidate" if arm else "serial", "bound", sum(bool(r.get("bound")) for r in group),
          "audited", [sum(k in r["audits"] for r in group) for k in prior.KEYS],
          "passed", sum(r["passed"] for r in group))
    for r in group:
        print(r["seed"], dict(r["steps_us"])["bind"], r["stage"], r.get("failure","pass"),
              r.get("after_failure", r.get("last")))
print("Unique PNGs", len(list(root.glob("*.png"))))
