"""Manual GTK mutations acknowledged only after the next allocation."""
import os
from pathlib import Path
import subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("disconnected fixture only")

window = Gtk.Window(title="Graph fixture")
box = Gtk.Box()
window.add(box)


def entry(name):
    obj = Gtk.Entry()
    obj.get_accessible().set_name(name)
    obj.set_text("initial")
    box.add(obj)
    return obj


editor = entry("Input")
sibling = entry("Other")
secret = entry("Private")
secret.set_visibility(False)
secret.set_text("redaction marker")
window.show_all()
dialog = Gtk.Dialog(title="Blocking", transient_for=window, modal=True)
child = subprocess.Popen(["./out/test-graph", str(os.getpid())],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def change(stream, flags):
    global editor
    command = stream.readline().strip()
    if not command:
        Gtk.main_quit()
        return False

    def acknowledge(*_):
        child.stdin.write(b"y")
        child.stdin.flush()
        return False

    if command == b"value":
        editor.set_text("updated")
    elif command == b"duplicate":
        sibling.get_accessible().set_name("Input")
    elif command == b"restore":
        sibling.get_accessible().set_name("Other")
    elif command == b"disable":
        editor.set_sensitive(False)
    elif command == b"replace":
        assert editor.get_text() == "updated"
        editor.destroy()
        editor = entry("Input")
        editor.set_text("updated")
        box.reorder_child(editor, 0)

        def allocated(*_):
            editor.disconnect(handler)
            GLib.idle_add(acknowledge)

        handler = editor.connect("size-allocate", allocated)
        editor.show()
        return True
    elif command == b"modal":
        dialog.show_all()
    else:
        raise RuntimeError(command)
    GLib.idle_add(acknowledge)
    return True


GLib.io_add_watch(child.stdout, GLib.IO_IN | GLib.IO_HUP, change)
Gtk.main()
assert child.wait() == 0
assert editor.get_text() == "updated" and sibling.get_text() == "initial"
print("zero writes, no redaction leak")
