const crypto = require('crypto')
module.exports = function observe(v, paths) {
  const s = v.workspace, w = v.window, events = []
  function record(type,d) {
    const i = paths.indexOf(d.fileName)
    if (i >= 0) events.push([type,i,d.version])
  }
  s.onDidChangeTextDocument(e => { if (e.contentChanges.length) record('change',e.document) })
  s.onDidSaveTextDocument(d => record('save',d))
  s.onDidCloseTextDocument(d => record('close',d))
  return () => ({
    active:paths.indexOf(w.activeTextEditor?.document.fileName),
    selected:paths.indexOf(w.tabGroups.activeTabGroup.activeTab?.input.uri?.fsPath),
    focused:w.state.focused, events,
    live:paths.map(path => s.textDocuments.filter(d => d.fileName === path).map(d =>
      [d.version,d.isDirty,crypto.createHash('sha256').update(d.getText()).digest('hex')]))
  })
}
