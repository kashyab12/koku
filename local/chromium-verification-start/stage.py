"""From dd7e911 driver root, stage only the private generated order fixture."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
boot = int(sys.argv[2])
assert __debug__ and boot in (1,2)
subprocess.run([sys.executable,'-B','local/chromium-renewal-workflow/stage.py',out,str(boot)],check=True)

def patch(name,old,new):
    p=out/name
    body=p.read_text()
    assert body.count(old)==1,old
    p.write_text(body.replace(old,new))

matrix='local/chromium-matrix/'
slots=(here/'slots.txt').read_text().splitlines()[boot-1]
trials=matrix+'trials.sh'
patch(trials,(out/trials).read_text().splitlines()[5],f'for pair in {slots}; do')
patch('local/app-holdout/holdout.py','Worker("./out/worker",','Worker("./"+os.environ["MODE"]+"/worker",')
patch('local/desktop-matrix/tasks.py','    row["details"] =',r'''    row["wake"] = re.findall(r'VERIFY_START (.+)', log.decode(errors="replace"))
    row["details"] =''')
worker='engine/event.cpp'
(out/worker).write_bytes((out/'engine/worker.cpp').read_bytes())
patch(worker,'uint64_t after, Budget budget) {','uint64_t after, Budget budget, int reserve = 0) {')
patch(worker,'static_cast<uint32_t>(left);','static_cast<uint32_t>(left > reserve ? left - reserve : 0);')
patch(worker,'uint32_t slot, Budget budget) {\n    const auto first = observe(b, 0, budget);',r'''uint32_t slot, Budget budget, bool end) {
    int32_t first;
    if (end && b.latest < UINT64_MAX - 1) {
        // X11 accounts for the dispatch itself. Observe the next change
        // even if queued before this call. Leave one native begin_read
        // budget for the original probe, including its invalidation path.
        const auto floor = b.latest + 1;
        first = observe(b, floor, budget, 5000);
        std::fprintf(stderr, "VERIFY_START %llu %d %llu\n",
                     (unsigned long long)floor, first, (unsigned long long)b.latest);
        if (first == MD_TIMEOUT) first = observe(b, 0, budget);
    } else {
        first = observe(b, 0, budget);
    }''')
patch(worker,'verify(b, s.post(), budget)', 'verify(b, s.post(), budget, count == 1 && s.op == MD_KEY && fixture_end())')
patch(matrix+'session.sh','CC=gcc CXX=g++ sh engine/build.sh /work/out >&2', '''CC=gcc CXX=g++ sh engine/build.sh /work/base >&2
cp engine/event.cpp engine/worker.cpp
CC=gcc CXX=g++ sh engine/build.sh /work/event >&2
g++ -std=c++20 -O2 -Wall -Wextra -Werror -ffunction-sections -Wl,--gc-sections controls.cpp -o controls
sha256sum base/worker event/worker >&2''')
(out/'controls.cpp').write_bytes((here/'controls.cpp').read_bytes())
patch(matrix+'init.sh','sh local/chromium-matrix/trials.sh', '''setpriv --reuid=nobody --regid=nogroup --clear-groups ./controls
sh local/chromium-matrix/trials.sh''')
(out/'engine/test.inc').write_text((out/worker).read_text().split('int32_t execute(')[0]+'}')
