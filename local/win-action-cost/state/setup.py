from pathlib import Path
def change(file, pairs):
    p=Path(file)
    text=p.read_text()
    for old,new in pairs:
        assert old in text,old
        text=text.replace(old,new)
    p.write_text(text)
change('worker.mjs', [('"action", "subtree"', '"action", "state", "subtree"'),
    ('folder === "action" ?', '["action","state"].includes(folder) ?'),
    ('i < 6;', 'i < 10;'),
    ('assert(gen > 0n);','''if (process.env.LARGE)
      assert.equal(nodes.filter(n => n.role === "listitem").length, 256);
    assert(gen > 0n);''')])
change('run.mjs', [('return {};','''if (process.env.LARGE)
        assert.equal(tree.filter(n => n.role === "listitem").length, 256);
      return {};'''),
    ('const reply = JSON.parse(await next(replies));','''const line = await next(replies);
    wireBytes += Buffer.byteLength(line)+1;
    const reply = JSON.parse(line);'''),
    ('  async function cua(', '  let wireBytes = 0;\n  async function cua('),
    ('    socket.write(', '    wireBytes += Buffer.byteLength(JSON.stringify({ method: "call", name, args: { ...target, ...args } }))+1;\n    socket.write('),
    ('const initial = await usage();','wireBytes = 0;\n    const initial = await usage();'),
    ('log(task + " " + JSON.stringify(expected));','log(task + " " + JSON.stringify(expected) + " cuaBytes " + wireBytes);'),
    ('pair < (wpf ? (process.env.VARIANT === "legacy" ? 4 : 20) : negative ? 4 : run ? 20 : 60);','pair < (negative ? 4 : 10);')])
change('Wpf.cs',[('        window.ContentRendered', '''        if (Environment.GetEnvironmentVariable("LARGE") == "1") {
            var list = new ListBox { Height = 98 };
            VirtualizingStackPanel.SetIsVirtualizing(list, false);
            for (int i=0;i<256;i++) list.Items.Add(new ListBoxItem { Content = "row" + i });
            ((StackPanel)window.Content).Children.Add(list);
        }
        window.ContentRendered''')])
for file in ['exercise.cmd','pair.cmd']:
    change(file,[('if "%3"=="wpf"', 'if "%3"=="large" set "LARGE=1"\nif "%3"=="large" set "BENCH_WPF=1"\nif "%3"=="wpf"')])
change('nested.cmd',[('(action)','(state)')])
change('run.mjs',[('const order = pair % 2','const order = process.env.LARGE ? ["md"] : pair % 2'),
 ('of ["mako", "cua"].entries()', 'of (process.env.LARGE ? ["mako"] : ["mako", "cua"]).entries()')])
import sys
if "broad" not in sys.argv:
    change("run.mjs", [("negative ? 4 : 10","process.env.LARGE ? 2 : negative ? 4 : 10")])
    change("worker.mjs", [("i < 10;", "i < (process.env.LARGE ? 2 : 10);")])
