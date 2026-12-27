"""Swap which arm runs first for each seed, keeping seed order."""
from pathlib import Path
p = Path("local/desktop-matrix/trials.sh")
s = p.read_text()
order = "cua:4172 mako:4172 mako:8236 cua:8236"
assert s.count(order) == 1
p.write_text(s.replace(order, "mako:4172 cua:4172 cua:8236 mako:8236"))
