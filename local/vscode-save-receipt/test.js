const assert = require('node:assert/strict')
const test = require('node:test')
const fixture = require('./permit')
const yes = 'save generated A once'

function world(result = () => true) {
  class TabInputText { constructor(uri) { this.uri = uri } }
  const ids = ['file:///A/test.log','file:///B/test.log']
  const calls = []
  const docs = ids.map((id,i) => ({
    uri:{scheme:'file',toString:() => id},version:2,isClosed:false,isDirty:true,
    getText:() => 'same\n'+i, save() { calls.push(this); return result() }
  }))
  const tabs = docs.map((d,i) => ({
    input:new TabInputText(d.uri),isActive:i === 0,isDirty:true
  }))
  const group = {tabs,activeTab:tabs[0]}
  const editor = {document:docs[0],selections:[{anchor:{line:0,character:1},active:{line:0,character:1}}]}
  const w = {state:{focused:true},activeTextEditor:editor,visibleTextEditors:[editor],
    tabGroups:{all:[group],activeTabGroup:group}}
  const s = {textDocuments:[...docs]}, clock = {ms:0}
  const grant = fixture({TabInputText,window:w,workspace:s}, docs, ids,
    docs.map(d => Buffer.from(d.getText())), () => clock.ms)
  return {grant,docs,calls,group,w,s,editor,clock}
}

for (const [what,alter] of Object.entries({
  replacement:({docs,s,editor}) => { editor.document = s.textDocuments[0] = {...docs[0]} },
  'same URI new tab':({group:g}) => { g.activeTab = g.tabs[0] = {...g.tabs[0]} },
  'wrong URI':({docs}) => { docs[0].uri = docs[1].uri },
  'changed version only':({docs}) => docs[0].version++,
  'changed hidden byte':({docs}) => { docs[0].getText = () => 'same\n1' },
  'other twin changed':({docs}) => docs[1].version++,
  'extra document':({s}) => s.textDocuments.push({...s.textDocuments[0]}),
  'extra group':({w}) => w.tabGroups.all.push({}),
  'extra tab':({group}) => group.tabs.push(group.tabs[0]),
  'selected B':({group}) => { group.activeTab = group.tabs[1] },
  'active B':({editor,docs}) => { editor.document = docs[1] },
  'selection changed':({editor}) => editor.selections[0].active.character++,
  'lost focus':({w}) => { w.state.focused = false },
  'expired':({clock}) => { clock.ms = 60000 },
  'closed':({docs}) => { docs[0].isClosed = true },
  'cancel before dispatch':({grant}) => grant.revoke(),
  'observer throws':({docs}) => { docs[1].getText = () => { throw Error() } }
})) test(what, async () => {
  const f = world()
  assert.equal(f.grant.approve(yes),true)
  alter(f)
  await f.grant.commit()
  assert.equal(f.grant.status().state,'refused')
  assert.equal(await f.grant.commit(),'spent')
  assert.deepEqual(f.calls,[])
})

test('approval cannot be redirected or reissued', async () => {
  const f = world()
  assert.equal(f.grant.approve('save generated B once'),false)
  assert.equal(f.grant.approve(yes),false)
  assert.equal(await f.grant.commit(),'spent')
  assert.deepEqual(f.calls,[])
})

for (const [name,result] of Object.entries({
  success:() => true, cancellation:() => false, thrown:() => { throw Error() },
  rejected:() => Promise.reject(Error()), lost:() => new Promise(() => {})
})) test(name, async () => {
  const {grant,docs,calls} = world(result)
  assert.ok(grant.approve(yes))
  const receipt = grant.commit()
  assert.equal(calls.length,1)
  assert.equal(calls[0],docs[0])
  assert.equal(await grant.commit(),'spent')
  grant.revoke()
  if (name !== 'lost') await receipt
  assert.equal(grant.status().state,name === 'success' ? 'acknowledged' : 'unknown')
  assert.equal(await grant.commit(),'spent')
  assert.equal(calls.length,1)
})

test('discarded true receipt stays unknown across duplicate requests', async () => {
  let deliver
  const pending = new Promise(resolve => { deliver = resolve })
  const {grant,docs,calls} = world(() => pending)
  assert.ok(grant.approve(yes))
  const request = grant.commit(true)
  assert.equal(await grant.commit(),'spent')
  assert.equal(await request,'unknown')
  deliver(true)
  await pending
  assert.equal(await grant.commit(),'spent')
  assert.equal(grant.approve(yes),false)
  assert.deepEqual(grant.status(),{state:'unknown',called:true,invocations:1})
  assert.deepEqual(calls,[docs[0]])
})

test('synchronous reentry during invocation is spent', async () => {
  let duplicate
  const {grant,calls} = world(() => {
    duplicate = grant.commit()
    return true
  })
  assert.ok(grant.approve(yes))
  assert.equal(await grant.commit(),'acknowledged')
  assert.equal(await duplicate,'spent')
  assert.equal(calls.length,1)
  assert.equal(grant.status().invocations,1)
})
