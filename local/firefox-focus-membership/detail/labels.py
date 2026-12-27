"""Compile the supplemental callback against synthetic operation strings."""
from pathlib import Path
import os
import subprocess as sp
import tempfile

assert __debug__ and os.listdir("/sys/class/net") == ["lo"]
linux = Path("platform/linux")
src = (linux / "driver.c").read_text() + r'''
int main(void) {
    WebFocus f = {0};
    md_session s = {.web = &f, .owner = ":1.2"};
    const char *in[] = {"add", "remove", "add:system", "remove/system",
        "add-private", "remove-private", "other-private", ""};
    const char *out[] = {"add", "remove", "add:system", "remove/system",
        "add-prefix", "remove-prefix", "unknown", "empty"};
    for (guint i = 0; i < G_N_ELEMENTS(in); ++i) {
        g_autoptr(GVariant) v = g_variant_ref_sink(g_variant_new("(siiva{sv})", in[i], 4, 0,
            g_variant_new("(so)", s.owner, "/child"), NULL));
        notice(&s, SPI "Event.Object", "ChildrenChanged", "/source", v, FALSE);
        g_assert_cmpstr(book.changes[i].op, ==, out[i]);
        g_assert_cmpuint(book.changes[i].child.id, ==, 2);
    }
    flush_log();
}
'''
flags = sp.check_output(["pkg-config", "--cflags", "--libs", "atspi-2", "gio-2.0",
                         "json-glib-1.0"], text=True).split()
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "labels"
    sp.run(["cc", "-O2", "-std=c11", "-Wall", "-Werror", "-Iinclude", f"-I{linux}",
            "-ffunction-sections", "-Wl,--gc-sections", "-x", "c", "-", *flags, "-o", out],
           input=src, text=True, check=True)
    result = sp.run([out], capture_output=True, text=True, check=True)
    assert not any(x in result.stderr for x in ("private", "/child", "/source", ":1.2"))
    print(result.stderr)
