"""Offline only. Map serial and probe slots to the shared Mako pixel checker."""
from stage_case import plans, here
import audit, check, json, re
from check import KEYS, require

root = here/'results'
def schedule(g):
    return [('mako',p.split(':')[1]) for p in plans[g]]
check.schedule=schedule
original = check.check_guest
def check_guest(g, rows, trace, pixels):
    # The old checker keys headers on driver, shared by both arms.
    headers = re.findall(r'^OBS fresh (\w+:\d+) workflow$', trace, re.M)
    require(headers == plans[g], 'wrong slot')
    original(g, rows, re.sub(r'^OBS fresh (serial|probe):', 'OBS fresh mako:', trace, flags=re.M), pixels)
check.check_guest = check_guest
rows=iter(check.load(root))
for g, plan in enumerate(plans):
    blocks=(root/f'{g}.txt').read_text().split('OBS fresh ')[1:]
    for slot,block in zip(plan,blocks,strict=True):
        arm,seed=slot.split(':')
        require(block.startswith(slot+' workflow\n'),'arm mismatch')
        row=next(rows)
        info=audit.join({'audits':[]}|row,block)
        attempts=[k for k,_ in row['steps_us'] if k in KEYS]
        require(attempts==KEYS[:len(attempts)] and info['down']==attempts[:len(info['down'])],'unexpected input')
        probes=re.findall(r'^OBS preflight (\w+) (\d+) (-?\d+) (\d+)$',block,re.M)
        require(arm=='probe' or not probes,'serial changed')
        checks=re.findall(r'^OBS scope (\w+) (True|False) (.+)$',block,re.M)
        pinned={k:p for k,again,p in checks if again=='False'}
        require(all(pinned.get(k)==p for k,_,p in checks),'changed scope')
        approved=re.findall(r'^OBS approved (\w+) (\d+)$',block,re.M)
        discarded=re.findall(r'^OBS discarded (\w+) (\d+) (\d+) approved (True|False)$',block,re.M)
        for k in attempts:
            require(any(key==k and again=='True' for key,again,_ in checks),'missing identity')
            if arm=='probe':
                latest=[gen for key,gen in approved if key==k][-1]
                require([p for p in probes if p[0]==k][-1]==(k,latest,'1',latest),'missing preflight')
        renewed=[]
        for k,issued,status,latest in probes:
            require((k,issued) in approved,'unapproved')
            if status=='-3' and int(latest)>int(issued):
                require((k,issued,latest,'True') in discarded,'missing retirement')
                if k in info['audits']:
                    require(any(key==k and int(gen)>=int(latest) for key,gen in approved),'missing renewal')
                    renewed.append(k)
            elif status!='1' or latest!=issued:
                require(k not in attempts,'ambiguous')
        info.update(arm=arm,guest=g,attempted=attempts,stage=row.get('stage'),
                    pixels=row.get('last' if row['passed'] else 'after_failure'),
                    preflight=probes,renewed=renewed,discarded=discarded,
                    workflow_us=row.get('workflow_us'))
        print(json.dumps(info))
require(next(rows,None) is None,'extra row')
