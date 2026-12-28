"""Private overlay after transfer boundary staging. One fresh staging per cohort."""
import sys
from pathlib import Path
here=Path(__file__).resolve().parent
out=Path(sys.argv[1])
assert __debug__ and (out/'proof.c').exists()
def patch(name,old,new):
    p=out/name
    body=p.read_text()
    assert body.count(old)==1,old
    p.write_text(body.replace(old,new))

trials='local/chromium-matrix/trials.sh'
slots=[line.split() for line in (here/'slots.txt').read_text().splitlines()]
body=(out/trials).read_text()
pairs=' '.join(f'{a}:{s}' for s,a,c in slots)
patch(trials,body[body.index('for pair'):body.index('    for app')],f'''for pair in {pairs}; do
    export SYNTHETIC=1 MODE=${{pair%:*}} ARM=cold
    case "$pair" in
'''+''.join(f'        {a}:{s}) export CHANGE={c};;\n' for s,a,c in slots)+'''        *) exit 2;;
    esac
''')
patch(trials,'sh "${pair%:*}"','sh cold')
patch(trials,'"$HOME"/boundary.png;', '"$HOME"/boundary.png "$HOME"/between.png;')
bridge='engine/bridge.c'
worker='engine/worker.cpp'
driver='platform/linux/driver.c'
patch(worker,'int fixture_end(void);','''int fixture_end(void);
void fixture_tree(uint32_t, uint64_t, uint64_t);''')
patch(worker,'        return generation == b.latest ? result : MD_STALE;', '''        if (command == Command::tree && result == MD_OK)
            fixture_tree(b.id, generation, b.latest);
        return generation == b.latest ? result : MD_STALE;''')
patch(bridge,'static int entered;',r'''static int entered;
static uint8_t original[1048576];
static uint32_t original_size, original_id, original_binding, renewal_id;
static uint64_t original_gen, floor_gen, drift_from;
extern int fixture_pinned(md_session *);
extern void fixture_shift(md_session *);
void fixture_tree(uint32_t binding, uint64_t start, uint64_t end) {
    if (!renewal_id && start == end && used <= sizeof original) {
        memcpy(original, output, used);
        original_size = used;
        original_id = active;
        original_binding = binding;
        original_gen = start;
    }
    if (renewal_id && active == renewal_id && binding == original_binding &&
        start >= floor_gen && end > start && used == original_size &&
        !memcmp(original, output, used) && fixture_pinned(session))
        drift_from = start;
}''')
patch(bridge,'    }\n    discarded_binding = 0;',r'''        if (active == original_id + 1 && original_binding == discarded_binding &&
            original_gen == discarded_generation && original_size && !renewal_id) {
            renewal_id = active + 1;
            floor_gen = generation;
        }
    }
    if (drift_from && active == renewal_id && !entered && !cancelled && !revoked &&
        status == MD_STALE && !cause && !verified && generation > drift_from) {
        const uint64_t cert[] = {active, original_binding, floor_gen, drift_from, generation};
        if (write(atoi(getenv("PROOF_FD")), cert, sizeof cert) != sizeof cert) _Exit(1);
    }
    drift_from = 0;
    discarded_binding = 0;''')
patch(bridge,'if (r == MD_OK && (used < 2', '''if (r == MD_OK && active == renewal_id) fixture_shift(session);
    if (r == MD_OK && (used < 2''')
patch(driver,'static int resolve(md_session *s, Query *q) {',r'''// A successful full scan already checked sample uniqueness and eligibility.
int fixture_pinned(md_session *s) {
    return !finished_end && !s->graph && field_pin && list_pin && !s->lost &&
           target_pin == s->x && !g_strcmp0(owner_pin,s->owner) &&
           !g_strcmp0(window_pin,s->window) && x_validate(s,TRUE) == MD_OK;
}
void fixture_shift(md_session *s) {
    const char *change = g_getenv("CHANGE");
    if (change && g_str_has_prefix(change,"late")) {
        ++s->generation;
        fprintf(stderr,"FORCED_DRIFT\n");
    }
}
static int resolve(md_session *s, Query *q) {''')
patch('plan.py','        tree = worker.call(client.TREE,client.words(1048576),budget=remaining(deadline,5000))'+"""
        row['renewed'] = list(tree[:5])
        row['tree_bytes'].append(len(tree.data))""", (here/'read.inc').read_text().rstrip())
tasks='local/desktop-matrix/tasks.py'
patch(tasks,"        def interrupt():\n            controller.barrier(channel,b'1')", """        def interrupt(between=False):
            if between:
                controller.barrier(channel,b'3')
                row['between'] = True
                return
            controller.barrier(channel,b'1')""")
patch(tasks,"    row['case'] =", """    row['mode'] = os.environ['MODE']
    row['forced'] = log.count(b'FORCED_DRIFT')
    row['case'] =""")
patch(tasks,"    for i in range(2):\n        path", "    for i in range(3):\n        path")
patch('controller.py','    }[case]',"    }[case.removeprefix('late')]")
patch('controller.py',"""    for index,expression in enumerate([script,'window.transferSnapshot()']):
        if index and sock.recv(1)!=b'2':
            return""","""    first = script.replace(change,'') if case.startswith('late') else script
    for index in (0,2,1):
        expression = first
        if index:
            step = sock.recv(1)
            if step==b'2':
                index = 1
                expression = 'window.transferSnapshot()'
            elif step==b'3' and index==2:
                expression = script
            else:
                return""")
patch('controller.py',"        sock.sendall(b'.')","""        if index==2:
            subprocess.run(['scrot',str(home/'between.png')],check=True)
        sock.sendall(b'.')
        if index==1:
            return""")
