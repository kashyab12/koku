"""Select six new input-free launches in a fresh guest."""
from pathlib import Path
p = Path("local/desktop-matrix/trials.sh")
s = p.read_text()
plan = "valid:4172 valid:8236 pid:4172 title:4172 valid:8236 valid:4172"
assert s.count(plan) == 1
p.write_text(s.replace(plan, " ".join(["valid:4172"] * 6)))
