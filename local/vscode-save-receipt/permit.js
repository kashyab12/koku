// Single-use fixture. No commands, key paths or persistent grant.
module.exports = function fixture(v, docs, uris, data, now = () => performance.now()) {
  const w = v.window, s = v.workspace
  const [a,b] = docs, ids = [...uris], expected = data.map(bytes => Buffer.from(bytes))
  const editor = w.activeTextEditor
  const group = w.tabGroups.activeTabGroup
  const pins = ids.map(id => group.tabs.find(t => t.input.uri?.toString() === id))
  const selection = () => editor.selections.map(({anchor:p,active:q}) =>
    [p.line,p.character,q.line,q.character])
  const initial = JSON.stringify(selection())
  let state = 'new', expires, called = false, invocations = 0
  function valid() {
    return ids.length === 2 && ids[0] !== ids[1] && a !== b &&
      w.state.focused && w.activeTextEditor === editor && editor.document === a &&
      w.visibleTextEditors.length === 1 && w.visibleTextEditors[0] === editor &&
      editor.selections.length === 1 && JSON.stringify(selection()) === initial &&
      w.tabGroups.all.length === 1 && w.tabGroups.all[0] === group &&
      w.tabGroups.activeTabGroup === group && group.tabs.length === 2 &&
      group.activeTab === pins[0] && [a,b].every((d,i) => {
        const tab = pins[i], id = ids[i]
        const live = s.textDocuments.filter(x => x.uri.toString() === id)
        return live.length === 1 && live[0] === d && !d.isClosed && d.isDirty &&
          d.uri.scheme === 'file' && d.version === 2 && tab && group.tabs.includes(tab) &&
          tab.input instanceof v.TabInputText && tab.input.uri.toString() === id &&
          tab.isActive === (i === 0) && tab.isDirty &&
          Buffer.from(d.getText(),'utf8').equals(expected[i])
      })
  }
  function revoke() {
    if (state === 'approved' || state === 'new') state = 'refused'
  }
  return {
    revoke,
    approve(action) {
      if (state !== 'new') { revoke(); return false }
      state = 'refused'
      if (action !== 'save generated A once' || !valid()) return false
      expires = now() + 60000
      state = 'approved'
      return true
    },
    status: () => ({state,called,invocations}),
    async commit(dropReceipt = false) {
      if (state !== 'approved') { revoke(); return 'spent' }
      state = 'refused'
      try {
        if (!valid() || !(now() < expires)) return state
        state = 'unknown'
        called = true
        invocations++
        const receipt = a.save()
        if (dropReceipt) {
          Promise.resolve(receipt).catch(() => {})
          return state
        }
        if (await receipt === true) state = 'acknowledged'
      } catch { /* A thrown dispatch cannot establish non-delivery. */ }
      return state
    }
  }
}
