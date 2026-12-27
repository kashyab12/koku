from PIL import Image
assert __name__ == "__main__" and arm == "observe"
def role_now(obj):
    try:
        return query(obj, "GetRoleName")
    except GLib.Error as error:
        return Gio.DBusError.get_remote_error(error) or "inconclusive"


# File markers advance only this autonomous fixture. No input transport.
original = orders
lifecycle = """
<script>
const review = document.querySelector("dialog");
function phase(name, action) {
  const marker = new Image();
  marker.onload = action;
  marker.onerror = () => setTimeout(() => phase(name, action), 250);
  marker.src = name + ".png?" + performance.now();
}
phase("open", () => {
  review.showModal();
  phase("close", () => review.close());
});
</script>"""
orders = lambda seed: original(seed) + lifecycle
with ExitStack() as stack:
    log = stack.enter_context((Path.home() / "log").open("w"))
    pid, title = launch(stack, log, dict(app=app, seed=seed))
    frame = web.observe(lambda: frame_for(pid), 30, "frame")
    fields = []
    for phase, expected, marker in [("before", "closed", "open"), ("open", "memo", "close"),
                                    ("returned", "closed", None)]:
        image = screen({}, ["first", "intact", expected])
        assert frame == frame_for(pid) and title == active(pid)
        obj, chain, hits = web.observe(lambda: snapshot(frame), 15, "chain")
        fields.append(obj)
        print(json.dumps(dict(observer=phase, chain=chain, focused_or_modal=hits,
                              roles_now=list(map(role_now, fields)), pixels=inspect(image))), flush=True)
        image.save(Path.home() / (phase + "-view.png"))
        if marker:
            Image.new("RGB", (1, 1)).save(Path.home() / (marker + ".png"))
