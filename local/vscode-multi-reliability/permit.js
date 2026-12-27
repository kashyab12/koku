const {createHash} = require('crypto')
const hash = b => createHash('sha256').update(b).digest('hex')
const equal = (a,b) => JSON.stringify(a) === JSON.stringify(b)
const images = ['liveA','liveB','diskA','diskB']

module.exports = function book(session, snapshot, read, now = () => performance.now(), log) {
  const seen = new Set()
  let epoch = 0
  function record(kind, detail, id=null, start=null) {
    if (log) log.push({seq:log.length+1,kind,detail,id,start,epoch})
  }
  function issue(input) {
    const grant = Object.freeze({...input})
    const baseline = JSON.stringify(snapshot())
    const start = epoch, deadline = now()+60000
    const before = read()
    let phase = 'issue'
    const note = (kind,detail) => record(kind,detail,grant.id,start)
    function fail(label) {
      note(phase,label)
      return false
    }
    function invalid(label,message='invalid approval') {
      fail(label)
      throw Error(message)
    }
    const matches = () => {
      const state = snapshot(), live = state.live
      if (!state.focused) return fail('focused')
      if (!state.editor) return fail('editor')
      if (!state.group) return fail('group')
      if (state.selection.length !== 1) return fail('selection')
      if (!equal(state.tabs,[[true,true,grant.dirty],[true,false,true]])) return fail('tabs')
      if (!equal(live,[[[true,grant.version,grant.dirty,grant.before]],
          [[true,grant.peerVersion,true,grant.peer]]])) return fail('live')
      if (JSON.stringify(state) !== baseline) return fail('snapshot')
      if (start !== epoch) return fail('epoch')
      if (!read().every((bytes,i) => bytes.equals(before[i]) || fail(images[i]))) return false
      return now() < deadline || fail('deadline')
    }
    if (grant.session !== session) invalid('session')
    if (grant.target !== 'A/coast-archive.log') invalid('target')
    if (grant.tab !== 'pinned-A') invalid('tab')
    if (grant.sibling !== 'B/coast-archive.log') invalid('sibling')
    if (!/^[a-f0-9]{32}$/.test(grant.id)) invalid('id')
    if (seen.has(grant.id)) invalid('duplicate')
    if (!Number.isSafeInteger(grant.version)) invalid('version')
    if (!Number.isSafeInteger(grant.peerVersion)) invalid('peerVersion')
    if (typeof grant.dirty !== 'boolean') invalid('dirty')
    if (before.length !== 4) invalid('count')
    if (!equal(before.map(hash),[grant.before,grant.peer,grant.disk,grant.peerDisk])) invalid('hashes')
    if (!matches()) throw Error('invalid approval')
    if (grant.op === 'edit') {
      if (![12000,29000,43001].includes(grant.line)) invalid('position','edit')
      if (grant.text !== '[checked '+grant.line+'] ') invalid('text','edit')
      if (snapshot().ranges.some(([a,b]) => a <= grant.line && grant.line <= b)) invalid('visible','edit')
      const lines = before[0].toString().split('\n')
      if (!lines[grant.line]) invalid('missing','line')
      if (lines[grant.line].startsWith('[')) invalid('prefix','line')
      lines[grant.line] = grant.text + lines[grant.line]
      if (hash(lines.join('\n')) !== grant.after) invalid('postimage','postimage')
    } else {
      if (grant.op !== 'save') invalid('operation','save')
      if (!grant.dirty) invalid('clean','save')
      if (grant.after !== grant.before) invalid('saveHash','save')
      if (grant.line !== null) invalid('saveLine','save')
      if (grant.text !== '') invalid('saveText','save')
    }
    seen.add(grant.id)
    note('issued',grant.op)
    phase = 'refused'
    let spent = false
    return async function use(frame,invoke) {
      if (spent) { fail('spent'); return 'refused' }
      spent = true
      if (!(equal(frame,grant) || fail('frame')) || !matches()) return 'refused'
      epoch++
      note('consume',grant.op)
      return await invoke(grant) === true ? 'acknowledged' : 'unknown'
    }
  }
  return {issue,invalidate:detail => { epoch++; record('invalidate',detail) }}
}
