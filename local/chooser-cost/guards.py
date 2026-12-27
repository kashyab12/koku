"""Exercise the real worker against an isolated, cooperating GTK process."""
import os
from pathlib import Path
import subprocess
import sys

if not (Path("/.dockerenv").exists() and Path.cwd() == Path("/work")
        and os.listdir("/sys/class/net") == ["lo"] and os.environ.get("GDK_BACKEND") == "x11"):
    raise SystemExit("use session.sh")

from client import PROBE, Worker, condition, step
from suite import require
from targeted import checked_step


def fixture():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib
    root = Gtk.Window(title="Parent")
    root.show_all()
    dialog = Gtk.Dialog(title="Open File", transient_for=root, modal=True)
    dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
    other = Gtk.Dialog(title="Second", transient_for=dialog, modal=True)
    events = []

    def key(*_):
        events.append(1)
        return True

    for window in (root, dialog, other):
        window.connect("key-press-event", key)

    def active(window, *_):
        if window.is_active():
            print("active", flush=True)

    dialog.connect("notify::is-active", active)
    other.connect("notify::is-active", active)

    button = None

    def command(stream, flags):
        nonlocal button
        name = stream.readline().strip()
        if name == "duplicate":
            button = dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)

            def ready(*_):
                button.disconnect(handler)
                GLib.idle_add(lambda: print("added", flush=True))
            handler = button.connect("size-allocate", ready)
            button.show()
        elif name == "remove":
            button.destroy()
            GLib.idle_add(lambda: print("removed", flush=True))
        elif name == "second":
            other.show_all()
        else:
            print(len(events), flush=True)
            Gtk.main_quit()
            return False
        return True

    GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP, command)
    dialog.show_all()
    Gtk.main()


def guards(app):
    def expect(message):
        actual = app.stdout.readline().strip()
        require(actual == message, f"expected {message}, got {actual}")

    def change(name, message):
        print(name, file=app.stdin, flush=True)
        expect(message)

    expect("active")
    before = condition("button", "Cancel")
    after = condition("dialog-closed", "Open File")
    with Worker("./out/worker", "platform/linux/libmd_linux.so") as worker:
        denied = worker.bind(app.pid, "Open File", 0)
        require(denied.status == -1, f"permission {denied}")
        bound = worker.bind(app.pid, "Open File", 1)
        require(bound.status == 1, f"bind {bound}")
        observed = worker.wait()
        require(observed.status == 1, "initial generation")
        change("duplicate", "added")
        changed = worker.wait(observed.generation, budget=1500)
        require(changed.status == 1, "no invalidation")
        stale = worker.run(step(observed.generation, 6, before, after, value="Escape"))
        require((stale.status, stale.cause, stale.verified) == (-3, 0, 0), f"stale {stale}")

        def deny():
            try:
                checked_step(worker, before, after, key="Escape", chooser=True)
            except RuntimeError as exc:
                require(str(exc) == "receipt (-1, 0, 0)", f"unexpected refusal {exc}")
            else:
                raise RuntimeError("unexpected success")

        deny()
        change("remove", "removed")
        for _ in range(12):
            result = worker.call(PROBE, before)
            if result.status != -3:
                break
        require(result.status == 1, f"expected unique Cancel {result}")
        change("second", "active")
        deny()
        worker.revoke()
        require(worker.wait().status == -5, "revocation")
    change("done", "0")
    require(app.wait() == 0, "fixture exit")
    print("denied, stale, duplicate, competing modal, revoked, zero key events passed")


if len(sys.argv) > 1:
    fixture()
else:
    with subprocess.Popen([sys.executable, __file__, "fixture"], text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as app:
        try:
            guards(app)
        finally:
            if app.poll() is None:
                app.kill()
