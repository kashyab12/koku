"""Run with the staged fixture path. No browser or worker is launched."""
import os
from pathlib import Path
import runpy
import struct
import sys

assert __debug__
os.chdir(sys.argv[1])
sys.path.insert(0,str(Path.cwd()))
base=runpy.run_path('test.py')
plan,client,snapshot,reply=(base[k] for k in ('plan','client','snapshot','reply'))

class Stub(base['Stub']):
    def call(self,cmd,data,budget):
        assert cmd==client.TREE and 0<budget<=5000
        self.id+=1
        case=self.case
        clock[0]+=20000000000 if case=='expired' else 1000000000
        if self.id==11:
            assert case in second
            if case=='rebound':
                self.binding+=1
            if case=='twice':
                return reply(11,-3,6)
            if case=='refuse2':
                return reply(11,-1,5)
            return reply(11,1,4 if case=='backwards' else 5,
                         snapshot('value' if case=='changed' else '') + (b' ' if case=='bytes' else b''))
        assert self.id==10
        proof=[10,2,4,4,5]
        if case.startswith('bad'):
            proof[int(case[-1])]+=1
        cert=struct.pack('<5Q',*proof)
        if case!='absent':
            os.write(self.out,cert[:32] if case=='truncated' else
                     cert+b'!' if case=='extra' else cert)
        if case=='rebind':
            self.binding+=1
        status={'refuse':-1,'unknown':-2,'timeout':-6,'cancel':-5}.get(case,-3)
        return reply(10,status,4 if case=='flat' else 5,
                     b'payload' if case=='data' else b'',cause=int(case=='cause')
                     )._replace(verified=int(case=='verified'))

second='twice refuse2 backwards changed bytes rebound ok'.split()
for case in second+'absent truncated extra rebind refuse unknown timeout cancel flat data cause verified base expired bad0 bad1 bad2 bad3 bad4'.split():
    os.environ['MODE']='base' if case=='base' else 'extra'
    stub=Stub(case)
    # Keep the initial RUN identical across cases.
    def run(command,budget):
        stub.id+=1
        assert 0<budget<=20000
        stub.sent.append(struct.unpack_from('<Q',command)[0])
        if stub.id==9:
            os.write(stub.out,struct.pack('<4Q',9,2,3,4))
            return reply(9,-3,4)
        assert stub.id==12 and case=='ok'
        return reply(12,-2,5,cause=-2)
    stub.run=run
    row=dict(tree_bytes=[])
    clock=[0]
    plan.monotonic_ns=lambda:clock[0]
    try:
        receipt=plan.end(stub,reply(8,1,3,snapshot('')), 'Z1234','A1234',row,client)
        assert case=='ok' and receipt.status==-2 and row['plans'][1]['budget']==18000
    except RuntimeError:
        assert case!='ok'
    finally:
        os.close(stub.proof)
        os.close(stub.out)
    if case in second or case=='expired':
        assert row['drift']==[10,2,4,4,5]
    else:
        assert 'drift' not in row
    assert stub.sent==([3,5] if case=='ok' else [3]),case
    assert len(row['reads'])==(2 if case in second else 1),case
    print('PASS',case)
