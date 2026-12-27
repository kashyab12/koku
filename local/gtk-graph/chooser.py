"""Rename a sibling silently between the positive probe and Escape."""
from pathlib import Path
import os
import subprocess
import gi

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("disconnected fixture only")

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

root = Gtk.Window(title="Parent")
root.show_all()
dialog = Gtk.Dialog(title="Open File", transient_for=root, modal=True)
dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
other = dialog.add_button("Open", Gtk.ResponseType.OK)
keys = []
dialog.connect("key-press-event", lambda *_: keys.append(1) or True)


def change(stream, flags):
    cmd = stream.readline().strip()
    if not cmd:
        Gtk.main_quit()
        return False
    assert cmd == b"duplicate"
    other.get_accessible().set_name("Cancel")
    child.stdin.write(b"y")
    child.stdin.flush()
    return True


dialog.show_all()
child = subprocess.Popen(["./out/test-graph", str(os.getpid()), "chooser"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
GLib.io_add_watch(child.stdout, GLib.IO_IN | GLib.IO_HUP, change)
Gtk.main()
assert child.wait() == 0 and not keys
print("silent chooser duplicate refused before Escape, zero keys")
