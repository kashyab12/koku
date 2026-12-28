import json
import unittest
from io import BytesIO
from zipfile import ZipFile
from check import HERE, digest, validate, verify

ROOT = HERE/'evidence'


def load(label):
    base = ROOT/label
    return (json.loads((base/'result.json').read_text()), (base/'source.ods').read_bytes(),
            (base/'order.ods').read_bytes())


class Tests(unittest.TestCase):
    def test_batch(self):
        self.assertEqual(verify(ROOT), {('S','mako','unsupported'):4,
                                       ('S','cua','complete'):4, ('G','mako','unsupported'):2})

    def test_sealed(self):
        for line in (HERE/'declaration.sha256').read_text().splitlines():
            checksum,path = line.split()
            self.assertEqual(checksum,digest((HERE/path).read_bytes()))

    def test_tampered(self):
        for edit in [lambda r:r['checks'][1].update(focus=['A2']),
                     lambda r:r['checks'][2].update(editors=[]),
                     lambda r:r['checks'][4]['values'].__setitem__(1,'8'),
                     lambda r:r['checks'][4]['values'].__setitem__(4,'0'),
                     lambda r:r['checks'][4].update(sha=r['final']),
                     lambda r:r['checks'][-1].update(pid=r['closed']),
                     lambda r:r['sent'].append('Tab'),
                     lambda r:r['receipts'].pop()]:
            r,source,final=load('S2')
            edit(r)
            r['last']=r['checks'][-1]
            with self.assertRaises(ValueError):
                validate(r,source,final)

    def test_xml(self):
        for old,new in [(b'[.A2]+6',b'[.A2]+7'),(b'[.A1]*2',b'[.A1]*3'),
                        (b'Keep',b'Lost'),(b'office:value="14"',b'office:value="8"')]:
            r,source,final=load('S2')
            out=BytesIO()
            with ZipFile(BytesIO(final)) as z, ZipFile(out,'w') as w:
                self.assertIn(old,z.read('content.xml'))
                for name in z.namelist():
                    data=z.read(name)
                    w.writestr(name,data.replace(old,new) if name=='content.xml' else data)
            r['final']=digest(out.getvalue())
            with self.assertRaises(ValueError):
                validate(r,source,out.getvalue())

    def test_unknown(self):
        for change in [dict(sent=['7']),dict(result='complete'),dict(probe=0)]:
            r,source,final=load('S1')
            r.update(change)
            with self.assertRaises(ValueError):
                validate(r,source,final)


if __name__=='__main__':
    unittest.main()
