"""Disposable fixture. Only the caller owns the worker."""
from time import monotonic_ns


def need(ok, why):
    if not ok:
        raise ValueError(why)


class Gate:
    def __init__(self, close):
        self.close = close
        self.terminal = False
        self.calls = []
        self.sealed = False

    def run(self, send, key, *args):
        need(not self.terminal, "terminal")
        self.calls.append(key)
        try:
            return send(*args)
        except BaseException:
            self.terminal = True
            self.close()
            self.sealed = True
            raise


def reconcile(gate, key, seed, allowed, read):
    result = dict(state="insufficient", samples=[])
    try:
        need(gate.terminal and gate.sealed and gate.calls[-1] == key, "not sealed")
        need(key in ("x", "Enter"), "key")
        start = monotonic_ns()
        for _ in range(2):
            need(allowed(), "revoked")
            sample = read()
            need(allowed(), "revoked")
            need(start <= sample.pop("started") <= monotonic_ns(), "old")
            start = monotonic_ns()
            result["samples"].append(sample)
        a, b = result["samples"]
        need(a == b, "changed")
        need(a["guard"] == "B"+seed, "decoy")
        expected = "memo" if key == "Enter" else "xA"+seed
        result["state"] = "expected" if a["text"] == expected else "conflicting"
    except Exception as e:
        result["reason"] = str(e) if type(e) is ValueError else type(e).__name__
    return result


class Observer:
    def __init__(self, api, scope, title, seed, modal):
        self.a, self.scope, self.title = api, scope, title
        self.frame = scope.frame
        self.owner = self.frame[0]
        self.page = [(self.owner, p) for p in scope.page]
        self.modal = modal
        self.removed = set()
        api.bus.signal_subscribe(self.owner, api.spi+"Cache", "RemoveAccessible",
                                 None, None, 0, self.remove)
        self.xid = self.window()
        kids = self.children(self.page[1])
        need(kids[0] == self.page[0], "page order")
        self.guard = kids[1]
        need(self.guard not in self.page and self.name(self.guard) == "Order 01"
             and self.text(self.guard) == "B"+seed, "initial guard")

    def remove(self, bus, sender, path, interface, signal, params):
        self.removed.update(params.unpack())

    def window(self):
        a = self.a
        need(a.active(self.scope.pid) == self.title, "inactive")
        return a.subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"],
                                         text=True).split()[-1]

    def prop(self, obj, iface, name):
        a = self.a
        return a.query(obj, "Get", "org.freedesktop.DBus.Properties",
                       a.GLib.Variant("(ss)", (a.spi+iface, name)))

    def name(self, obj):
        return self.prop(obj, "Accessible", "Name")

    def text(self, obj):
        a = self.a
        n = self.prop(obj, "Text", "CharacterCount")
        need(0 <= n <= 64, "length")
        value = a.query(obj, "GetText", a.spi+"Text", a.GLib.Variant("(ii)", (0, -1)))
        need(len(value) == n == self.prop(obj, "Text", "CharacterCount"), "partial")
        return value

    def children(self, obj):
        kids = self.a.query(obj, "GetChildren")
        need(len(set(kids)) == len(kids) <= 2048 and
             all(x[0] == self.owner for x in kids), "children")
        return kids

    def hits(self):
        a = self.a
        mask = sum(1 << int(getattr(a.Atspi.StateType, name))
                   for name in ("MODAL", "FOCUSED", "STALE", "DEFUNCT"))
        rule = ([mask & 0xffffffff, mask >> 32], 2, {}, 1, [0]*4, 2, [], 1, False)
        rows = a.query(self.frame, "GetMatches", a.spi+"Collection",
                       a.GLib.Variant("((aiia{ss}iaiiasib)uib)", (rule, 1, 3, True)))
        need(len(rows) == (2 if self.modal else 1)
             and all(x[0] == self.owner for x in rows), "combined rows")
        return rows

    def node(self, obj, role, parent, focused=False, modal=False):
        a = self.a
        need(obj[0] == self.owner and a.query(obj, "GetRoleName") == role, "role")
        lo, hi = a.query(obj, "GetState")
        def has(name):
            return bool((lo | hi << 32) & (1 << int(getattr(a.Atspi.StateType, name))))
        need(not has("STALE") and not has("DEFUNCT") and has("VISIBLE") and has("SHOWING")
             and has("FOCUSED") == focused and has("MODAL") == modal, "state")
        if role == "entry" or modal:
            need(has("ENABLED") and has("SENSITIVE"), "disabled")
        if role == "entry":
            need(has("EDITABLE") and not has("READ_ONLY"), "readonly")
        if parent:
            need(self.prop(obj, "Accessible", "Parent") == parent
                 and obj in self.children(parent), "edge")
        return [lo, hi]

    def read(self):
        a = self.a
        start = monotonic_ns()
        need(a.frame_for(self.scope.pid) == self.frame and self.window() == self.xid, "frame")
        hits = self.hits()
        chain = self.page
        if self.modal:
            form = self.prop(hits[1], "Accessible", "Parent")
            chain = [hits[1], form, hits[0]] + self.page[3:]
            need(set(chain[:3]).isdisjoint(self.page+[self.guard])
                 and self.name(hits[0]) == "Order review", "review")
        need(len(set(chain)) == 8 and chain[0] == hits[-1], "replacement")
        roles = (a.REVIEW if self.modal else a.PAGE) + a.ANCHOR
        states = [self.node(obj, roles[i], (chain+[None])[i+1], i == 0, self.modal and i == 2)
                  for i, obj in enumerate(chain)]
        need(self.name(chain[0]) == "Reference", "name")
        text = self.text(chain[0])
        print("OBS reading", hits, text, file=a.sys.stderr, flush=True)
        states.append(self.node(self.guard, "entry", self.page[1]))
        need(self.name(self.guard) == "Order 01" and
             self.children(self.page[1])[:2] == [self.page[0], self.guard], "guard identity")
        guard = self.text(self.guard)
        need(self.hits() == hits and a.frame_for(self.scope.pid) == self.frame
             and self.window() == self.xid, "changed")
        ctx = a.GLib.MainContext.default()
        for _ in range(1024):
            if not ctx.iteration(False):
                break
        need(not ctx.pending() and self.removed.isdisjoint(chain+[self.guard, self.page[1]]),
             "retired")
        return dict(started=start, chain=chain, states=states, hits=hits, text=text, guard=guard)
