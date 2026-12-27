import unittest
from copy import deepcopy
from gate import allowed, digest


class GateTest(unittest.TestCase):
    def setUp(self):
        self.a = b"page\n"*500+b"target"
        self.b = b"page\n"*500+b"other"
        self.start = dict(active=0, selected=0, focused=True, count=2, groups=1,
                          events=[], buffers=[
            dict(pinned=True, active=True, dirty=False, version=1, hash=digest(self.a)),
            dict(pinned=True, active=False, dirty=False, version=1, hash=digest(self.b))])

    def accept(self, state, **kw):
        return allowed(state, self.a, self.b, **kw)

    def test_transitions(self):
        s = self.start
        self.assertTrue(self.accept(s))
        self.assertFalse(self.accept(s, dirty=True))
        s["events"].append(["change", 0, 2])
        s["buffers"][0].update(dirty=True, version=2, hash=digest(b"x"+self.a))
        self.assertTrue(self.accept(s, dirty=True))
        self.assertFalse(self.accept(s))
        s["events"].append(["save", 0, 2])
        s["buffers"][0]["dirty"] = False
        self.assertTrue(self.accept(s, saved=True))
        self.assertFalse(self.accept(s, dirty=True))

    def test_ambiguity(self):
        for change in (dict(count=3), dict(groups=2), dict(active=-1), dict(selected=1),
                       dict(active=1), dict(focused=False), dict(events=[["closed",0,1]])):
            self.assertFalse(self.accept(self.start | change))

    def test_replacement_and_tail(self):
        for i in range(2):
            for field, value in (("pinned",False), ("version",3), ("dirty",True),
                                 ("hash",self.start["buffers"][1-i]["hash"])):
                state = deepcopy(self.start)
                state["buffers"][i][field] = value
                self.assertFalse(self.accept(state))

    def test_missing(self):
        for bad in (None, {}, {"error":True}):
            self.assertFalse(self.accept(bad))


if __name__ == "__main__":
    unittest.main()
