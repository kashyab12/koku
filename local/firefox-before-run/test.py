"""From the staged fixture root. Inject worker replies only. No real input."""
from pathlib import Path
from types import SimpleNamespace as NS
from textwrap import dedent
import os, sys, tempfile, struct
sys.path.insert(0, 'engine')
import client
if not __debug__: raise SystemExit(2)
code = Path('local/desktop-matrix/candidate.py').read_text()
exec(code[code.index('def send('):code.index('def act(')])
exec(code[code.index('def fresh('):code.index('def browser_task(')])
exec(dedent(code[code.index('        PAGE = ['):code.index('    row = dict(arm=')]))
root = '/org/a11y/atspi/accessible/root'
base = root[:-4]
frame = (':1.2', base+'1')
frame_for = lambda pid: frame
ids = ['2','3','6','8','11','12','13','1']
measured = lambda row, k, fn, *args: fn(*args)
def require(ok, msg):
    if not ok: raise RuntimeError(msg)

def trial(label, replies, error=None, replace=None, run='ok', serial=False):
    global focused, snapshot, read, h, monotonic_ns, fresh
    scope = Scope(1)
    current = ids.copy()
    hits = ['2']
    def snapshot(f):
        return (f[0], base+current[0]), list(zip(current,PAGE+ANCHOR)), hits
    scope.check('End')
    scope.check('x')
    events = []
    path = Path.home()/'decision'
    now = 0
    monotonic_ns = lambda: now
    def focused(f):
        assert not path.exists()
        events.append('approve')
        return [(f[0], base+item) for item in hits]
    def read(row, d, *_):
        assert not path.exists()
        events.append('read')
        d.generation += 1
        row['tree_match'].append(True)
    def wait():
        if path.exists():
            assert path.read_text().split() == ['x', str(d.generation), frame[0], '-', *[base+i for i in ids]]
        return NS(status=1,generation=d.generation)
    outcomes = iter(replies)
    def call(command, condition, budget):
        nonlocal now
        assert command == client.PROBE and condition == client.condition('focused-textbox','Reference','A7253')
        assert 0 < budget <= 5000 and path.exists()
        events.append('probe')
        status, delta = next(outcomes)
        now += (20000 if label=='deadline' else 100)*10**6
        if replace == 8: hits.append('99')
        elif replace is not None: current[replace]='99'
        return NS(status=status,generation=d.generation+delta)
    def dispatch(step,budget):
        assert path.exists() and path.read_text().split()[1] == str(d.generation)
        assert struct.unpack_from('<Q',step)[0] == d.generation
        assert budget == 20000 - now//10**6
        events.append('RUN')
        return run
    def receipt(result):
        if result != 'ok': raise RuntimeError(result)
    h = NS(receipt=receipt)
    d = NS(generation=4, worker=NS(wait=wait,call=call,run=dispatch))
    if serial:
        src = Path('local/desktop-matrix/tasks.py').read_text()
        exec(src[src.index("def send("):src.index("def act(")], globals())
        exec(src[src.index('def fresh('):src.index('def browser_task(')], globals())
    try:
        fresh({'tree_match':[]}, d, 'x','A7253','xA7253',lambda: events.append('audit'),scope)
    except RuntimeError as e:
        assert str(e) == error, e
    except AssertionError:
        if replace is None: raise
        assert events[-1] == 'audit'
    else:
        assert error is None and replace is None
    assert not path.exists() and scope.index==2 and events.count('RUN')<=1
    print(label,*events)
    return events

with tempfile.TemporaryDirectory() as home:
    os.environ['HOME']=home
    cycle=['read','audit','approve','probe']
    stale=(-3,1)
    ok=(1,0)
    assert trial('bracket change',[stale,ok]) == cycle*2+['RUN']
    assert trial('last round changes',[stale]*3,'TREE stale') == cycle*3
    for label,reply in [('native stale during probe',(-3,0)),('unmet',(0,0)),('cancel',(-5,0)),
                        ('revoke',(-1,1)),('unknown',(-2,0)),('mismatched success',(1,1)),
                        ('regression',(-3,-1)),('timeout',(-6,0))]:
        assert trial(label,[reply],'preflight refused') == cycle
    for i in range(9):
        assert trial('duplicate' if i==8 else f'replacement {i}',[stale],replace=i)==cycle+cycle[:2]
    assert trial('deadline',[ok],'preflight timeout')==cycle
    for result in ['unknown','cancel','stale']:
        assert trial('RUN '+result,[stale,ok],result,run=result)==cycle*2+['RUN']
    assert trial('serial first probe stale',[],'stale',run='stale',serial=True)==cycle[:3]+['RUN']
