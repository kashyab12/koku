const v = require('vscode')
const fs = require('fs')
const crypto = require('crypto')
const home = process.env.HOME
const publish = (name, value) => {
  fs.writeFileSync(home + '/tmp-response', JSON.stringify(value))
  fs.renameSync(home + '/tmp-response', home + '/' + name)
}
exports.activate = async function () {
  const w = v.window, space = v.workspace
  const paths = ['A', 'B'].map(side => home + '/' + side + '/coast-archive.log')
  const docs = []
  for (const path of paths) docs.push(await space.openTextDocument(v.Uri.file(path)))
  for (const document of [docs[1], docs[0]]) {
    await w.showTextDocument(document, {preview:false, preserveFocus:false})
  }
  const tabs = () => w.tabGroups.all.flatMap(g => g.tabs)
  const matches = d => tabs().filter(t => t.input instanceof v.TabInputText &&
    t.input.uri.toString() === d.uri.toString())
  const pins = docs.map(d => matches(d)[0])
  const events = []
  const record = (kind,d) => events.push([kind,docs.indexOf(d),d.version])
  space.onDidChangeTextDocument(e => {if (e.contentChanges.length) record('change',e.document)})
  space.onDidSaveTextDocument(d => record('save',d))
  space.onDidCloseTextDocument(d => {if (docs.includes(d)) record('closed',d)})
  const snap = () => ({
    active: docs.indexOf(w.activeTextEditor?.document),
    selected: pins.indexOf(w.tabGroups.activeTabGroup.activeTab),
    count: tabs().length, groups:w.tabGroups.all.length, focused:w.state.focused,
    events, buffers: docs.map((d,i) => ({
      pinned: !d.isClosed && space.textDocuments.includes(d) &&
        d.uri.toString() === v.Uri.file(paths[i]).toString() &&
        matches(d).length === 1 && matches(d)[0] === pins[i],
      active: pins[i]?.isActive, dirty:d.isDirty, version:d.version,
      hash:crypto.createHash('sha256').update(d.getText()).digest('hex')
    }))
  })
  let seq = 0, seeded = false, moved = false, busy = false
  const req = home + '/request'
  fs.watchFile(req,{interval:50},async () => {
    if (busy || !fs.existsSync(req)) return
    const [id,op] = JSON.parse(fs.readFileSync(req))
    if (id !== seq+1) return
    busy = true
    seq++
    try {
      if (op === 'seed' && !seeded && process.env.PROFILE === 'seeded') {
        seeded = true
        const editor = w.activeTextEditor
        const start = snap()
        if (start.active !== 0 || start.selected !== 0 || !start.focused ||
            start.count !== 2 || start.groups !== 1 || start.events.length ||
            !start.buffers.every(b => b.pinned && !b.dirty && b.version === 1) ||
            !(await editor.edit(e => e.insert(new v.Position(0,0), 'x')))) {
          throw Error('seed refused')
        }
      }
      if (op === 'switch' && !moved && w.activeTextEditor?.document === docs[0]) {
        moved = true
        await w.showTextDocument(docs[1], {preview:false,preserveFocus:false})
      }
      publish('answer'+id,snap())
    } catch { publish('answer'+id,{error:true}) }
    finally { busy = false }
  })
  publish('ready',true)
}
