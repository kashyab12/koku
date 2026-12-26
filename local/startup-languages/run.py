"""Native POSIX fixture only. Never accepts an adapter path."""
import argparse
import csv
import math
import os
from pathlib import Path
import random
import resource
import shutil
import signal
import statistics
import struct
import subprocess
import tempfile
from time import perf_counter_ns as clock

HERE = Path(__file__).resolve().parent
NAMES = ("cpp", "rust", "zig", "blood", "full")
ROUNDS = 40
BATCH = 512
FIELDS = "round worker reads open_ns first_ns batch_ns child_us idle_kib bytes".split()
TREE = b'[{"role":"label","name":"op"}]'
GEN = (1 << 53) + 1


def pair(i, op, binding, args, data=b"", status=1):
    body = struct.pack("<III", op, 5000, binding) + args
    request = struct.pack("<II", len(body), i) + body
    expected = struct.pack("<IiiIQIII", i, status, 0, 0, GEN, len(data), 0, 0)
    return request, expected + data


OPEN = pair(1, 1, 0, struct.pack("<III", 42, 0, 8) + b"Fixture\0")
CAP = struct.pack("<I", 4096)
FIRST = pair(2, 3, 1, CAP, TREE)
MORE = [pair(i, 3, 1, CAP, TREE) for i in range(3, BATCH + 3)]
NEGATIVE = [pair(2, 3, 1, CAP, status=-1), pair(3, 3, 99, CAP, status=-1),
            pair(4, 3, 1, CAP + CAP, status=-1), pair(5, 3, 1, CAP, TREE)]


def exchange(proc, request, expected):
    proc.stdin.write(request)
    proc.stdin.flush()
    if proc.stdout.read(len(expected)) != expected:
        raise ValueError("reply mismatch")


def cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def expired(signum, frame):
    raise TimeoutError("fixture stalled")


def trial(folder, name, count, test=False):
    binary = folder / name
    env = dict(HOME=str(folder / "home"), TMPDIR=str(folder / "tmp"),
               MD_ADAPTER=str(folder / "fake.so"))
    cmd = [str(binary)]
    before = cpu()
    start = clock()
    proc = subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        signal.alarm(10)
        exchange(proc, *OPEN)
        opened = clock()
        exchange(proc, *FIRST)
        first = clock()
        if count:
            for request, expected in MORE:
                exchange(proc, request, expected)
        batch = clock() - first if count else 0
        if test:
            for request, expected in NEGATIVE:
                exchange(proc, request, expected)
        # External RSS probe is a separate child. Exclude its CPU from the delta.
        pre_probe = cpu()
        rss = int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(proc.pid)]))
        post_probe = cpu()
        proc.stdin.close()
        if proc.wait() or proc.stdout.read():
            raise ValueError("bad exit or trailing bytes")
        elapsed = (pre_probe - before) + (cpu() - post_probe)
        return (name, count, opened - start, first - start, batch,
                round(elapsed * 1e6), rss, binary.stat().st_size)
    finally:
        signal.alarm(0)
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdout.close()
        proc.stdin.close()


def measure(path):
    env = os.environ.copy()
    for key in ("BLOOD", "RUSTC", "ZIG"):
        env.setdefault(key, shutil.which(key.lower()) or key.lower())
    with tempfile.TemporaryDirectory(dir=env.get("MAKO_THREAD_SCRATCH_DIR")) as tmp:
        folder = Path(tmp).resolve()
        subprocess.run(["sh", "build.sh", folder, HERE.parents[1]], cwd=HERE,
                       env=env, check=True)
        run(folder, path)


def run(folder, path):
    signal.signal(signal.SIGALRM, expired)
    for name in NAMES:
        trial(folder, name, 0, True)
    rng = random.Random(42)
    with path.open("x") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(FIELDS)
        for i in range(ROUNDS):
            order = [(n, k) for n in NAMES for k in (0, BATCH)]
            rng.shuffle(order)
            for name, count in order:
                writer.writerow((i, *trial(folder, name, count)))


def summary(path):
    groups = {(n, k): {} for n in NAMES for k in (0, BATCH)}
    with path.open() as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != FIELDS:
            raise ValueError("unexpected schema")
        for row in reader:
            name = row.pop("worker")
            values = {key: int(val) for key, val in row.items()}
            i, count = values.pop("round"), values.pop("reads")
            group = groups[name, count]
            batch = values.pop("batch_ns")
            if (i in group or i not in range(ROUNDS) or min(values.values()) <= 0
                    or values["first_ns"] <= values["open_ns"]
                    or (batch <= 0 if count else batch != 0)):
                raise ValueError("invalid row")
            group[i] = dict(values, batch_ns=batch)
    if any(len(g) != ROUNDS for g in groups.values()):
        raise ValueError("incomplete data")
    print("worker   open_ms first_ms p95_ms batch_us/read CPU_short_us CPU_batch_us idle_KiB bytes")
    for n in NAMES:
        short = list(groups[n, 0].values())
        long = list(groups[n, BATCH].values())
        rows = short + long
        def med(field, sample=rows):
            return statistics.median(r[field] for r in sample)
        if len({r["bytes"] for r in rows}) != 1:
            raise ValueError("binary size changed")
        tail = sorted(r["first_ns"] for r in rows)[math.ceil(.95 * len(rows)) - 1]
        print(f'{n:7} {med("open_ns")/1e6:8.3f} {med("first_ns")/1e6:8.3f} '
              f'{tail/1e6:7.3f} {med("batch_ns", long)/BATCH/1000:13.2f} '
              f'{med("child_us", short):12.1f} {med("child_us", long):12.1f} '
              f'{med("idle_kib", long):8.1f} {med("bytes"):7.0f}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--measure", type=Path)
    args = parser.parse_args()
    if args.measure:
        measure(args.measure)
    summary(args.measure or HERE / "raw.csv")
