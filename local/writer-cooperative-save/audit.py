"""Independent flat XML body audit for the generated subset."""
import os
import stat
import xml.etree.ElementTree as ET
from hashlib import sha256


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def paragraphs(data):
    o = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    t = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    require(len(data) < 2000000 and b"<!" not in data, "unsupported XML")
    root = ET.fromstring(data)
    require(root.tag == o+"document" and root.get(o+"mimetype") ==
            "application/vnd.oasis.opendocument.text", "format")
    body, = root.iter(o+"body")
    text, = root.iter(o+"text")
    require(body in root and list(body) == [text], "body")
    result = []
    for el in (body, text):
        require(not (el.text or "").strip() and all(not (c.tail or "").strip() for c in el),
                "stray text")
    for p in text:
        if p.tag == t+"sequence-decls" and not result:
            require(all(c.tag == t+"sequence-decl" and not len(c) for c in p)
                    and not "".join(p.itertext()).strip(), "sequence")
            continue
        require(p.tag == t+"p", "nonparagraph")
        value = p.text or ""
        for c in p:
            require(not len(c) and c.tag in (t+"s", t+"span", t+"soft-page-break"), "inline")
            if c.tag == t+"soft-page-break":
                require(not c.attrib and not c.text, "marker")
            elif c.tag == t+"s":
                require(not c.attrib and not c.text, "space")
                value += " "
            else:
                value += c.text or ""
            value += c.tail or ""
        result.append(value)
    require(result and len(result) == len(list(root.iter(t+"p"))), "extra paragraph")
    return result


def disk(path, expected):
    def stamp(st):
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size < 2000000, "file")
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
    before = stamp(path.lstat())
    with path.open("rb") as f:
        data = f.read()
        require(stamp(os.fstat(f.fileno())) == before == stamp(path.lstat()), "unstable file")
    require(paragraphs(data) == expected, "XML paragraphs")
    return before, sha256(data).hexdigest()


class Grant:
    """Local one-shot approval. Object identity binds the complete launch bundle."""
    def __init__(self, target, op, state):
        require(op in ("edit", "save"), "operation")
        self.target, self.op, self.state = target, op, state
        self.spent = False

    def consume(self, recipient, op, observe):
        require(not self.spent, "spent")
        self.spent = True
        require(recipient is self.target, "wrong recipient")
        require(op == self.op, "wrong operation")
        current = observe()
        require(current[:-1] == self.state[:-1], "live drift")
        require(current[-1] == self.state[-1], "disk changed after save grant")
        return self.target.handles[0]
