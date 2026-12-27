import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock
from observe import Gate, Observer, reconcile

assert __debug__
PAGE = ["entry","section","form"]
REVIEW = ["entry","form","dialog"]
ANCHOR = ["document web","internal frame","scroll pane","panel","frame"]
flags = NS(**dict(zip("MODAL FOCUSED STALE DEFUNCT VISIBLE SHOWING ENABLED SENSITIVE EDITABLE READ_ONLY".split(), range(10))))


class Fixture(Observer):
    def __init__(self, modal, fault):
        self.modal, self.fault = modal, fault
        self.owner, self.removed = "app", set()
        self.page = [(self.owner, str(i)) for i in range(8)]
        self.guard = (self.owner,"guard")
        self.frame = self.page[-1]
        self.scope = NS(pid=1)
        self.xid = "1"
        self.chain = ([(self.owner, k) for k in "abc"] + self.page[3:]) if modal else self.page
        self.roles = dict(zip(self.chain, (REVIEW if modal else PAGE)+ANCHOR))
        self.roles[self.guard] = "entry"
        self.parents = dict(zip(self.chain,self.chain[1:]))
        self.parents[self.page[0]] = self.page[1]
        self.parents[self.guard] = self.page[1]
        self.a = NS(sys=sys, PAGE=PAGE, REVIEW=REVIEW, ANCHOR=ANCHOR,
                    Atspi=NS(StateType=flags), spi="", query=self.query,
                    frame_for=lambda pid:self.frame, GLib=NS(Variant=lambda *a: a,
                    MainContext=NS(default=lambda:NS(iteration=lambda _:False,pending=lambda:False))))
        if fault == "retired":
            self.removed.add(self.frame)
        if fault == "document":
            self.parents[self.chain[2]] = ("app","foreign")

    def window(self):
        return "2" if self.fault == "window" else "1"

    def prop(self, obj, iface, name):
        if name == "Parent":
            return self.parents[obj]
        if name == "Name":
            if obj == self.guard:
                return "Order 01"
            if obj == self.chain[0]:
                return "Reference"
            return "foreign" if self.fault == "dialog" else "Order review"
        assert name == "CharacterCount"
        return len(self.query(obj,"GetText")) + int(self.fault == "partial")

    def query(self, obj, method, *args):
        if method == "GetMatches":
            rows = [self.chain[2],self.chain[0]] if self.modal else [self.chain[0]]
            if self.fault in ("extra","competing","duplicate"):
                rows.append(rows[0] if self.fault == "duplicate" else ("app","other"))
            if self.fault == "owner":
                rows[-1] = ("foreign","0")
            if self.fault == "replace":
                rows[-1] = ("app","replacement")
            return rows
        if method == "GetState":
            bits = sum(1<<n for n in range(4,9))
            bits |= int(obj == self.chain[0]) << flags.FOCUSED
            bits |= int(self.modal and obj == self.chain[2]) << flags.MODAL
            if self.fault == "stale":
                bits |= 1<<flags.STALE
            return [bits,0]
        if method == "GetRoleName":
            return self.roles[obj]
        if method == "GetChildren":
            return [k for k,v in self.parents.items() if v == obj]
        assert method == "GetText"
        if obj == self.guard:
            return "B9999" if self.fault == "decoy" else "B1234"
        return "other" if self.fault == "wrong" else "memo" if self.modal else "xA1234"


def test(modal, fault):
    key = "Enter" if modal else "x"
    close = Mock()
    gate = Gate(close)
    send = Mock(side_effect=RuntimeError("unknown"))
    try:
        gate.run(send,key)
    except RuntimeError:
        pass
    fixture = Fixture(modal,fault)
    def read():
        if fault == "error":
            raise OSError()
        result = fixture.read()
        if fault == "old":
            result["started"] = 0
        if fault == "change":
            fixture.fault = "wrong"
        return result
    reader = Mock(side_effect=read)
    permit = Mock(side_effect=[fault!="denied",fault!="revoke",True,fault!="late"])
    state = reconcile(gate,key,"1234",permit,reader)["state"]
    assert state == {"ok":"expected","wrong":"conflicting"}.get(fault,"insufficient"), fault
    if fault == "denied":
        reader.assert_not_called()
    for next_key in (key, "y", "Escape"):
        try:
            gate.run(send,next_key)
        except ValueError:
            pass
    close.assert_called_once()
    send.assert_called_once()
    print(key,fault,state,"further sends",send.call_count-1)


for modal in (False,True):
    for fault in ("ok wrong denied revoke late extra duplicate owner document window retired stale "
                  "partial old error change decoy").split() + (["dialog","competing"] if modal else ["replace"]):
        test(modal,fault)

# No evidence without terminal input closure or a matching action.
for mode in ("active","close error","other key"):
    close = Mock(side_effect=OSError() if mode == "close error" else None)
    gate = Gate(close)
    send = Mock(side_effect=RuntimeError("unknown"))
    if mode != "active":
        try:
            gate.run(send,"Enter")
        except (OSError, RuntimeError):
            pass
        try:
            gate.run(send,"x")
        except ValueError:
            pass
        send.assert_called_once()
    reader = Mock()
    result = reconcile(gate,"x" if mode == "other key" else "Enter","1234",lambda:True,reader)
    assert result["state"] == "insufficient"
    reader.assert_not_called()
    print(mode,result["reason"])
