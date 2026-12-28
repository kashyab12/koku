"""Run from the pinned driver root. Modify only freshly staged files."""
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
base = Path("local/chromium-dialog-reliability")
subprocess.run([sys.executable, "-B", base/"stage.py", out, "trace"], check=True)
matrix = Path("local/chromium-matrix")
driver = "platform/linux/driver.c"
task = "local/desktop-matrix/tasks.py"


def patch(file, old, new):
    path = out/file
    s = path.read_text()
    assert s.count(old) == 1, old
    path.write_text(s.replace(old, new))


# Link the same instrumented adapter into both guest workers. Keep the
# startup helper hidden and use the original symbol lookup and wire.
patch("engine/build.sh", 'set -- "$@" -pthread -ldl', '''set -- "$@" -pthread -ldl -rdynamic /work/driver.o /work/x11.o \\
               $(pkg-config --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)''')
patch("engine/bridge.c", "dlopen(path,", "dlopen(NULL,")
patch("engine/bridge.c", "    pthread_t thread;", """    extern void fixture_start(void);
    fixture_start();
    pthread_t thread;""")
patch("engine/client.py", "        self.proc = ", """        rd, wr = os.pipe()
        self.proc = """)
patch("engine/client.py", "env=dict(os.environ,", "pass_fds=(wr,), env=dict(os.environ, READY_FD=str(wr),")
patch("engine/client.py", "        self.lock =", """        os.close(wr)
        try:
            if os.read(rd, 1) != b'R':
                raise RuntimeError("startup failed")
        finally:
            os.close(rd)
        self.lock =""")
patch(driver, "static GVariant *rpc(", (here/"prime.c").read_text()+"\nstatic GVariant *rpc(")
patch(driver, "    return g_dbus_connection_call_sync", """    gint64 start = g_get_monotonic_time();
    GVariant *result = g_dbus_connection_call_sync""")
patch(driver, "cancel, error);", """cancel, error);
    record(method,start,result != NULL);
    return result;""")
patch(driver, "    guint *pending;", """    const char *method;
    gint64 start;
    guint *pending;""")
patch(driver, "    read->pending =", """    read->method = method;
    read->start = g_get_monotonic_time();
    read->pending =""")
patch(driver, "    --*read->pending;", """    record(read->method,read->start,read->reply!=NULL);
    --*read->pending;""")
patch(driver, "    s->bus = open_bus();", """    s->bus = consume();
    gint64 t = g_get_monotonic_time();""")
patch(driver, "        s->owner_watch =", """        record("locate", t, r);
        t = g_get_monotonic_time();
        s->owner_watch =""")
patch(driver, "    }\n    if (r == MD_OK)\n        r = top(s, BIND, FALSE, NULL);", """        record("subscribe",t,r);
    } else record("locate",t,r);
    if (r == MD_OK) {
        t = g_get_monotonic_time();
        r = top(s, BIND, FALSE, NULL);
        record("top",t,r);
    }""")
patch(driver, "    s->x = x_bind(pid, title);", """    t = g_get_monotonic_time();
    s->x = x_bind(pid, title);
    record("xbind",t,s->x!=NULL);""")
session = out/matrix/"session.sh"
s = session.read_text()
session.write_text(s[:s.index("sha256sum")] + """for name in driver x11; do
    gcc -std=c11 -Wall -Wextra -Werror -O2 -Iinclude -fPIC -c platform/linux/$name.c -o $name.o \\
        $(pkg-config --cflags atspi-2 gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
done
""" + s[s.index("CC=gcc"):])
trials = matrix/"trials.sh"
patch(trials, "mako:6432 mako:2719 mako:8157",
      "cold:3467 early:3467 early:6218 cold:6218 wrong:7342 cancel:8631")
patch(trials, "    for app in chromium;", '    export ARM=${pair%:*}\n    for app in chromium;')
patch(trials, ' "${pair#*:}" >&2', ''' "${pair#*:}" >&2 || echo "SLOT_FAILED $pair"''')
patch(task, "    import smoke", "    smoke = None")
patch("local/app-holdout/holdout.py", 'if row["arm"] == "mako":', 'if row["app"] == "chromium":')
patch(task, "    def prop(*args):", """    def note(reason):
        counts = row.setdefault("active_checks", {})
        counts[reason] = counts.get(reason, 0) + 1
    def prop(*args):""")
patch(task, 'or win == "0x0":', 'or win == "0x0":\n        note("no_active")')
patch(task, "        return match and match[1]", """        note("no_title" if not match else "desk" if match[1].startswith("Order desk") else "other_title")
        return match and match[1]
    note("different_or_missing_pid")""")
patch(task, "        title = active(proc.pid)", """        title = active(proc.pid)
        row["launch_checks"] = row["active_checks"].copy()""")
patch(task, '            measured(row, "bind", driver.bind, pid, title)', '''            if arm in ("wrong", "cancel"):
                worker = driver.worker
                def negative():
                    target = title + " absent" if arm == "wrong" else title
                    request = worker.start(client.OPEN, client.words(pid, 1) + client.string(target))
                    if arm == "cancel":
                        worker.cancel(request)
                    reply = worker.receive()
                    row["negative"] = [reply.status, reply.verified, worker.binding]
                    require(row["negative"] == [0 if arm == "wrong" else -5, 0, 0], "unexpected bind")
                measured(row, "bind", negative)
                return
            measured(row, "bind", driver.bind, pid, title)''')
patch(task, '    row["events"] = ', r'''    row["spans"] = [[name,int(start),int(duration),int(result)] for name,start,duration,result in
                    re.findall(r"SPAN (\w+) (\d+) (\d+) (-?\d+)",log.decode(errors="replace"))]
    row["counts"] = [int(n) for n in re.findall(rb"COUNT (\d+)",log)]
    row["events"] = ''')
