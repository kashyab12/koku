"""Apply to an isolated detail staging directory only."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
assert (out/'witness.js').exists()

def patch(file, old, new):
    p = out/file
    body = p.read_text()
    assert body.count(old) == 1, old
    p.write_text(body.replace(old, new))

worker = 'engine/worker.cpp'
bridge = 'engine/bridge.c'
driver = 'platform/linux/driver.c'
tasks = 'local/desktop-matrix/tasks.py'
client = 'engine/client.py'
patch(worker, 'void finish_note(void);', '''void finish_note(void);
int fixture_end(void);
void fixture_discard(uint32_t, uint64_t);''')
marker = '        // The probes may have taken time.'
patch(worker, marker, (here/'observe.cpp').read_text()+marker)
patch(bridge, 'void mw_reply(', (here/'proof.c').read_text()+'\nvoid mw_reply(')
patch(bridge, '    // Commit a read', '''    fixture_commit(status, cause, verified, generation);
    // Commit a read''')
patch(bridge, '    return p_md_send(', '''    entered = 1;
    return p_md_send(''')
patch(client, '        rd, wr = os.pipe()', '''        self.proof, cert = os.pipe()
        os.set_blocking(self.proof, False)
        rd, wr = os.pipe()''')
patch(client, 'pass_fds=(wr,), env=dict(os.environ,', 
      'pass_fds=(wr,cert), env=dict(os.environ, PROOF_FD=str(cert),')
patch(client, '        os.close(wr)', '        os.close(cert)\n        os.close(wr)')
patch(client, '            self.proc.stdout.close()', '''            os.close(self.proof)
            self.proc.stdout.close()''')
patch(driver,'static int walk(', (here/'pin.c').read_text()+'\nstatic int walk(')
marker = '        if (q->tree && (!q->modal || dialog || inside)) {'
patch(driver,marker,'''        if (!finished_end) collect(role,name,path,web,state);
'''+marker)
patch(driver,'''    if (!g)
        return traverse(s, q);''','''    if (!g) {
        if (finished_end) return traverse(s,q);
        sample = (Sample){0};
        int result = traverse(s,q);
        if (result == MD_OK) result = check_pin(s,q->tree != NULL);
        g_free(sample.field);
        g_free(sample.list);
        return result;
    }
    if (!finished_end) return MD_REFUSED;''')
patch(driver,'    mark_phase("entry");','''    finished_end = 1;
    mark_phase("entry");''')
patch(driver,'    memcpy(out, json, *used);','''    if (!finished_end) {
        r = x_validate(s, TRUE);
        if (r != MD_OK) return r;
    }
    memcpy(out, json, *used);''')
(out/'plan.py').write_bytes((here/'plan.py').read_bytes())
patch(tasks,'        driver.generation = reply.generation','''        driver.generation = reply.generation
        driver.tree = reply''')
patch(tasks,'    # The diagnostic changes only observation order and quiet interval.\n    # No action is attempted twice, including on stale receipts.','    # End can discard one plan on dedicated worker proof only.')
patch(tasks,'    measured(row, key, send, driver, key, value if browser else None, goal)','''    if browser and key == "End":
        import plan
        h.receipt(measured(row,key,plan.end,driver.worker,driver.tree,value,goal,row,client))
    else:
        measured(row, key, send, driver, key, value if browser else None, goal)''')
# Positive controls run after all cold comparison slots. Inject a change
# through the adapter event handler, never by changing a request or receipt.
patch('local/chromium-matrix/trials.sh','cold:2649; do','''cold:2649 cold:5147 cold:6593; do
    unset SYNTHETIC
    case "$pair" in cold:5147|cold:6593) export SYNTHETIC=1;; esac''')
patch(driver, '    if (strcmp(actual, expected))\n        return MD_UNMET;', '''    static int injected;
    if (!finished_end && !injected && !strcmp(note.phase,"post") &&
        strcmp(actual,expected) && g_getenv("SYNTHETIC")) {
        injected = 1;
        g_autoptr(GVariant) params = g_variant_ref_sink(g_variant_new_string("fixture"));
        event(NULL,s->owner,"/fixture",SPI "Event.Object","Synthetic",params,s);
    }
    if (strcmp(actual, expected))
        return MD_UNMET;''')
for file in ['pin.c','proof.c','test.c','test.py']:
    (out/file).write_bytes((here/file).read_bytes())
patch('local/chromium-matrix/session.sh','cd /\n','''gcc -std=gnu11 -Wall -Wextra -Werror -O2 -Iinclude -Iplatform/linux test.c -o pin-test \\
    $(pkg-config --cflags --libs gio-2.0 atspi-2)
cd /
''')
patch('local/chromium-matrix/init.sh','sh local/chromium-matrix/trials.sh','''setpriv --reuid=nobody --regid=nogroup --clear-groups ./pin-test
setpriv --reuid=nobody --regid=nogroup --clear-groups python3 -B test.py
sh local/chromium-matrix/trials.sh''')
