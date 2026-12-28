import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0,str(Path('engine').resolve()))
import client
import plan

def snapshot(case):
    nodes = [dict(role='textbox',name='Reference',value='Z1234'),
             dict(role='list',name='Orders')]
    for i in range(1,10):
        nodes.extend(dict(role='other',name=label) for label in
                     ('',f'{i}. ',f'Order {i}' if i<9 else 'Z1234'))
    nodes.append(dict(role='panel',name=''))
    if case=='duplicate':
        nodes.insert(0,nodes[0])
    if case=='post':
        nodes.insert(0,dict(role='textbox',name='other',value='A1234'))
    if case=='value':
        nodes[0]['value']='other'
    if case=='list':
        nodes[5]['name']='Order 99992'
    return json.dumps(nodes).encode()

def reply(i,status,generation,data=b'',cause=0):
    return client.Response(i,status,cause,0,generation,len(data),0,0,data)

class Stub:
    binding=2
    id=8
    def __init__(self,case):
        self.case=case
        self.proof,self.out=os.pipe()
        os.set_blocking(self.proof,False)
        self.sent=[]

    def call(self,cmd,data,budget):
        assert cmd==client.TREE and 0<budget<=5000
        self.id+=1
        if self.case=='rebind':
            self.binding+=1
        return reply(self.id,-5 if self.case=='cancel-tree' else 1,
                     3 if self.case=='old' else 5,snapshot(self.case))

    def run(self,command,budget):
        self.id+=1
        self.sent.append(struct.unpack_from('<Q',command)[0])
        assert 0<budget<=20000
        if self.case=='lost':
            raise EOFError
        if self.case!='inside':
            proof=struct.pack('<4Q',9,2,3,4)
            if self.case=='wrong':
                proof=struct.pack('<4Q',8,2,3,4)
            os.write(self.out,proof[:8] if self.case=='short' else proof)
        status={'cancel':-5,'timeout':-6,'unknown':-2,'success':1}.get(self.case,-3)
        return reply(self.id,status,4 if self.id==9 else 6,cause=-3 if status==-2 else 0)

def test(case):
    stub=Stub(case)
    row=dict(tree_bytes=[])
    try:
        result=plan.end(stub,reply(8,1,3,snapshot('')), 'Z1234','A1234',row,client)
        assert case in ('inside','short','wrong','cancel','timeout','unknown','success','twice')
        if case=='twice':
            assert result.status==-3 and stub.sent==[3,5]
            assert [p['grant'] for p in row['plans']]==[(2,8,3),(2,10,5)]
    except EOFError:
        assert case=='lost'
    except RuntimeError:
        assert case in ('cancel-tree','duplicate','post','value','list','old','rebind')
    finally:
        os.close(stub.proof)
        os.close(stub.out)
    if case!='twice':
        assert stub.sent==[3]

assert __debug__
for case in 'inside short wrong cancel timeout unknown success lost cancel-tree duplicate post value list old rebind twice'.split():
    test(case)
try:
    plan.remaining(0,20000)
    assert False
except RuntimeError:
    pass
print('PASS plan boundaries')
