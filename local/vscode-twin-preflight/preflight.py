"""Run from b5c151e root with python3 -B. Nothing is built in the checkout."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0,str(Path("local/vscode-twin-editors").resolve()))
import twin


def stage(root, boot):
    script = twin.stage(root,"boot5")
    subprocess.run(["patch","-sf","-F0","-p1"],cwd=root,check=True,
                   input=(here/"diagnostic.diff").read_bytes())
    if boot != "first":
        subprocess.run(["patch","-sf","-F0","-p1"],cwd=root,check=True,
                       input=(here/(boot+".diff")).read_bytes())
    x = (root/"platform/linux/x11.c").read_text()
    d = (root/"platform/linux/driver.c").read_text()
    if any(word in x+d for word in ('xcb_send_event', '"DoAction"', '"SetTextContents"', '"InsertText"', 'VS emit')):
        raise ValueError("unexpected backend")
    if 'g_printerr("VS STOP_BEFORE_KEY %lu %s\\n", gen, chord);\n    return MD_REFUSED;' not in x:
        raise ValueError("missing terminal refusal")
    return (script[:script.index('version=')] +
            script[script.index("curl -qfsSL https://vscode"):script.index('docker cp "$tmp/smoke')] +
            script[script.index('docker cp "$tmp/code'):script.index('docker cp "$tmp/cua')] +
            script[script.index('COPYFILE_DISABLE='):].replace('"$here/find.c" ', '').replace(
                'worker-test.cpp editor-test.c identity-test.c ',''))


if __name__ == "__main__":
    if sys.argv[1:] not in (["first"],["pinned"]):
        raise SystemExit("choose first or pinned")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ,CONTROL_CASE="ledger",DIAGNOSTIC="0")
        env.pop("STUDY_DRIFT",None)
        subprocess.run(["sh","-c",stage(Path(tmp),sys.argv[1])],cwd=tmp,env=env,check=True)
