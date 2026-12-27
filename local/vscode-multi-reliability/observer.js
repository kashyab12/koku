const crypto = require('crypto')
const digest = bytes => crypto.createHash('sha256').update(bytes).digest('hex')

module.exports = function observe(v, paths) {
  const s = v.workspace, w = v.window, events = []
  const ids = paths.map(path => v.Uri.file(path).toString())
  let docs, group, tabs, editor
  function record(type,d) {
    const i = paths.indexOf(d.fileName)
    if (i >= 0) events.push([type,i,d.version,docs ? docs[i] === d : null])
  }
  s.onDidChangeTextDocument(e => { if (e.contentChanges.length) record('change',e.document) })
  s.onWillSaveTextDocument(e => record(
    e.reason === v.TextDocumentSaveReason.Manual ? 'manual' : 'automatic',e.document))
  s.onDidSaveTextDocument(d => record('save',d))
  s.onDidCloseTextDocument(d => record('close',d))
  return {
    pin(pair,active) {
      docs = [...pair]
      editor = active
      group = w.tabGroups.activeTabGroup
      tabs = ids.map(id => group.tabs.find(t => t.input.uri?.toString() === id))
    },
    snapshot() {
      if (!docs) return {events}
      const groups = w.tabGroups
      return {
        selection:editor.selections.map(s => [s.anchor.line,s.anchor.character,s.active.line,s.active.character]),
        ranges:editor.visibleRanges.map(r => [r.start.line,r.end.line]),
        focused:w.state.focused,
        editor:w.activeTextEditor === editor && editor.document === docs[0] &&
          w.visibleTextEditors.length === 1 && w.visibleTextEditors[0] === editor,
        group:groups.all.length === 1 && groups.all[0] === group &&
          groups.activeTabGroup === group && group.activeTab === tabs[0] && group.tabs.length === 2,
        tabs:tabs.map((t,i) => t && [group.tabs.includes(t) && t.input instanceof v.TabInputText &&
          t.input.uri.toString() === ids[i], t.isActive, t.isDirty]),
        events,
        live:ids.map((id,i) => s.textDocuments.filter(d => d.uri.toString() === id).map(d => {
          const bytes = Buffer.from(d.getText())
          return [d === docs[i] && !d.isClosed,d.version,d.isDirty,digest(bytes)]
        }))
      }
    }
  }
}
