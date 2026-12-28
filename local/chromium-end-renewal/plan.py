"""Private generated-order policy. Receipts, worker pipe and TREE only."""
import json
import os
import struct
from time import monotonic_ns

def require(ok):
    if not ok:
        raise RuntimeError("End approval denied")

def approve(tree, binding, before, after, previous=None):
    require(binding and tree.status == 1 and tree.generation > 0)
    if previous:
        require(tree.id > previous.id and tree.generation >= previous.generation)
    nodes = json.loads(tree.data)
    fields = [n for n in nodes if n['role']=='textbox']
    require([n.get('value') for n in fields if n['name']=='Reference'] == [before])
    require(sum(n.get('value')==before for n in fields)==1)
    require(not any(n.get('value')==after for n in fields))
    require(before.startswith('Z') and after=='A'+before[1:])
    require([n['name'] for n in nodes if n['role']=='list']==['Orders'])
    start = nodes.index(dict(role='list',name='Orders'))+1
    names = [label for i in range(1,10)
             for label in ('',f'{i}. ',f'Order {i}' if i<9 else before)]
    require(nodes[start:]==[dict(role='other',name=n) for n in names]+[dict(role='panel',name='')])
    return (binding, tree.id, tree.generation)

def remaining(deadline, cap):
    ms = min(cap, (deadline-monotonic_ns())//1000000)
    require(ms > 0)
    return ms

def discarded(reply, grant, proof):
    binding, tree_id, generation = grant
    return (reply.id==tree_id+1 and (reply.status,reply.cause,reply.verified)==(-3,0,0)
            and reply.generation>generation and proof==struct.pack(
                '<4Q', reply.id,binding,generation,reply.generation))

def end(worker, tree, before, after, row, client):
    binding = worker.binding
    previous = None
    deadline = monotonic_ns()+20000000000
    for index in range(2):
        require(worker.binding==binding and worker.id==tree.id)
        grant = approve(tree,binding,before,after,previous)
        pre = client.condition('focused-textbox','Reference',before)
        post = client.condition('focused-textbox','Reference',after)
        command = client.step(grant[2],6,pre,post,value='End')
        budget = remaining(deadline,20000)
        record = dict(grant=grant, budget=budget)
        row.setdefault('plans',[]).append(record)
        reply = worker.run(command,budget=budget)
        record['receipt'] = list(reply[:5])
        if index or reply.status!=-3:
            return reply
        try:
            proof = os.read(worker.proof,33)
        except BlockingIOError:
            return reply
        if not discarded(reply,grant,proof):
            return reply
        record['discarded'] = True
        previous = reply
        tree = worker.call(client.TREE,client.words(1048576),budget=remaining(deadline,5000))
        row['tree_bytes'].append(len(tree.data))
