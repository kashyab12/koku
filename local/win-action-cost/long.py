"""Build the longer worker-only series and isolate pairing from DLL changes."""
from pathlib import Path
src = Path("worker.mjs").read_text()
src = src.replace('"action", "subtree"', '"action", "fused", "subtree"')
src = src.replace('folder === "action" ?', 'folder !== "delta" ?')
src = src.replace('i < 6;', 'i < 20;')
Path("long.mjs").write_text(src)
