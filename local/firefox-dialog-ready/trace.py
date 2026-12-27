"""Instrument the staged source only. Keep branch numbers in the output key."""
from pathlib import Path
import re
p = Path("platform/linux/driver.c")
lines = p.read_text().splitlines(True)
active = False
original = lines.copy()
for i, line in enumerate(lines):
    if line.startswith("static int focus_read("):
        active = True
    if not active:
        continue
    if line.startswith("}"):
        break
    if "count = g_variant_n_children(list);" in line:
        lines[i] += '''    if (f->trace) {
        g_autofree char *shown = g_variant_print(list, TRUE);
        g_printerr("OBS collection gen=%lu sent=%d set=%s\\n", s->generation, f->sent, shown);
    }
'''
    if "r = inspect(s, node" in line:
        lines[i] += '''        if (f->trace && r == MD_OK)
            g_printerr("OBS inspect %s role=%u state=%lu\\n", node->path, id, state);
'''
    match = re.fullmatch(r"( +)return (.*);\n", line)
    if match:
        print(i+1, ' '.join(l.strip() for l in original[max(0,i-2):i+1]))
        lines[i] = match[1] + '{ int result = ' + match[2] + '; if (f->trace) g_printerr("OBS branch ' + str(i+1) + ' gen=%lu status=%d\\n", s->generation, result); return result; }\n'
p.write_text(''.join(lines))
