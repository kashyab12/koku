"""Adapt the private windows-delta harness. Run once after prepare.sh."""
from pathlib import Path

def edit(file, pairs):
    path = Path(file)
    text = path.read_text()
    for old, new in pairs:
        assert old in text, old
        text = text.replace(old, new)
    path.write_text(text)

edit("bench.cpp", [
    ("static int presses;", """static int presses, edits;"""),
    ("    if (msg == WM_COMMAND && (", """    if (msg == WM_COMMAND && LOWORD(a) == 11 && HIWORD(a) == EN_CHANGE)
        ++edits;
    if (msg == WM_APP + 5)
        return edits;
    if (msg == WM_COMMAND && ("""),
    ("    ShowWindow(root, SW_SHOWNOACTIVATE);", """    edits = 0;
    ShowWindow(root, SW_SHOWNOACTIVATE);"""),
    (r'printf("[\"%s\",%d]\n", value, int(SendMessageW(root, WM_APP, 0, 0)));',
     r'''printf("[\"%s\",%d,%d]\n", value, int(SendMessageW(root, WM_APP, 0, 0)),
                   int(SendMessageW(root, WM_APP + 5, 0, 0)));'''),
])
for file in ["Wpf.cs", "Proof.cs"]:
    edit(file, [
        ("int clicks = 0;", """int clicks = 0, edits = 0;
        box.TextChanged += delegate { ++edits; };"""),
        ('+ clicks + "]"', '+ clicks + "," + edits + "]"'),
    ])
edit("run.mjs", [
    ('["seed", 0]', '["seed", 0, 0]'),
    ('wpf ? 4 : negative', 'wpf ? (process.env.VARIANT === "legacy" ? 4 : 20) : negative'),
    ('[value, before[1]] : [wpf ? "clicked" : before[0], before[1] + 1]',
     '''[value, before[1], before[2] + 1] :
                [wpf ? "clicked" : before[0], before[1] + 1,
                 before[2] + Number(!!wpf && before[0] !== "clicked")]'''),
    ('prepare_us"', 'prepare_us,order"'),
    ('us(prepared - start),', 'us(prepared - start), position + 1,'),
    ('const md = child(', 'const opening = process.hrtime.bigint();\n  const md = child('),
    ('const home = resolve(desk);','log("adapter ready ms " + Number(process.hrtime.bigint()-opening)/1e6);\n  const home = resolve(desk);'),
    ('const server = child(', 'const starting = process.hrtime.bigint();\n  const server = child('),
    ('const replies = lines(socket);','log("server connected ms " + Number(process.hrtime.bigint()-starting)/1e6);\n  const replies = lines(socket);'),
])
for file in ["worker.mjs", "diagnostic.mjs"]:
    edit(file, [
        ('"delta",', '"delta", "action",'),
        ('child("./worker.exe", [])', 'child(folder === "action" ? "./paired.exe" : "./worker.exe", [])'),
        ('[text, clicks]', '[text, clicks, changes]'),
        ('clicks = 0;', 'clicks = 0, changes = 0, wire = 0;'),
        ('const receipt =', 'wire += 8 + body.length + h.length + h.readUInt32LE(24);\n    const receipt ='),
        ('const idle = await usage();', 'const idle = await usage();\n  wire = 0;'),
        ('text = to;', 'changes++;\n      text = to;'),
        ('const end = await usage();', 'const end = await usage();\n  const pipeBytes = wire;'),
        ('end, clicks }', 'end, clicks, changes, pipeBytes }'),
        ('await call(7, Buffer.alloc(0));','''await call(6, step(await tree(), true, "wrong", "clicked"), 0);
  await check();
  // A presence postcondition and a different selector must still be probed.
  for (const post of [entry(null), cat(str("button"), str("Add"), str(null))]) {
    const request = step(await tree(), true, text, "ignored");
    await call(6, cat(request.subarray(0, -entry("ignored").length), post), -1);
    await check();
  }
  await call(7, Buffer.alloc(0));'''),
    ])
edit("race.mjs", [('["seed", 0]', '["seed", 0, 0]')])
edit("nested.cmd", [('(delta)', '(action)')])
