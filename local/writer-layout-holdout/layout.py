"""Generated ASCII fixtures and an audit limited to their saved shape."""
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from xml.etree import ElementTree as ET
import json

from audit import disk, paragraphs, require

plan = json.loads(Path(__file__).with_name("plan.json").read_text())
layouts = plan["layouts"]
nonce = plan["nonce"]


def generate(name):
    size, count, sentence = layouts[name]
    return size, " ".join(sentence.format(i) for i in range(1, count+1)) + " " + nonce


def fixture(name, direct, office):
    if name not in layouts:
        raw, guard, source, protected = direct.fixture(
            name if name in ("split", "suffix") else "primary", nonce)
        return 12, raw, guard, source, protected
    size, raw = generate(name)
    guard = "protected " + nonce
    path = Path("order-10.fodt")
    style = f"""<office:styles
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0">
 <style:default-style style:family="paragraph">
 <style:text-properties fo:font-size="{size}pt"/></style:default-style>
 </office:styles><office:body>"""
    source = office.document(path, raw).replace(b"<office:body>", style.encode())
    return size, raw, guard, source, office.document(path, guard)


def offsets(parts):
    return list(accumulate(map(len, parts)))[:-1]


def inspect_xml(data):
    # No model, layout or source argument. Keep every tail in document order.
    logical = paragraphs(data)
    require(b"<?" not in data.removeprefix(b"<?xml") and b"\0" not in data, "XML subset")
    root = ET.fromstring(data)
    t = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    o = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    text, = root.iter(o+"text")
    p, = root.iter(t+"p")
    require(not root.find(o+"body").attrib and
            text.attrib in ({}, {t+"use-soft-page-breaks": "true"}) and
            list(text)[-1] is p and len(text) <= 2 and
            set(p.attrib) <= {t+"style-name"}, "body shape")
    markers = list(p)
    require(markers and markers == list(root.iter(t+"soft-page-break")), "marker placement")
    chunks = [p.text]
    for m in markers:
        require(not len(m) and not m.attrib and m.text is None, "marker content")
        chunks.append(m.tail)
    require(all(chunks) and logical == ["".join(chunks)], "empty segment")
    return logical, chunks


def exact(path, model, parts):
    stamp = disk(path, model)
    data = path.read_bytes()
    require(sha256(data).hexdigest() == stamp[1], "bytes")
    logical, chunks = inspect_xml(data)
    require(logical == model and chunks == parts and offsets(chunks) == offsets(parts),
            "saved layout")
    require(disk(path, model) == stamp, "marker audit drift")
    return stamp
