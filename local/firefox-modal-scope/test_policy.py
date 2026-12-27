"""Silent substitutions at each independent fixture approval."""
import approve as a

a.root = "/org/a11y/atspi/accessible/root"
base = a.root[:-4]
frame = (":1.2", base + "1")
page = ["2", "3", "6", "8", "11", "12", "13", "1"]
dialog = ["43", "44", "42", *page[3:]]
returned = ["47", "48", "51", *page[3:]]
a.frame_for = lambda pid: frame
a.GLib = type("Stub", (), {"Variant": lambda *args: None})
a.acc = "Accessible"
a.query = lambda *args: "Order review"
scope = a.Scope(1)


def check(key, ids, modal=False, reject=False, extra=False):
    roles = (a.REVIEW if modal else a.PAGE) + a.ANCHOR
    hits = ([ids[2]] if modal else []) + [ids[0]] + (["60"] if extra else [])
    a.snapshot = lambda f: ((f[0], base + ids[0]), list(zip(ids, roles)), hits)
    try:
        scope.check(key)
    except AssertionError:
        if reject:
            return
        raise
    assert not reject


check("End", page)
check("x", ["61", *page[1:]], reject=True)
check("x", page)
check("Enter", page)
check("opened", [*dialog[:3], "62", *dialog[4:]], True, True)
check("opened", [*dialog[:4], "63", *dialog[5:]], True, True)
check("opened", dialog, True, True, True)
check("opened", dialog, True)
check("y", ["64", *dialog[1:]], True, True)
check("y", [*dialog[:2], "65", *dialog[3:]], True, True)
check("y", dialog, True)
check("Escape", dialog, True)
check("returned", page, reject=True)
check("returned", returned)
print("independent fixture approval passed")
