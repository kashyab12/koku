"""Private Xvfb only. No input or grant creation."""
import os
import subprocess
import sys
import time
from pathlib import Path

if os.getenv("PRIVATE_WINDOW_PROOF") != "1" or not __debug__:
    raise SystemExit("Use sh local/native-window-proof/run.sh")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gio, GLib


def twins():
    windows = [Gtk.Window(title="Twin") for _ in range(2)]
    for window in windows:
        window.show_all()
    Gtk.main()


if __name__ == "__main__" and sys.argv[1:] == ["twins"]:
    twins()
    sys.exit()

import pyatspi
from Xlib import X, display
from Xlib.ext import res
from client import Worker, TREE, words


def provider_bus():
    session = Gio.bus_get_sync(Gio.BusType.SESSION)
    address, = session.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus",
                                 "GetAddress", None, None, 0, 2000).unpack()
    flags = Gio.DBusConnectionFlags
    return Gio.DBusConnection.new_for_address_sync(
        address, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION)


def provider_pid(bus, owner):
    assert Gio.dbus_is_unique_name(owner)
    pid, = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                         "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                         GLib.Variant("(s)", (owner,)), None, 0, 2000).unpack()
    return pid


def x_client_pid(x, window):
    mask = res.LocalClientPIDMask
    ids = x.res_query_client_ids([dict(client=window.id, mask=mask)]).ids
    entry, = ids
    assert entry.spec.mask == mask
    pid, = entry.value
    return pid


def observe(x, desktop, proc, count):
    # Each case starts with a private, empty display and accessibility bus.
    end = time.monotonic() + 10
    while time.monotonic() < end and proc.poll() is None:
        windows = [w for w in x.screen().root.query_tree().children
                   if w.get_attributes().map_state == X.IsViewable]
        frames = [w for app in desktop if app for w in app if w]
        if len(frames) == len(windows) == count:
            return windows, frames
    raise RuntimeError("unexpected display or provider population")


def inspect(proc, count):
    x = display.Display()
    bus = provider_bus()
    windows, frames = observe(x, pyatspi.Registry.getDesktop(0), proc, count)
    owners = {w.app.bus_name for w in frames}
    owner, = owners
    assert provider_pid(bus, owner) == proc.pid
    assert {x_client_pid(x, w) for w in windows} == {proc.pid}
    assert len({w.id for w in windows}) == len({w.path for w in frames}) == count
    assert len({w.name for w in frames}) == 1
    assert len({w.get_wm_name() for w in windows}) == 1
    attrs = [w.get_attributes() for w in frames]
    assert all(a == attrs[0] for a in attrs)
    assert all(not w.get_accessible_id() for w in frames)
    print("AT-SPI", attrs[0], frames[0].get_interfaces())
    props = {x.get_atom_name(i) for w in windows for i in w.list_properties()}
    print("X11", sorted(props))
    # Even matching process credentials and a single candidate cannot
    # establish a cross-namespace identity. Exercise the actual refusal.
    stat = Path(f"/proc/{proc.pid}/stat").read_text()
    birth = int(stat.rsplit(")", 1)[1].split()[19])
    for window in windows:
        with Worker(Path("out/worker"), Path("out/md_linux_exact.so")) as worker:
            reply = worker.bind_exact(proc.pid, window.get_wm_name(), window.id, birth, 1)
            assert reply.status == -4, reply
            tree = worker.call(TREE, words(65536))
            assert tree.status < 0 and not tree.data
    print(f"PASS {count} XIDs, {count} paths, one verified process, exact unsupported, no tree")


if __name__ == "__main__":
    cases = {"zenity": (["zenity", "--info", "--text=Probe"], 1),
             "ambiguous": ([sys.executable, __file__, "twins"], 2)}
    args, n = cases[sys.argv[1]]
    with subprocess.Popen(args) as child:
        try:
            inspect(child, n)
        finally:
            child.terminate()
