"""Run inside disconnected builder at /work after paired staging."""
import os
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
linux = Path("platform/linux")
prefix, rest = (linux / "driver.c").read_text().split("static int focus_read(", 1)
fake = Path("local/firefox-continuity/fake.c").read_text()
source = prefix + fake + "static int focus_read(" + rest + (here / "cases.c").read_text()
flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "atspi-2",
                                 "gio-2.0", "json-glib-1.0"], text=True).split()
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "test"
    subprocess.run(["cc", "-O2", "-std=c11", "-Wall", "-Werror", "-Iinclude", f"-I{linux}",
                    "-ffunction-sections", "-Wl,--gc-sections", "-x", "c", "-", *flags,
                    "-o", out], input=source, text=True, check=True)
    subprocess.run([out], env=dict(os.environ, HOME=tmp), check=True)
