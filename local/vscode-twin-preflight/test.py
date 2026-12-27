"""Offline tests. Use python3 -B from the pinned repository root."""
from copy import deepcopy
from pathlib import Path
import runpy
import tempfile
import unittest

from preflight import stage


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            script = stage(root,"first")
            assert "find.c" not in script and "cua.gz" not in script
            cls.g = runpy.run_path(str(root/"gate.py"))
            cls.x = (root/"platform/linux/x11.c").read_text()
            cls.d = (root/"platform/linux/driver.c").read_text()
            cls.bridge = (root/"engine/bridge.c").read_text()

    def test_terminal(self):
        self.assertEqual(self.x.count("STOP_BEFORE_KEY"),1)
        self.assertIn('int r = guard(s, gen);\n    if (r != MD_OK)\n        return r;\n    g_printerr("VS STOP_BEFORE_KEY',self.x)
        self.assertIn('if (op != MD_KEY)\n        return MD_UNSUPPORTED;',self.d)
        self.assertIn('const char *path = "/work/platform/linux/libmd_linux.so";',self.bridge)
        self.assertNotIn("emit(",self.x)
        self.assertNotIn("EditableText\"",self.d)

    def test_pin_lifetime(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            stage(root,"pinned")
            d = (root/"platform/linux/driver.c").read_text()
            self.assertIn("source_owner = g_strdup(s->owner);",d)
            self.assertNotIn("source_owner = g_strdup(owner);",d)
            self.assertIn('return denied("pin-proxy", MD_REFUSED);',d)
            self.assertIn('return denied("pin-missing", MD_REFUSED);',d)
            self.assertIn('if (!source_path && !save)',d)

    def test_twin(self):
        a,b = b"page\nA",b"page\nB"
        start = self.g["twins"](a,b,False,0)
        for dirty in (False,True):
            for side in (0,1):
                self.assertEqual(self.g["document_pin"](start,self.g["twins"](a,b,dirty,side),a,b,dirty),side==0)

    def test_fail_closed(self):
        a,b = b"page\nA",b"page\nB"
        start = self.g["twins"](a,b,False,0)
        good = self.g["twins"](a,b,True,0)
        for key,value in dict(active=1,selected=1,count=3,groups=2,focused=False,events=[]).items():
            self.assertFalse(self.g["document_pin"](start,{**good,key:value},a,b,True))
        for side in (0,1):
            for key,value in dict(pinned=False,version=3,hash="bad",dirty=False,active=bool(side)).items():
                bad = deepcopy(good)
                bad["buffers"][side][key] = value
                self.assertFalse(self.g["document_pin"](start,bad,a,b,True))
        self.assertFalse(self.g["document_pin"](None,good,a,b,True))
        self.assertFalse(self.g["document_pin"](start,None,a,b,True))


if __name__ == "__main__":
    unittest.main()
