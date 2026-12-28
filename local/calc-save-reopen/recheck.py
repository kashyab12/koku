"""Run only the C++ evidence checks. No office process or input."""
from pathlib import Path
import subprocess
import sys

lines = Path(sys.argv[2]).read_text().splitlines()
phases = []
for i,line in enumerate(lines):
    if not line.startswith('GATE '):
        continue
    _,phase,doc,reason = line.split()
    phases.append((phase,reason))
    p = subprocess.run([sys.argv[1],phase,doc],text=True,capture_output=True,
                       input='\n'.join(lines[i+1:i+4])+'\n')
    if (p.returncode!=int(reason!='pass') or p.stdout+p.stderr!=lines[i+4]+'\n'
        or (reason!='pass' and p.stderr!='refused '+reason+'\n')):
        raise ValueError(line)
    print(line,p.stdout.strip() or p.stderr.strip())
if phases != [('idle','pass'),('pending','pass'),('commit','editor'),('commit','pass'),
              ('commit','model'),('commit','model'),('away','pass'),('commit','selection'),
              ('commit','pass'),('stored','pass'),('stored','disk'),('reopen','pass')]:
    raise ValueError('incomplete sequence')
if ([s.split()[1] for s in lines if s.startswith('REFUSED ')]!=
    ['sibling','url','handles','inode','xid'] or
    sum(s.startswith('STORE begin ') for s in lines)!=1 or lines.count('STORE returned')!=1
    or sum(s.startswith('EXIT ') for s in lines)!=2 or lines.count('PASS')!=1):
    raise ValueError('incomplete log')
