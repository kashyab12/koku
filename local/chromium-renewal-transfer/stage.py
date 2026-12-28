"""Apply only to fresh staged chromium-end-renewal candidate."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
assert __debug__ and (out/'proof.c').exists() and not (out/'controller.py').exists()

def patch(file, old, new):
    p = out/file
    body = p.read_text()
    assert body.count(old)==1,old
    p.write_text(body.replace(old,new))

x = 'platform/linux/x11.c'
patch(x,'#include "internal.h"','#include "internal.h"\n#include <stdio.h>')
patch(x,'''    extern void mark_emit(void);
    mark_emit();
    return checked(x, xcb_send_event_checked(x->c, FALSE, x->id, 0, (const char *)&event));''',
      r'''    fprintf(stderr,"STOP_INPUT %u %u\n",event.response_type,event.detail);
    return FALSE;''')
assert 'xcb_send_event' not in (out/x).read_text()
session = 'local/chromium-matrix/session.sh'
patch(session,'dpkg-query',"""nm -D out/worker > /tmp/symbols
if grep -E 'xcb_send_event|XTestFake|XSendEvent' /tmp/symbols; then exit 1; fi
echo 'PASS disabled input backend' >&2
dpkg-query""")
trials='local/chromium-matrix/trials.sh'
boundary = sys.argv[2:]==['boundary']
assert boundary or not sys.argv[2:]
slots=(here/('boundary-slots.txt' if boundary else 'slots.txt')).read_text().splitlines()
pairs=' '.join('cold:'+line.split()[0] for line in slots)
s=(out/trials).read_text()
patch(trials,s[s.index('for pair'):s.index('    export ARM')],f'''for pair in {pairs}; do
    export SYNTHETIC=1
    case "$pair" in
'''+''.join(f'        cold:{seed}) export CHANGE={case};;\n' for seed,case in
             (line.split() for line in slots))+'''        *) exit 2;;
    esac
''')
(out/'controller.py').write_bytes((here/'controller.py').read_bytes())
patch('witness.js','  let seq = 0;', '''  window.auditKeys = [];
  for (const t of ['keydown','keyup'])
    window.addEventListener(t,e=>window.auditKeys.push([t,e.key,e.isTrusted]),true);
  let seq = 0;''')
patch('plan.py','row, client):','row, client, interrupt=None):')
patch('plan.py','        previous = reply','''        previous = reply
        if interrupt:
            interrupt()''')
patch('plan.py',"        row['tree_bytes'].append", """        row['renewed'] = list(tree[:5])
        row['tree_bytes'].append""")
tasks='local/desktop-matrix/tasks.py'
patch(tasks,'import json','import controller\nimport json')
patch(tasks,'    proc = subprocess.Popen(cmd, stdout=log, stderr=log)', '''    global channel
    proc, channel = controller.launch(stack,cmd,log)''')
patch(tasks,'        h.receipt(measured(row,key,plan.end,driver.worker,driver.tree,value,goal,row,client))',
'''        def interrupt():
            controller.barrier(channel,b'1')
            row['barrier'] = True
        try:
            h.receipt(measured(row,key,plan.end,driver.worker,driver.tree,value,goal,row,client,interrupt))
        finally:
            if row.get('barrier'):
                controller.barrier(channel,b'2')''')
patch(tasks,'    row["guard"] = ',r'''    row['case'] = os.environ['CHANGE']
    for i in range(2):
        path = Path.home()/f'audit{i}'
        if path.exists():
            row[f'audit{i}'] = json.loads(path.read_text())
    row['stop'] = re.findall(r'STOP_INPUT (\d+ \d+)',log.decode(errors='replace'))
    row['pins'] = re.findall(r'PIN (.+)',log.decode(errors='replace'))
    row["guard"] = ''')
patch('platform/linux/driver.c','    if (!sample.field ||',r'''    fprintf(stderr,"PIN tree=%d refs=%u focused=%u eligible=%d path=%d lists=%u\n",
            tree,sample.refs,sample.focused,!!sample.field,
            field_pin && sample.field && !g_strcmp0(field_pin,sample.field),sample.lists);
    if (!sample.field ||''')
patch(tasks,'        message = str(exc)', '''        import traceback
        traceback.print_exc()
        message = str(exc)''')

if boundary:
    patch('controller.py', "        sock.sendall(b'.')", '''        if index==0:
            subprocess.run(['scrot',str(home/'boundary.png')],check=True)
        sock.sendall(b'.')''')
    patch(trials,'"$HOME"/proof.png;', '"$HOME"/proof.png "$HOME"/boundary.png;')
