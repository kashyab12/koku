const {createHash} = require('crypto')
const hash = b => createHash('sha256').update(b).digest('hex')
const equal = (a,b) => JSON.stringify(a) === JSON.stringify(b)

// One book per pinned pair. All fields of a grant are primitive.
module.exports = function book(session, snapshot, read, now = () => performance.now()) {
  const seen = new Set()
  let epoch = 0
  function issue(input) {
    const grant = Object.freeze({...input})
    const baseline = JSON.stringify(snapshot())
    const start = epoch, deadline = now()+60000
    const before = read()
    const matches = () => {
      const state = snapshot(), live = state.live
      return state.focused && state.editor && state.group && state.selection.length === 1 &&
        equal(state.tabs,[[true,true,grant.dirty],[true,false,true]]) &&
        equal(live,[[[true,grant.version,grant.dirty,grant.before]],
          [[true,grant.peerVersion,true,grant.peer]]]) &&
        JSON.stringify(state) === baseline && start === epoch &&
        read().every((bytes,i) => bytes.equals(before[i])) && now() < deadline
    }
    if (grant.session !== session || grant.target !== 'A/coast-archive.log' ||
        grant.tab !== 'pinned-A' || grant.sibling !== 'B/coast-archive.log' ||
        !/^[a-f0-9]{32}$/.test(grant.id) || seen.has(grant.id) ||
        !Number.isSafeInteger(grant.version) || !Number.isSafeInteger(grant.peerVersion) ||
        typeof grant.dirty !== 'boolean' || before.length !== 4 ||
        !equal(before.map(hash),[grant.before,grant.peer,grant.disk,grant.peerDisk]) ||
        !matches()) throw Error('invalid approval')
    if (grant.op === 'edit') {
      if (![12000,29000,43001].includes(grant.line) || grant.text !== '[checked '+grant.line+'] ' ||
          snapshot().ranges.some(([a,b]) => a <= grant.line && grant.line <= b)) throw Error('edit')
      const lines = before[0].toString().split('\n')
      if (!lines[grant.line] || lines[grant.line].startsWith('[')) throw Error('line')
      lines[grant.line] = grant.text + lines[grant.line]
      if (hash(lines.join('\n')) !== grant.after) throw Error('postimage')
    } else if (grant.op !== 'save' || !grant.dirty || grant.after !== grant.before ||
               grant.line !== null || grant.text !== '') throw Error('save')
    seen.add(grant.id)
    let spent = false
    return async function use(frame,invoke) {
      if (spent) return 'refused'
      spent = true
      if (!equal(frame,grant) || !matches()) return 'refused'
      epoch++
      return await invoke(grant) === true ? 'acknowledged' : 'unknown'
    }
  }
  return {issue,invalidate:() => { epoch++ }}
}
