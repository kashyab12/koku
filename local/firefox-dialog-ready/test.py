"""From staged root in the isolated builder. Supply ready directory as argv[1]."""
from pathlib import Path
import sys
here = Path(sys.argv[1])
original = Path("local/firefox-modal-scope/test.py").read_text()
fake = Path("local/firefox-continuity/fake.c").read_text()
fake = fake.replace("if (modal && i == 1)", """gboolean partial = !strcmp(batch->nodes[0].path, "/dialog");
        if (modal && (partial ? !i : i == 1))""").replace("if (!i) {", "if (!i && !partial) {")
fake = fake.split("#define focus_set")[0] + (here / "events.c").read_text() + fake[fake.index("#define focus_set"):]
fake = fake.replace(": matches()", ": sample_set(s)").replace("((void)(v), MD_TIMEOUT)", "next_event(s,g,t,v)")
cases = (here / "cases.c").read_text()
exec(original.replace('fake = Path("local/firefox-continuity/fake.c").read_text()', '')
     .replace('(here / "cases.c").read_text()', 'cases'))
