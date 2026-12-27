from pathlib import Path
import subprocess
import sys
here = Path(__file__).resolve().parent

sys.path.insert(0, str(Path("local/firefox-reliability-set").resolve()))
import importlib.util
def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def stage(root):
    schedule = module("schedule", here/"plan.py")
    prior = module("prior", "local/firefox-reliability-set/stage.py")
    prior.stage(root)
    subprocess.run(["patch", "-p1", "-i", here/"cancel.diff"], cwd=root, check=True)
    matrix = root / prior.matrix
    for src in (here/"compile.sh", here/"stall.py", here/"controls.sh",
                Path("local/firefox-bind-proof/budget.cpp"),
                Path("local/firefox-property-check/worker-test.cpp")):
        (root/src.name).write_bytes(src.read_bytes())
    windows = Path("local/firefox-batch-only/windows.c").read_text()
    (root/"windows.c").write_text(windows.replace("#undef xcb_query_tree", """#undef xcb_query_tree
static XTarget *x_bind(XTarget *x, const char *title, gboolean batch) {
    return x_finish(x_select(x, title, batch), title, batch);
}"""))
    for i, order in enumerate((*schedule.pairs, schedule.controls)):
        text = (matrix/"trials.sh").read_text()
        text = text[:text.index('pairs=')] + 'export MD_LINUX_FOCUS=1 MD_LINUX_FOCUS_TRACE=1\n' + text[text.index('for pair in $pairs;'):]
        text = text.replace("for pair in $pairs;", f"""for entry in {order};""").replace(
            '    if test "$DIAGNOSTIC"', '''    export TEST_CANCEL="${entry%%:*}"
    echo OBS candidate "$TEST_CANCEL"
    pair="${entry#*:}"
    if test "$DIAGNOSTIC"''')
        (root/f"guest{i}").write_text(text)
    (matrix/"trials.sh").write_bytes((here/"controls.sh").read_bytes())

if __name__ == "__main__":
    stage(Path(sys.argv[1]).resolve())
