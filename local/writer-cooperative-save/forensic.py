"""Separate evidence only. No edit or store is available here."""
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from audit import require, disk
from compare import fingerprint
from contract import content
from run import launch, Atspi, o
from observe import read


def inspect_saved(folder, expected, guard):
    a = folder/"order-10.fodt"
    b = folder/"order-01.fodt"
    stamp = disk(a, [expected]), disk(b, [guard])
    p, = ET.parse(a).iter("{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p")
    br, = p
    require(br.tag == "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}soft-page-break"
            and p.text == expected[:3788] and br.tail == expected[3788:], "marker")
    return stamp


def main():
    require(Path("/.dockerenv").is_file() and Path.cwd() == Path("/work")
            and os.getuid() == 65534 and os.listdir("/sys/class/net") == ["lo"], "private")
    nonce = json.loads(Path(__file__).with_name("plan.json").read_text())["nonce"]
    expected = "x"+content("long", nonce)
    guard = "protected "+nonce
    home = Path.home()
    folder, = [p.parent for p in Path("/tmp").glob("tmp.*/order-10.fodt")
               if p.stat().st_size > 10000]
    require(not any(p.read_text().strip() == "soffice.bin"
                    for p in Path("/proc").glob("[0-9]*/comm")), "process still running")
    stamp = inspect_saved(folder, expected, guard)
    require((folder/"order-01.fodt").read_bytes() == o.document(home/"order-01.fodt", guard),
            "guard bytes")
    for name in ("order-10.fodt", "order-01.fodt"):
        with (home/name).open("xb") as f:
            f.write((folder/name).read_bytes())
    copies = inspect_saved(home, expected, guard)
    require([x[1] for x in stamp] == [x[1] for x in copies], "copy")
    Atspi.get_desktop(0)
    sibling = launch(home/"order-01.fodt", "guard")
    fresh = launch(home/"order-10.fodt", "fresh")
    require(fresh.pid != sibling.pid and fresh.xid != sibling.xid, "collision")
    other = read(sibling, False)
    live, parts, sizes, _ = read(fresh, True)
    require(other[:2] == ([guard], [guard]) and other == read(sibling, False), "guard")
    require(live == [expected] and parts == [expected[:3788], expected[3788:]]
            and sizes == ["12","12"], "reopen")
    fresh.verify(True)
    o.proof("primary")
    fresh.handles[0].close(True)
    require(fresh.proc.wait(timeout=15) == 0, "close")
    require(inspect_saved(home, expected, guard) == copies
            and inspect_saved(folder, expected, guard) == stamp, "disk drift")
    print(json.dumps(dict(xml=fingerprint([expected]), model=fingerprint(live),
                          parts=fingerprint(parts), guard=fingerprint([guard]),
                          file=stamp[0][1], guardFile=stamp[1][1], marker=3788,
                          copy=True, closed=True)), flush=True)


if __name__ == "__main__":
    main()
