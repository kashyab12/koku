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
  const observer = require('./observer')(v,paths,expected)
  const snapshot = observer.snapshot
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
    observer.pin(docs,editor)
    if (profile === 'participant') {
      s.onWillSaveTextDocument(e => {
        if (e.document !== docs[0]) return
        const end = e.document.positionAt(e.document.getText().length)
        e.waitUntil(Promise.resolve([v.TextEdit.insert(end,'participant-only tail\n')]))
      })
    }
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
    if (!['control','participant','loss'].includes(profile)) throw Error('profile')
    publish('before',{...snapshot(),...ticket.status()})
    await until(() => fs.existsSync(home+'/commit'))
    await ticket.commit(profile === 'loss')
    await until(() => observer.saved() && !docs[0].isDirty &&
      w.tabGroups.activeTabGroup.activeTab?.isDirty === false)
    publish('after',{...snapshot(),...ticket.status()})
    await until(() => fs.existsSync(home+'/resample'))
    publish('final',{...snapshot(),...ticket.status()})
  } catch (e) {
    ticket?.revoke()
    publish('failure',{...snapshot(),...ticket?.status(),error:e.name})
  }
}
