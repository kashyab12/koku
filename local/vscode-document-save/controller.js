const v = require('vscode'), fs = require('fs')
const home = process.env.HOME
function publish(name,value) {
  fs.writeFileSync(home+'/pending',JSON.stringify(value))
  fs.renameSync(home+'/pending',home+'/'+name)
}
const tick = () => new Promise(resolve => setTimeout(resolve,100))
async function until(check) {
  const end = performance.now()+30000
  while (!check()) {
    if (performance.now() > end) throw Error('observation timeout')
    await tick()
  }
}
exports.activate = async function () {
  if (process.platform !== 'linux' || process.arch !== 'arm64' ||
      !fs.existsSync('/work/disposable') || !/^\/tmp\/tmp\.[a-zA-Z0-9]+$/.test(home)) return
  const profile = process.env.PROFILE
  const paths = ['A','B'].map(side => home+'/'+side+'/coast-archive.log')
  const expected = ['A','B'].map(side => fs.readFileSync(home+'/expected'+side))
  const snapshot = require('./observer')(v,paths)
  const w = v.window, s = v.workspace
  let ticket
  try {
    const docs = []
    for (const path of paths) docs.push(await s.openTextDocument(v.Uri.file(path)))
    const show = d => w.showTextDocument(d,{preview:false,preserveFocus:false})
    await show(docs[1])
    const editor = await show(docs[0])
    const zero = new v.Position(0,0)
    if (!docs.every((d,i) => !d.isDirty && d.version === 1 &&
        Buffer.from(d.getText()).equals(expected[i].subarray(1))) ||
        !await editor.edit(e => e.insert(zero,'x'))) throw Error('seed A')
    const edit = new v.WorkspaceEdit()
    edit.insert(docs[1].uri,zero,'x')
    if (!await s.applyEdit(edit)) throw Error('seed B')
    await until(() => w.state.focused && w.tabGroups.activeTabGroup.tabs.length === 2 &&
      w.tabGroups.activeTabGroup.tabs.every(t => t.isDirty))
    ticket = require('./permit')(v,docs,paths.map(p => v.Uri.file(p).toString()),expected)
    publish('ready',snapshot())
    await until(() => fs.existsSync(home+'/decision'))
    if (!ticket.approve(fs.readFileSync(home+'/decision','utf8'))) throw Error('approval')
    const invalidate = ticket.revoke
    w.onDidChangeActiveTextEditor(invalidate)
    w.onDidChangeWindowState(e => { if (!e.focused) invalidate() })
    w.onDidChangeTextEditorSelection(invalidate)
    w.tabGroups.onDidChangeTabs(invalidate)
    w.tabGroups.onDidChangeTabGroups(invalidate)
    s.onDidCloseTextDocument(invalidate)
    s.onDidChangeTextDocument(e => { if (docs.includes(e.document)) invalidate() })
    if (profile === 'transfer') await show(docs[1])
    else if (profile === 'version') {
      if (!await editor.edit(e => e.insert(docs[0].positionAt(docs[0].getText().length),'y')))
        throw Error('version')
    } else if (profile !== 'control') throw Error('profile')
    publish('before',{...snapshot(),...ticket.status()})
    await until(() => fs.existsSync(home+'/commit'))
    await ticket.commit()
    if (ticket.status().state === 'acknowledged')
      await until(() => snapshot().events.some(e => e[0] === 'save'))
    publish('after',{...snapshot(),...ticket.status()})
  } catch (e) {
    ticket?.revoke()
    publish('after',{...snapshot(),...ticket?.status(),error:String(e).split(home).join('HOME')})
  }
}
