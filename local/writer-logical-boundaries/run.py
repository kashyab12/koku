"""Fixture launcher and post-observation comparisons."""
from dataclasses import replace
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from time import monotonic, sleep

import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib
from contract import documents
from compare import one, check, fingerprint
import direct
import office_read as o
from observe import bind, read

# stage.sh extracts just the setup and read helpers, without worker imports.
o.S, o.Atspi, o.GLib, o.unique = Atspi.StateType, Atspi, GLib, one
o.monotonic, o.sleep, o.subprocess, o.Path = monotonic, sleep, subprocess, Path
direct.o, direct.S, direct.screen = o, o.S, Atspi.CoordType.SCREEN
direct.require, direct.documents = check, documents


def launch(path, label):
    name = "fixture" + secrets.token_hex(16)
    proc = subprocess.Popen([
        "libreoffice", "--writer", "--nologo", "--norestore", "--nofirststartwizard",
        "-env:UserInstallation=" + (Path.home()/label).as_uri(),
        "--accept=pipe,name=" + name + ";urp;StarOffice.ComponentContext", str(path)],
        start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    win = o.await_read(lambda: o.find_window(path), "startup", 20)
    return bind(proc, win, path, name)


def negatives(target, sibling):
    rejected = []
    for key in ["url", "xid", "win", "pipe", "title"]:
        bad = replace(target, **{key: getattr(sibling, key)})
        try:
            bad.verify(True)
        except ValueError:
            rejected.append(key)
        else:
            raise ValueError("accepted " + key)
    for index, key in enumerate(["model", "controller", "frame", "window", "text"]):
        handles = list(target.handles)
        handles[index] = sibling.handles[index]
        try:
            replace(target, handles=tuple(handles)).verify(True)
        except ValueError as error:
            check(str(error) == "replacement", "incorrect binding refusal")
            rejected.append(key)
        else:
            raise ValueError("accepted " + key)
    try:
        sibling.verify(True)
    except ValueError as error:
        check(str(error) == "window", "wrong refusal")
        rejected.append("background")
    else:
        raise ValueError("accepted background")
    return rejected


def run(case):
    check(Path("/.dockerenv").is_file() and Path.cwd() == Path("/work")
          and os.getuid() == 65534 and os.environ["HOME"] == os.environ["XDG_RUNTIME_DIR"]
          and os.listdir("/sys/class/net") == ["lo"], "fixture only")
    plan = json.loads(Path(__file__).with_name("plan.json").read_text())
    nonce = plan["nonce"]
    size, fragments, paragraphs = plan["cases"][case]
    Atspi.get_desktop(0)
    original, guard, source, protected = direct.fixture(case, nonce)
    path, other = Path.home()/"order-10.fodt", Path.home()/"order-01.fodt"
    path.write_bytes(source)
    other.write_bytes(protected)
    sibling = launch(other, "other")
    target = launch(path, "target")
    check(target.pid != sibling.pid and target.xid != sibling.xid, "sibling")
    controls = negatives(target, sibling)
    guard_before = read(sibling, False)
    model, parts, sizes = read(target, True)
    check(guard_before == read(sibling, False), "sibling drift")
    target.verify(True)
    if case == "primary":
        o.proof(case)
    check(path.read_bytes() == source and other.read_bytes() == protected, "disk drift")
    check(guard_before[:2] == ([guard], [guard]) and [len(guard)] == plan["sibling"], "guard")
    check(list(map(len, parts)) == fragments and list(map(len, model)) == paragraphs
          and sizes == [str(size)] * len(parts), "layout")
    expected = original.replace(nonce, "z" + nonce[1:]) if case == "suffix" else original
    check("".join(model) == expected and (model == [original]) == (case not in ("split", "suffix")),
          "fixture mismatch")
    return dict(case=case, model=fingerprint(model), direct=fingerprint(parts), font=sizes,
                sibling=fingerprint(guard_before[0]), rejected=controls, original=model == [original])


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1])), flush=True)
