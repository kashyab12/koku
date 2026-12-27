from gi.repository import Gio, GLib
session = Gio.bus_get_sync(Gio.BusType.SESSION)
address, = session.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus",
                             "GetAddress", None, None, 0, 1500).unpack()
flags = Gio.DBusConnectionFlags
bus = Gio.DBusConnection.new_for_address_sync(address,
    flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None)
spi = "org.a11y.atspi."
root = "/org/a11y/atspi/accessible/root"
acc = spi + "Accessible"


def query(obj, method, iface=acc, args=None):
    return bus.call_sync(*obj, iface, method, args, None, 0, 3000).unpack()[0]


def frame_for(pid):
    for obj in query((spi+"Registry", root), "GetChildren"):
        if query(("org.freedesktop.DBus", "/org/freedesktop/DBus"),
                 "GetConnectionUnixProcessID", "org.freedesktop.DBus",
                 GLib.Variant("(s)", (obj[0],))) == pid:
            windows = query(obj, "GetChildren")
            if len(windows) == 1 and query(windows[0], "GetRoleName") == "frame":
                return windows[0]


def focused(frame):
    mask = sum(1 << int(state) for state in (Atspi.StateType.FOCUSED, Atspi.StateType.MODAL))
    rule = ([mask, 0], 2, {}, 1, [0]*4, 2, [], 1, False)
    return query(frame, "GetMatches", spi+"Collection",
                 GLib.Variant("((aiia{ss}iaiiasib)uib)", (rule, 1, 3, True)))


def snapshot(frame):
    hits = focused(frame)
    leaves = [obj for obj in hits if query(obj, "GetState")[0] & (1 << int(Atspi.StateType.FOCUSED))]
    if len(leaves) != 1:
        return None
    node, = leaves
    chain = []
    while len(chain) < 16:
        assert node[0] == frame[0]
        role = query(node, "GetRoleName")
        chain.append([node[1].split("/")[-1], role])
        if node == frame:
            if "document web" not in dict(chain).values():
                return None
            assert hits == focused(frame)
            return leaves[0], chain, [x[1].split("/")[-1] for x in hits]
        parent = query(node, "Get", "org.freedesktop.DBus.Properties",
                       GLib.Variant("(ss)", (acc, "Parent")))
        assert query(parent, "GetChildren").count(node) == 1
        node = parent
