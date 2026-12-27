"""Compile live probe/send code against a scripted transport. Linux only."""
from pathlib import Path
import subprocess
import tempfile
from run import stage

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    stage(root)
    linux = root / "platform/linux"
    here = Path(__file__).parent
    src = (linux / "driver.c").read_text()
    prefix, rest = src.split("static int focus_read(", 1)
    stubs = (here / "fake.c").read_text()
    # Keep the real parse, edge checks, metadata decoder, predicates and send.
    # Replace only external reads and effects in this temporary translation unit.
    source = prefix + stubs + "static int focus_read(" + rest + (here / "cases.c").read_text()
    out = root / "test"
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "atspi-2",
                                     "gio-2.0", "json-glib-1.0"], text=True).split()
    subprocess.run(["cc", "-O2", "-std=c11", "-Wall", "-Werror",
                    "-Iinclude", f"-I{linux}", "-ffunction-sections", "-Wl,--gc-sections",
                    "-x", "c", "-", *flags, "-o", out], input=source, text=True, check=True)
    subprocess.run([out], check=True)
