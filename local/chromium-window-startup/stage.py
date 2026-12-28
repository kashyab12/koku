from pathlib import Path
import runpy,sys,hashlib
here=Path(__file__).resolve().parent
out=Path(sys.argv[1])
boot=int(sys.argv[2])
line=(here/'slots.txt').read_text().splitlines()[boot-1]
orig=Path('local/chromium-three-way')
runpy.run_path(str(orig/'stage.py'))['stage'](out,boot)
for item in (orig/f'results/boot{boot}/stage.txt').read_text().splitlines():
    sha,_,name=item.split()
    assert hashlib.sha256((out/name).read_bytes()).hexdigest()==sha

def patch(p,a,b):
    data=p.read_text()
    assert data.count(a)==1,a
    p.write_text(data.replace(a,b))

(out/'probe.cpp').write_bytes((here/'probe.cpp').read_bytes())
folder=out/'local/chromium-matrix'
patch(folder/'session.sh','cd /\n','g++ -std=c++20 -O2 -Wall -Wextra -Werror -fPIC -shared probe.cpp -o probe.so\ncd /\n')
t=folder/'trials.sh'
patch(t,t.read_text().splitlines()[5],f'for pair in {line}; do')
patch(t,'        if test -f "$HOME/result";', '''        if test -f "$HOME/probe"; then cat "$HOME/probe"; fi
        if test -f "$HOME/log"; then
            grep -E 'ERROR:|FATAL:|WARNING:|signal [0-9]|crash|Out of memory' "$HOME/log" | cut -c1-300 | head -60 | sed 's/^/BROWSER /'
        fi
        if test -f "$HOME/result";''')
for runner in ['desktop-matrix','cua']:
    p=out/f'local/{runner}/tasks.py'
    patch(p,'def active(pid):','''import ctypes
startup_probe=ctypes.CDLL("./probe.so").sample
startup_probe.restype=None
startup_probe.argtypes=[ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p]

def active(pid):''')
    patch(p,'or win == "0x0":','or win == "0x0":\n        startup_probe(b"window",pid,win.encode())')
    patch(p,'    if re.search(rf"PID','    startup_probe(b"window",pid,(win+" "+result).encode())\n    if re.search(rf"PID')
    patch(p,'    stack.callback(close_app, proc)','''    stack.callback(close_app, proc)
    startup_probe(b"spawn",proc.pid,b"")''')
    patch(p,'        require(proc.poll() is None, "app exited")','''        status=proc.poll()
        if status is not None:
            startup_probe(b"exit",proc.pid,str(status).encode())
        require(status is None, "app exited")''')
    patch(p,'    return proc.pid, web.observe(ready, 120, "window unavailable")','''    try:
        title=web.observe(ready, 120, "window unavailable")
    except Exception as err:
        startup_probe(b"launch_failed",proc.pid,str(err).encode())
        raise
    startup_probe(b"ready",proc.pid,title.encode())
    return proc.pid,title''')
    patch(p,'        driver = measured(row, "startup", h.Driver, stack, row, log)','''        startup_probe(b"startup",os.getpid(),b"")
        driver = measured(row, "startup", h.Driver, stack, row, log)
        startup_probe(b"driver",os.getpid(),b"")''')
    patch(p,'        message = str(exc)','''        message = str(exc)
        startup_probe(b"failed",os.getpid(),(row.get("stage","?")+" "+message[:200]).encode())''')
    compile(p.read_text(),str(p),'exec')
for p in sorted(out.rglob('*')):
    if p.is_file():
        print(hashlib.sha256(p.read_bytes()).hexdigest(),'final',p.relative_to(out))
