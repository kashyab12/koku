"""Independent payload-size control, including the first exchange at each size."""
import csv
import os
import tempfile
from statistics import median

from adapters import Lines, child, require, timed


with tempfile.TemporaryDirectory(dir=os.environ["MAKO_THREAD_SCRATCH_DIR"]) as home:
    with open(os.path.join(os.environ["MAKO_THREAD_SCRATCH_DIR"], "echo.csv"), "x") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["bytes", "iteration", "roundtrip_us"])
        for size in (344, 2154, 3680, 5910, 17900):
            with child(["/bin/cat"], home) as echo:
                stream = Lines(echo)
                payload = b"." * (size - 1)
                times = []
                for i in range(100):
                    row = {}
                    with timed(row, "pipe"):
                        reply = stream.exchange(payload)
                    require(reply == payload, "echo")
                    times.append(round(row["pipe"] * 1000, 3))
                    writer.writerow([size, i, times[-1]])
                print(size, median(times), "us")
