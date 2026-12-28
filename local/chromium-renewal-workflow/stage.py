"""Run from driver root on a new disposable directory."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
boot = int(sys.argv[2])
assert __debug__ and not out.exists() and boot in (1,2)
for fixture,args in [('end-guard',['detail']),('end-renewal',[])]:
    subprocess.run([sys.executable,'-B',f'local/chromium-{fixture}/stage.py',out,*args],check=True)

def patch(name,old,new):
    p=out/name
    body=p.read_text()
    assert body.count(old)==1,old
    p.write_text(body.replace(old,new))

trials='local/chromium-matrix/trials.sh'
slots=(here/'slots.txt').read_text().splitlines()[boot-1]
body=(out/trials).read_text()
patch(trials,body[body.index('for pair'):body.index('    for app')],f'''for pair in {slots}; do
    export MODE=${{pair%:*}} ARM=cold
    echo "SLOT $pair"
''')
patch(trials,'sh "${pair%:*}"','sh cold')
patch(trials,'        cat "$HOME/result"', '        if test -f "$HOME/result"; then cat "$HOME/result"; fi')
tasks='local/desktop-matrix/tasks.py'
patch(tasks,'            h.until(driver.quiet, "no quiet interval")\n','')
patch(tasks,'row = dict(arm=arm', 'row = dict(mode=os.environ["MODE"], arm=arm')
driver='platform/linux/driver.c'
body=(out/driver).read_text()
start=body.index('    static int injected;')
patch(driver,body[start:body.index('    if (strcmp(actual, expected))',start)],'')
bridge='engine/bridge.c'
worker='engine/worker.cpp'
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
patch(driver,'static int resolve(md_session *s, Query *q) {',r'''// A successful full scan already checked sample uniqueness and eligibility.
int fixture_pinned(md_session *s) {
    return !finished_end && !s->graph && field_pin && list_pin && !s->lost &&
           target_pin == s->x && !g_strcmp0(owner_pin,s->owner) &&
           !g_strcmp0(window_pin,s->window) && x_validate(s,TRUE) == MD_OK;
}
static int resolve(md_session *s, Query *q) {''')
patch('plan.py','        tree = worker.call(client.TREE,client.words(1048576),budget=remaining(deadline,5000))'+"""
        row['tree_bytes'].append(len(tree.data))""", Path('local/chromium-renewal-read/read.inc').read_text().split('            if interrupt:')[0].rstrip())
