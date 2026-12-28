"""Small ASCII fixture subset. Read each channel before comparing to an oracle."""
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from xml.etree import ElementTree as ET
import json

from audit import disk, require
from contract import content

plan = json.loads(Path(__file__).with_name("plan.json").read_text())
layouts = plan["layouts"]
nonce = plan["nonce"]


def generate(name):
    raw = content("long", nonce)
    size, count, tail = layouts.get(name, (12, 52, plan["controlTail"]))
    cut = raw.index(f"Section {count+1} ")
    second = tail + raw[cut:]
    split = [raw[:cut-1] if name in layouts else raw[:cut], second]
    merged = ["".join(split)]
    if name == "twins":
        split = [raw[:cut]+nonce, tail, tail]
    if name == "suffix":
        return size, split, [split[0], second[:-1]+"z"]
    return size, merged if name == "split" else split, merged if name == "merge" else split


def fixture(name, office):
    size, wanted, actual = generate(name)
    guard = "protected " + nonce
    path = Path("order-10.fodt")

    def encode(p):
        body = p.replace("  ", " <text:s/>")
        return body[:-1]+"<text:s/>" if body.endswith(" ") else body

    raw = "</text:p><text:p>".join(map(encode, actual))
    source = office.document(path, raw)
    if size != 12:
        style = f"""<office:styles
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0">
 <style:default-style style:family="paragraph">
 <style:text-properties fo:font-size="{size}pt"/></style:default-style>
 </office:styles><office:body>"""
        source = source.replace(b"<office:body>", style.encode())
    return size, wanted, actual, guard, source, office.document(path, guard)


def offsets(parts):
    return list(accumulate(map(len, parts)))[:-1]


def boundaries(model, parts, pages):
    logical, fragments = offsets(model), offsets(parts)
    require(1 <= len(model) <= 3 and 1 <= len(parts) <= 8 and
            all(0 < len(p) <= 8192 and p.isascii() for p in model+parts) and
            "".join(model) == "".join(parts) and set(logical) <= set(fragments), "coverage")
    internal = [x for x in fragments if x not in logical]
    # One flow node per paragraph per page in this plain, single-column subset.
    # A partial overlap cannot identify which paragraph starts a page.
    require(pages-1 in (len(internal), len(fragments)), "ambiguous pagination")
    return fragments if pages == len(parts) else internal


def inspect_xml(data):
    require(len(data) < 2000000 and b"<!" not in data and
            b"<?" not in data.removeprefix(b"<?xml ") and b"\0" not in data, "XML subset")
    root = ET.fromstring(data)
    t = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    o = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    require(root.tag == o+"document" and root.get(o+"mimetype") ==
            "application/vnd.oasis.opendocument.text", "format")
    body, = root.iter(o+"body")
    text, = root.iter(o+"text")
    require(body in root and not body.attrib and list(body) == [text] and
            text.attrib in ({}, {t+"use-soft-page-breaks": "true"}), "body")
    for el in (body, text):
        require(not (el.text or "").strip(" \t\r\n") and
                all(not (c.tail or "").strip(" \t\r\n") for c in el), "stray")
    logical, soft, spaces = [], [], []
    pos = 0
    for i, p in enumerate(text):
        if i == 0 and p.tag == t+"sequence-decls":
            require(not p.attrib and all(c.tag == t+"sequence-decl" and not len(c) for c in p)
                    and not "".join(p.itertext()).strip(), "sequence")
            continue
        if p.tag == t+"soft-page-break":
            require(logical and not len(p) and not p.attrib and p.text is None and
                    i+1 < len(text) and text[i+1].tag == t+"p", "between paragraphs")
            soft.append(pos)
            continue
        require(p.tag == t+"p" and set(p.attrib) <= {t+"style-name"}, "paragraph")
        value = p.text or ""
        for el in p:
            require(not len(el) and not el.attrib and el.text is None, "inline")
            if el.tag == t+"s":
                spaces.append(pos+len(value))
                value += " "
            else:
                require(el.tag == t+"soft-page-break", "unknown inline")
                soft.append(pos+len(value))
            value += el.tail or ""
        require(0 < len(value) <= 8192 and value.isascii() and value.isprintable(), "text")
        require(all(pos+j in spaces for j,ch in enumerate(value)
                    if ch == " " and (j == 0 or j == len(value)-1 or value[j-1] == " ")),
                "ambiguous whitespace")
        logical.append(value)
        pos += len(value)
    for tag, items in (("p", logical), ("s", spaces), ("soft-page-break", soft)):
        require(len(list(root.iter(t+tag))) == len(items), "foreign markers")
    require(1 <= len(logical) <= 3 and soft == sorted(set(soft)) and
            all(0 < x < pos for x in soft), "markers")
    return logical, soft, spaces


def exact(path, model, breaks):
    stamp = disk(path, model)
    data = path.read_bytes()
    require(sha256(data).hexdigest() == stamp[1], "bytes")
    logical, soft, spaces = inspect_xml(data)
    require(logical == model and soft == breaks and spaces, "XML layout")
    require(disk(path, model) == stamp, "audit drift")
    root = ET.fromstring(data)
    body, = [c for c in root if c.tag.endswith("}body")]
    doc = ET.Element(root.tag, {k:v for k,v in root.attrib.items() if k.endswith("}mimetype")})
    doc.append(body)
    return stamp, dict(body=ET.tostring(doc, encoding="unicode"), soft=soft, spaces=spaces)
