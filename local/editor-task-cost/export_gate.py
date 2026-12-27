"""Optional offline comparison export. Each pair has two fresh desktops."""
import json
import sys

from plan import ORDERS
from summary import complete, validate_schedule


def export(rows):
    mode = validate_schedule(rows)
    variant = "client" if mode == "measure" else "single"
    for row in rows:
        if row["arm"] == "mako":
            continue
        pair = ORDERS.index(row["number"]) + 1
        cua = row["arm"] == "cua"
        status = "verified" if complete(row) else "failed"
        if row.get("error") == "RUN unknown":
            status = "unknown"
        elif row.get("error") in ("RUN refused", "foreground_unavailable"):
            status = "refused"
        item = dict(v=1, task=f"arm64-{row['app']}-{variant}-session",
                    session=f"b{row['block']}", pair=pair, arm="cua" if cua else "mako",
                    order=1 if cua == bool(pair % 2) else 2, status=status)
        for source, field in (("total", "wall_ms"), ("cpu", "cpu_ms"), ("to_launch", "startup_ms")):
            if source in row:
                item[field] = row[source] / 1000
        if "pipe_bytes" in row:
            item["bytes"] = row["pipe_bytes"]
        yield item


if __name__ == "__main__":
    for attempt in export([json.loads(line) for line in sys.stdin]):
        print(json.dumps(attempt, separators=(",", ":")))
