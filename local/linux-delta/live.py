"""GTK side of the dropped-signal regression. Disposable session only."""
from pathlib import Path
import os
import subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("use run.sh")

window = Gtk.Window(title="Delta fixture")
box = Gtk.Box()
window.add(box)
editor = Gtk.Entry()
editor.get_accessible().set_name("Input")
editor.set_text("initial")
box.add(editor)
secret = Gtk.Entry()
secret.set_visibility(False)
secret.get_accessible().set_name("Private")
secret.set_text("redaction marker")
box.add(secret)
window.show_all()
dialog = Gtk.Dialog(title="Blocking", transient_for=window, modal=True)
child = subprocess.Popen(["./out/test-delta", str(os.getpid())],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def change(stream, flags):
    command = stream.readline().strip()
    if not command:
        Gtk.main_quit()
        return False
    if command == b"value":
        editor.set_text("updated")
    elif command == b"duplicate":
        duplicate = Gtk.Entry()
        duplicate.get_accessible().set_name("Input")
        box.add(duplicate)
        window.resize(800, 200)
        duplicate.show()
    elif command == b"modal":
        dialog.show_all()
    else:
        Gtk.main_quit()
        return False
    def acknowledge():
        child.stdin.write(b"y")
        child.stdin.flush()
        return False
    if command == b"duplicate":
        def allocated(*args):
            duplicate.disconnect(handler)
            GLib.idle_add(acknowledge)
        handler = duplicate.connect("size-allocate", allocated)
    else:
        GLib.idle_add(acknowledge)
    return True


GLib.io_add_watch(child.stdout, GLib.IO_IN | GLib.IO_HUP, change)
Gtk.main()
assert child.wait() == 0
assert editor.get_text() == "updated"
