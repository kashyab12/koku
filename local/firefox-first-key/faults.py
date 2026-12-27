"""Run inside the disconnected builder against the staged trace."""
from pathlib import Path
import subprocess
import tempfile
import os

source = Path("platform/linux/driver.c").read_text()
fake = Path("local/firefox-continuity/fake.c").read_text()
cases = Path("local/firefox-modal-scope/cases.c").read_text()
cases = cases[cases.index("static int read_case"):cases.index("static void arm")] + cases[cases.index("int main(void)"):]
# Intercept the synchronous bus boundary. Exercise the real collection,
# call_full, failure classification and probe state machine.
i = source.index("static GVariant *rpc(")
source = source[:i] + r'''
static int fault, calls;
#define x_pixels(...) MD_REFUSED
static GVariant *inject(GDBusConnection *bus, GCancellable *cancel, int timeout,
                        const char *method, GError **error) {
    ++calls;
    g_assert_cmpstr(method, ==, "GetMatches");
    g_assert_cmpint(timeout, ==, 1500);
    if (fault == 1)
        g_set_error_literal(error, G_IO_ERROR, G_IO_ERROR_TIMED_OUT, "late");
    if (fault == 2)
        *error = g_dbus_error_new_for_dbus_error("org.freedesktop.DBus.Error.UnknownObject", "gone");
    if (fault == 3)
        *error = g_dbus_error_new_for_dbus_error("org.freedesktop.DBus.Error.NoReply", "late");
    if (fault == 4) {
        g_cancellable_cancel(cancel);
        g_cancellable_set_error_if_cancelled(cancel, error);
    }
    return NULL;
}
#define g_dbus_connection_call_sync(b,o,p,i,m,v,t,f,d,c,e) inject(b,c,d,m,e)
''' + source[i:]
fake = fake.replace("    ++scans;", """    ++scans;
    if (fault == 6 && scans == 2)
        return NULL;""")
fake = fake.replace("    *roots = rows", "    if (fault == 7) return MD_OK;\n    *roots = rows")
fake = fake.replace("        n->role.reply =", "        if (fault == 8 && !i) continue;\n        n->role.reply =")
fake = fake.replace("words, 2, 4", "words, fault == 9 ? 1 : 2, 4")
fake = fake.replace('g_variant_new_string("Reference")', 'fault == 10 ? g_variant_new_int32(0) : g_variant_new_string("Reference")')
fake = fake.replace("        n->children.reply =", "        if (fault == 11) continue;\n        n->children.reply =")
fake = fake.replace("(*(v) =", "(fault == 12 ? MD_UNKNOWN : (*(v) =").replace('"initial"), MD_OK)', '"initial"), MD_OK))')
i = source.index("static int focus_read(")
source = source[:i] + fake + source[i:]
source += cases.split("    const char *valid =")[0] + r'''
    g_autoptr(GCancellable) cancel = g_cancellable_new();
    s->cancel = cancel;
    f.trace = TRUE;
    for (fault = 1; fault <= 13; ++fault) {
        g_cancellable_reset(cancel);
        scans = calls = 0;
        pending = fault == 13 ? MD_UNKNOWN : MD_OK;
        s->bus = fault <= 5 ? (GDBusConnection *)&session : NULL;
        s->deadline = g_get_monotonic_time() + (fault == 5 ? -1 : 5000000);
        g_printerr("OBS fault %d\n", fault);
        int r = read_case(s, "initial");
        int expected = fault == 4 ? MD_CANCELLED : fault == 5 ? MD_TIMEOUT : MD_UNKNOWN;
        g_assert_cmpint(r, ==, expected);
        g_assert_cmpint(calls, ==, fault <= 4);
        g_assert_cmpint(scans, ==, fault <= 5 ? 0 : fault == 6 ? 2 : 1);
        g_assert_false(f.matched || f.negative || f.sent);
        g_assert_cmpint(sends, ==, 0);
    }
    puts("13 isolated first-probe failures, no delivery or replay");
}
'''
flags = subprocess.check_output(["pkg-config","--cflags","--libs","atspi-2","gio-2.0","json-glib-1.0"],text=True).split()
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "faults"
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Werror","-Iinclude","-Iplatform/linux",
                    "-ffunction-sections","-Wl,--gc-sections","-x","c","-",*flags,"-o",out],
                   input=source,text=True,check=True)
    subprocess.run([out],env=dict(os.environ,HOME=tmp),check=True)
