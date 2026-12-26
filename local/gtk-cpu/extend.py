"""Add bus CPU accounting to a disposable copy of the paired benchmark."""
from pathlib import Path

path = Path("local/linux-cpp/bench.py")
source = path.read_text()


def patch(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(old)
    source = source.replace(old, new)


patch("    reference = None", """    # Include both session and accessibility buses. Exclude dead daemons.
    buses = [int(p.parent.name) for p in Path('/proc').glob('[0-9]*/comm')
             if p.read_text().strip() == 'dbus-daemon'
             and (p.parent / 'cmdline').read_bytes()]
    assert len(buses) == 2, buses
    reference = None""")
patch("    costs = {", """    bus_start = sum(map(cpu, buses))
    costs = {""")
patch("    assert actual == expected,", """    row["bus_ns"] = sum(map(cpu, buses)) - bus_start
    assert actual == expected,""")
path.write_text(source)
