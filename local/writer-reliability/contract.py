from pathlib import Path
from hashlib import sha256

PLAN = [tuple(line.split()) for line in Path(__file__).with_name("schedule").read_text().splitlines()]
ACTIONS = ["stale", "edit", "save"]
AUDITS = ["before stale", "after stale", "before edit", "after edit",
          "before save", "after save", "before close", "after reopen"]
STEPS = ["startup", "launch"] + [item for a in ACTIONS for item in
         ("observe " + a, a, "audit " + a)] + ["fixture close", "reopen"]


def content(layout, nonce):
    if layout == "note":
        return "invoice " + nonce
    if layout == "styled":
        return "Dispatch record for the south warehouse " + nonce
    if layout == "long":
        return " ".join(f"Section {i} records the number of crates arriving at the north warehouse."
                        for i in range(1, 81)) + " " + nonce
    raise ValueError(layout)


def digest(data):
    return sha256(data).hexdigest()


def documents(layout, nonce, document):
    original = content(layout, nonce)
    guard = "protected " + nonce
    path = Path("order-10.fodt")
    source = document(path, original)
    if layout == "styled":
        source = source.replace(b"<office:body>", b"""<office:automatic-styles
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0">
 <style:style style:name="Strong" style:family="text">
 <style:text-properties fo:font-weight="bold"/></style:style>
 </office:automatic-styles><office:body>""").replace(
            b"south warehouse", b'<text:span text:style-name="Strong">south warehouse</text:span>')
    return original, guard, source, document(path, guard)
