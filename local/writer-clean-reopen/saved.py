from xml.etree import ElementTree as ET
from audit import require, disk


def exact(path, value):
    stamp = disk(path, [value])
    t = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    root = ET.fromstring(path.read_bytes())
    p, = root.iter(t+"p")
    marker, = root.iter(t+"soft-page-break")
    require(list(p) == [marker] and not len(marker) and not marker.attrib and not marker.text
            and p.text == value[:3788] and marker.tail == value[3788:], "saved marker")
    require(disk(path, [value]) == stamp, "marker audit drift")
    return stamp
