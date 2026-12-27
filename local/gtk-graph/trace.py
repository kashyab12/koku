"""Diagnostic build only. No accessible names, paths, contents or action values."""
from pathlib import Path
import subprocess

if not Path("/.dockerenv").exists() or Path.cwd() != Path("/work"):
    raise SystemExit("use session.sh")
root = Path("platform/linux")
code = (root / "driver.c").read_text()


def insert(anchor, more):
    global code
    if code.count(anchor) != 1:
        raise RuntimeError(anchor)
    code = code.replace(anchor, anchor + more)


insert("#define LIMIT 65536", """
static guint enumerations, rows, requests, signals, sync_calls, bytes;
static gint64 snapshot_at, snapshot_us;
""")
insert("static GVariant *children(md_session *s, const char *owner, const char *path) {",
       "\n    ++enumerations;")
insert("    ++batch->pending;", "\n    ++requests;")
insert("    (void)sender;", "\n    ++signals;")
insert("    --*read->pending;", "\n    if (read->reply) bytes += g_variant_get_size(read->reply);")
code = code.replace("    return rpc(s->bus,", "    ++sync_calls;\n    GVariant *result = rpc(s->bus,")
insert("owner, path, iface, method, params, type, error);",
       "\n    if (result) bytes += g_variant_get_size(result);\n    return result;")
insert("static GHashTable *snapshot(md_session *s) {", "\n    snapshot_at = g_get_monotonic_time();")
insert("    if (g_variant_n_children(list) > 4096)\n        return NULL;",
       "\n    rows = g_variant_n_children(list);")
insert("        g_autoptr(GHashTable) items = snapshot(s);",
       "\n        snapshot_us = g_get_monotonic_time() - snapshot_at;")
code = code.replace("    if (!items)\n        return NULL;",
                    "    snapshot_us = g_get_monotonic_time() - snapshot_at;\n    if (!items)\n        return NULL;")
insert("static int resolve(md_session *s, Query *q) {", """
    gint64 start = g_get_monotonic_time();
    sync_calls = bytes = enumerations = requests = rows = 0;
    snapshot_us = 0;""")
anchor = "    return r == MD_OK && !q->hit ? MD_UNMET : r;"
if code.count(anchor) != 1:
    raise RuntimeError(anchor)
code = code.replace(anchor, r'''    g_printerr("scan modal=%d start=%lld cost_us=%lld snapshot_us=%lld rows=%u visited=%u children=%u async=%u sync=%u reply_bytes=%u signals=%u status=%d\n",
        !!s->parent, (long long)start, (long long)(g_get_monotonic_time()-start),
        (long long)snapshot_us, rows, 2048-q->remaining, enumerations, requests, sync_calls, bytes, signals, r);
''' + anchor)
Path("out/trace.c").write_text(code)
script = (root / "build.sh").read_text().replace('cd "$(dirname "$0")"', 'cd platform/linux')
script = script.replace("driver.c", "-I. ../../out/trace.c")
subprocess.run(["sh", "-ec", script], check=True)
