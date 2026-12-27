"""Check property and child source linkage in the last diagnostic."""
from pathlib import Path
import sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from membership import mark, sets, describe

def evidence(lines):
    links = []
    props = {}
    events = [l.split()[2:] for l in lines if l.startswith("OBS E ")]
    guards = [l for l in lines if l.startswith("OBS G ")]
    end, = [l for l in lines if l.startswith("OBS MEnd ")]
    n = int(end.split()[2])
    for line in lines:
        if line.startswith("OBS L "):
            _, _, seq, child, parent = line.split()
            parent = mark(parent)
            seq, child = int(seq), int(child)
            assert 0 < seq <= len(guards) and 0 < child <= n and 0 < parent.id <= n
            links.append((seq, child, parent))
        if line.startswith("OBS P "):
            _, _, index, source = line.split()
            source = mark(source)
            i = int(index)
            assert 0 < i <= len(events) and i not in props and 0 < source.id <= n
            assert events[i-1][3] == "PropertyChange"
            assert events[i-1][4] == "".join(str(source.bits >> k & 1) for k in (4,5,6))
            props[i] = source
    assert len(links) <= 16384 and len(props) == sum(e[3]=="PropertyChange" for e in events)
    print("links",len(links),"properties",len(props))
    pairs = sets(lines)
    for g in guards:
        seq, key, phase, ordinal, entry, exit, status, site, depth, reason = g.split()[2:]
        if phase == "wait" or int(status) >= 0:
            continue
        print("G",seq,reason)
        ids = {m.id for rows in pairs.get(int(seq),{}).values() for m in rows}
        for i, source in props.items():
            if source.id in ids or events[i-1][0] == seq:
                print("P",i,"G",events[i-1][0],describe(source))
        for child in sorted(ids):
            history = [(j,parent) for j,k,parent in links if j<=int(seq) and k==child]
            print("row",child,"observed parent IDs",sorted({m.id for j,m in history}))
            for j, parent in history:
                if j==int(seq):
                    print("L",j,child,describe(parent))
    return pairs, links, props

assert __debug__
fake = (here/"tests.txt").read_text().split("deterministic trace 59 17\n")[1].split("OBS overflow")[0]
print("synthetic")
pairs, links, props = evidence(fake.splitlines())
dialog, field = pairs[61]["A"]
assert any(j==61 and k==field.id and parent.id==dialog.id for j,k,parent in links)
assert props[11].id == field.id
assert not any(j==27 and k==pairs[27]["A"][0].id for j,k,parent in links)
for block in (here/"results/trace").read_text().split("OBS fresh ")[1:]:
    print(block.splitlines()[0])
    evidence(block.splitlines())
