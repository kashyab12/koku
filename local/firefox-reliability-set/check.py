"""From driver root. No browser, network, driver or guest required."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys

from PIL import Image
from plan import ARMS, KEYS, STATES, schedule

sys.path.insert(0, str(Path("local/desktop-matrix").resolve()))
import tasks


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def check_row(row, proof, pixels, discarded):
    arm = row["arm"]
    passed = row["passed"]
    require(type(passed) is bool and passed == ("failure" not in row), "outcome")
    require(row["app"] == "firefox" and "probe" not in row and "diagnostic" not in row, "mode")
    if row.get("failure") == "session failed":
        require(not row["steps_us"] and not proof and not row.get("audits"), "lost session")
        return
    steps = [name for name, us in row["steps_us"] if type(us) is int and us >= 0]
    require(len(steps) == len(row["steps_us"]) and steps and row["stage"] == steps[-1], "steps")
    head = ["startup", "launch", "initial", "bind"]
    require(steps[:4] == head[:len(steps)], "setup")
    bound = row.get("bound", False)
    require(type(bound) is bool and (len(steps) >= 4 if bound else len(steps) <= 4), "bind")
    audits = row["audits"]
    require(audits == KEYS[:len(audits)], "audit order")
    frames = row["frames"]
    require(len(frames) <= 6 and (len(frames) > 0) == (len(steps) >= 4), "initial")
    require(len(discarded) == len(row.get("discarded_tree_match", []))
            and all(v is True for v in row.get("discarded_tree_match", [])), "discard evidence")
    pos = 4
    for i, key in enumerate(KEYS):
        if pos >= len(steps):
            break
        start = pos
        while pos < len(steps) and steps[pos] == "read":
            pos += 1
        require(1 <= pos-start <= (3 if arm == "mako" else 1), "read count")
        if pos == len(steps):
            require(pos-start-1 <= discarded.count(key) <= pos-start, "terminal read")
            break
        require(discarded.count(key) == pos-start-1, "unexplained read")
        require(steps[pos] == key and bound, "key order")
        require(len(row["tree_match"]) > i and (arm == "cua" or row["tree_match"][i] is True), "target")
        pos += 1
        if pos == len(steps):
            break
        require(steps[pos] == "audit", "missing pixel check")
        pos += 1
        if pos < len(steps):
            require(i < len(audits), "continued without audit")
    require(pos >= len(steps), "extra step")
    checks = steps.count("audit")
    require(len(audits) <= checks <= len(audits)+1, "audit count")
    if bound:
        require(len(audits) <= len(frames)-1 <= checks, "frame count")
    if frames and (steps[-1] != "audit" or checks == len(frames)-1):
        require(row["last"] == STATES[len(frames)-1], "last observation")
    if passed:
        require(bound and audits == KEYS and row["last"] == STATES[-1]
                and proof == frames[4] and "after_failure" not in row, "false success")
    elif "unknown" in row["failure"]:
        require(steps[-1] in KEYS + ["bind", "read"] and checks == len(audits), "unknown replay")
        if row["failure"].startswith("RUN "):
            require(steps[-1] == KEYS[len(audits)], "unknown action")
    for index, digest in enumerate(frames):
        require(pixels(digest) == STATES[index], f"pixels {index}")
    if not passed:
        require(bool(proof) == ("after_failure" in row), "failure proof")
        require(proof or "initial" not in steps or row.get("postmortem_failed"), "missing snapshot")
        if proof:
            require(pixels(proof) == row.get("after_failure"), "failure pixels")


def check_guest(guest, rows, trace, pixels):
    plan = list(schedule(guest))
    require([(r["arm"], r["seed"]) for r in rows] == plan, "schedule")
    blocks = trace.split("OBS fresh ")[1:]
    require(len(blocks) == len(plan), "trace count")
    for row, (arm, seed), block in zip(rows, plan, blocks):
        require(block.startswith(f"{arm}:{seed} workflow\n"), "trace order")
        refs = re.findall(r"^OBS proof (.*)$", block, re.M)
        require(len(refs) <= 1 and (not refs or refs[0].startswith(f"{arm}:{seed} ")), "proof order")
        proof = refs[0].split()[-1] if refs else None
        discarded = re.findall(r"^OBS discarded (\w+) ", block, re.M)
        check_row(row, proof, lambda digest: pixels(seed, digest), discarded)


def load(root):
    slips = {}
    used = set()

    def pixels(seed, digest):
        require(re.fullmatch("[0-9a-f]{64}", digest), "digest")
        data = (root / (digest + ".png")).read_bytes()
        require(sha256(data).hexdigest() == digest, "hash")
        used.add(digest)
        with Image.open(BytesIO(data)) as image:
            require(image.size == (1280, 1024) and image.mode == "RGB", "screen")
            state = tasks.inspect(image)
            if state:
                x, y = tasks.web.locate(image, (22, 105, 88))
                slip = image.crop((x, y+168, x+256, y+380)).tobytes()
                require(slips.setdefault(seed, slip) == slip, "changed reference slips")
            return state

    all_rows = []
    for guest in range(2):
        rows = list(map(json.loads, (root / f"{guest}.jsonl").read_text().splitlines()))
        check_guest(guest, rows, (root / f"{guest}.txt").read_text(), pixels)
        all_rows.extend(rows)
    require(len(set(slips.values())) == len(slips), "reused fixture")
    require(used == {p.stem for p in root.glob("*.png")}, "unreferenced proof")
    return all_rows


def summary(rows):
    for arm in ARMS:
        group = [r for r in rows if r["arm"] == arm]
        print(arm, "rows", len(group))
        for stage in ["launch", "bind", *KEYS, "final"]:
            def counts(r):
                steps = [s for s, _ in r["steps_us"]]
                audits = r.get("audits", [])
                if stage == "launch":
                    return "launch" in steps, "initial" in steps
                if stage == "bind":
                    return "bind" in steps, bool(r.get("bound"))
                if stage == "final":
                    return True, r["passed"]
                return stage in steps, stage in audits
            attempted, ok = zip(*map(counts, group))
            print(stage, sum(ok), "/", sum(attempted), "attempted,", len(group), "scheduled")
        print("decoy at exit", dict(Counter(
            (r.get("last" if r["passed"] else "after_failure") or ["", "unobserved"])[1]
            for r in group)))
        print("unknown", sum("unknown" in r.get("failure", "") for r in group))
        for row in group:
            if not row["passed"]:
                print(row["seed"], row.get("stage"), row["failure"], row.get("after_failure"))
    done = [{r["seed"] for r in rows if r["arm"] == arm and r["passed"]} for arm in ARMS]
    print("both", sorted(done[0] & done[1]), "CUA only", sorted(done[0]-done[1]),
          "Mako only", sorted(done[1]-done[0]), "neither", len(rows)//2-len(done[0]|done[1]))


if __name__ == "__main__":
    summary(load(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results")))
