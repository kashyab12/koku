"""Opt-in macOS study. Keep results only after all checks pass."""
import csv
import itertools
import math
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ["safe_get", "safe_index", "unchecked", "cpp_scan"]
CASES = [(64, 0), (4096, 0), (4096, 1)]
ORDERS = list(itertools.permutations(range(4)))
FIELDS = "rows mixed pair slot kernel phase scans wall_ns cpu_us peak_bytes".split()


def command(*args):
    return subprocess.check_output(args, text=True, timeout=45, cwd=HERE)


def build(tmp):
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("This study inspects Apple arm64 assembly and Darwin RSS.")
    cpp = ["clang++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", "scan.cpp"]
    obj = tmp / "scan.o"
    command(*cpp, "-c", "-o", obj)
    clang = command(*cpp, "-S", "-o", "-")
    rust = ["rustc", "--edition", "2021", "-O", "-D", "warnings",
            "-C", f"link-arg={obj}", "study.rs"]
    command(*rust, "--test", "-o", tmp / "tests")
    print(command(tmp / "tests"))
    exe = tmp / "study"
    asm = tmp / "study.s"
    command(*rust, "--emit", f"asm={asm},link={exe}")
    code = asm.read_text() + "\n" + clang
    meta = [platform.mac_ver()[0] + " arm64", command("rustc", "-Vv").strip(),
            command("clang++", "--version").splitlines()[0],
            f"combined executable {exe.stat().st_size} bytes"]
    for name in NAMES:
        alias = re.search(rf"^_{name} = _(\w+)$", code, re.M)
        if alias:
            meta.append(f"{name} aliases {alias[1]}")
            continue
        block = code.split(f"\n_{name}:")[1].split(".cfi_endproc")[0]
        ops = re.findall(r"^\t([a-z][a-z0-9.]*)\b", block, re.M)
        meta.append(f"{name} {len(ops)} instructions, {ops.count('bl')} direct calls")
    for line in command("nm", "-n", exe).splitlines():
        if line.split()[-1] in ["_" + name for name in NAMES]:
            meta.append(line)
    return exe, "\n".join(meta) + "\n"


def measure(exe):
    for pair, order in enumerate(ORDERS, 1):
        for n, mixed in CASES:
            for slot, k in enumerate(order, 1):
                lines = command(exe, str(k), str(n), str(mixed)).splitlines()
                for phase, line in zip(["first", "warm"], lines, strict=True):
                    yield [n, mixed, pair, slot, NAMES[k], phase, *map(int, line.split(","))]


def percentiles(values):
    vals = sorted(values)
    return "/".join(f"{vals[math.ceil(len(vals)*q)-1]:.3f}" for q in (.5, .95))


def report(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    data = {}
    for row in rows:
        n, mixed, pair, slot, scans, wall, cpu, rss = (
            int(row[key]) for key in FIELDS if key not in ("kernel", "phase"))
        phase = row["phase"]
        assert (n, mixed) in CASES and phase in ("first", "warm")
        assert 1 <= pair <= 24 and 1 <= slot <= 4 and min(wall, rss) > 0 and cpu >= 0
        assert NAMES[ORDERS[pair-1][slot-1]] == row["kernel"]
        assert scans == (1 if phase == "first" else 2097152 // n)
        key = (n, mixed, phase, row["kernel"], pair)
        assert key not in data
        data[key] = wall / scans, cpu * 1000 / scans, rss
    assert len(data) == len(CASES)*24*4*2
    print("rows mixed phase kernel wall_ns cpu_ns safe_index_wall/kernel_wall peak_bytes_max")
    for n, mixed in CASES:
        for phase in ("first", "warm"):
            def samples(name):
                return [data[n, mixed, phase, name, pair] for pair in range(1, 25)]
            base = samples("safe_index")
            for name in NAMES:
                batch = samples(name)
                wall, cpu, peak = zip(*batch)
                print(n, mixed, phase, name, percentiles(wall),
                      percentiles(cpu) if phase == "warm" else "-",
                      percentiles(b[0]/w for b, w in zip(base, wall)), max(peak))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    if len(sys.argv) == 2 and sys.argv[1] == "report":
        report(HERE / "raw.csv")
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        out = Path(sys.argv[2]).resolve()
        out.mkdir()
        with tempfile.TemporaryDirectory(dir=out) as td:
            binary, info = build(Path(td))
            print(info)
            rows = list(measure(binary))
        (out / "compiler.txt").write_text(info)
        with (out / "raw.csv").open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([FIELDS, *rows])
        report(out / "raw.csv")
    else:
        raise SystemExit("run.py report | run.py run NEW_DIRECTORY")
