"""Run with python3 -B inside the disconnected builder."""
from pathlib import Path
import os
import subprocess as sp
import tempfile

assert __debug__ and os.listdir("/sys/class/net") == ["lo"]
linux = Path("platform/linux")
fake = Path("local/firefox-continuity/fake.c").read_text() + Path("inject.c").read_text()
cases = Path("local/firefox-modal-scope/cases.c").read_text()
cases = cases.replace('return md_probe(s, "focused-textbox", "Reference", text);', '''
    int status = md_probe(s, "focused-textbox", "Reference", text);
    printf("probe %d %d %d %lu\\n", status, scans, sends, s->generation);
    return status;''').replace("return md_send(", "int status = md_send(").replace(
    "0, 0, 0, 0);", '''0, 0, 0, 0);
    printf("send %d %d %d %lu\\n", status, scans, sends, s->generation);
    return status;''')
cases = cases.replace('    // Separate fixture', '''
    for (injection = 1; injection <= 6; ++injection) {
        WebFocus trial = f;
        trial.hinted = TRUE;
        trial.verified = g_strdupv(trial.chain);
        md_session check = session;
        check.web = &trial;
        scans = 0;
        int status = read_case(&check, "changed");
        g_assert_cmpint(status, ==, injection == 1 ? MD_OK : MD_STALE);
        g_assert_cmpint(scans, ==, 2);
        g_assert_cmpint(sends, ==, 1);
#ifdef FAIL
        const char *reason[] = {NULL, NULL, "invalidated", "invalidated",
                                "confirm.count", "retired", "invalidated"};
        Sample *last = &logbook.samples[logbook.n-1];
        g_assert_cmpstr(last->reason, ==, reason[injection]);
        g_assert_cmpstr(last->phase, ==, "verify");
        if (injection != 4) {
            Notice *e = &logbook.events[logbook.m-1];
            g_assert_cmpuint(e->issued + e->verified + e->validating, ==, injection == 1 ? 0 : 3);
            const char *causes[] = {NULL, "generation", "validating", "state", NULL,
                                     "loss.verified", "validating"};
            g_assert_cmpstr(e->cause, ==, causes[injection]);
        }
#endif
        g_strfreev(trial.verified);
        g_clear_pointer(&trial.retired, g_hash_table_unref);
    }
    injection = 0;
    // Separate fixture''')
cases = cases.replace('    g_hash_table_unref(f.retired);', '''
#ifdef FAIL
    flush_log();
    logbook.m = G_N_ELEMENTS(logbook.events);
    logbook.n = G_N_ELEMENTS(logbook.samples);
    notice(s, SPI "Event.Object", "PropertyChange", "/other", NULL, FALSE);
    g_assert_cmpint(read_case(s, "changed"), ==, MD_STALE);
    g_assert_cmpint(logbook.dropped, ==, 1);
    g_assert_cmpint(logbook.excess, ==, 1);
    logbook.m = logbook.n = 0;
    flush_log();
#else
    g_assert_cmpint(read_case(s, "changed"), ==, MD_STALE);
#endif
    g_hash_table_unref(f.retired);''')
cases = cases.replace('    clear_focus(&f);', """
    for (injection = 7; injection <= 9; ++injection) {
        WebFocus trial = f;
        md_session check = session;
        check.web = &trial;
        scans = 0;
        int status = read_case(&check, "changed");
        g_assert_cmpint(status, ==, injection == 7 ? MD_OK : MD_STALE);
        g_assert_cmpint(scans, ==, 2);
#ifdef FAIL
        Sample *a = &logbook.samples[logbook.n-1];
        if (injection == 9)
            g_assert_cmpstr(a->reason, ==, "confirm.modal.path");
        else {
            Notice *e = &logbook.events[logbook.m-1];
            g_assert_cmpuint(e->issued, ==, injection == 7);
            g_assert_cmpuint(e->verified, ==, injection == 8);
            g_assert_cmpuint(e->validating, ==, injection == 8);
            g_assert_cmpstr(a->reason, ==, injection == 7 ? NULL : "invalidated");
        }
#endif
    }
    injection = 0;
    clear_focus(&f);""")
flags = sp.check_output(["pkg-config", "--cflags", "--libs", "atspi-2", "gio-2.0",
                         "json-glib-1.0"], text=True).split()
def run(name):
    head, tail = (linux / name).read_text().split("static int focus_read(", 1)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "test"
        src = head + fake + "static int focus_read(" + tail + cases
        sp.run(["cc", "-O2", "-std=c11", "-Wall", "-Werror", "-Iinclude", f"-I{linux}",
                "-ffunction-sections", "-Wl,--gc-sections", "-x", "c", "-", *flags, "-o", out],
               input=src, text=True, check=True)
        result = sp.run([out], env=dict(os.environ, HOME=tmp), capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)
        return result.stdout, result.stderr
base, _ = run("original.c")
test, log = run("driver.c")
assert base == test
for reason in ("target.changed", "edge.missing", "digest", "focus",
               "role.changed", "confirm.target.path", "expected.text", "overflow 1 1"):
    assert reason in log, reason
assert all(word not in log for word in ("/field", ":1.2", "Reference", "initial"))
print("identical status, scans, sends and generation", test.count("probe "), test.count("send "))
print(log)
