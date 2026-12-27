const test = require('node:test')
const assert = require('node:assert/strict')
const book = require('./permit')
const hash = b => require('crypto').createHash('sha256').update(b).digest('hex')
function fixture() {
  const buffers = ['\n'.repeat(12000)+'word','peer','disk','protected'].map(x => Buffer.from(x))
  const [before,peer,disk,peerDisk] = buffers.map(hash)
  const grant = {session:'session',target:'A/coast-archive.log',tab:'pinned-A',
    sibling:'B/coast-archive.log',id:'1'.repeat(32),version:7,peerVersion:9,
    before,after:before,peer,disk,peerDisk,dirty:true,op:'save',line:null,text:''}
  const state = {focused:true,editor:true,group:true,selection:[0],ranges:[[0,10]],
    tabs:[[true,true,true],[true,false,true]],live:[[[true,7,true,before]],[[true,9,true,peer]]]}
  let clock = 0
  return {grant,state,buffers,expire:() => clock+=60000,
    ...book('session',() => state,() => buffers.map(b => Buffer.from(b)),() => clock)}
}
for (const field of Object.keys(fixture().grant)) {
  test('reject changed '+field+' and burn ticket',async () => {
    const {grant,issue} = fixture()
    const use = issue(grant)
    const copy = {...grant}
    grant[field]='changed'
    assert.equal(await use(grant,assert.fail),'refused')
    assert.equal(await use(copy,assert.fail),'refused')
  })
}
for (const mutate of [
  f => f.state.live[0][0][1]++,
  f => f.state.tabs[0][0]=false,
  f => f.state.editor=false,
  f => f.state.live[1][0][0]=false,
  f => f.state.selection[0]++,
  f => f.state.focused=false,
  f => f.invalidate(),
  f => f.expire(),
  ...[0,1,2,3].map(i => f => f.buffers[i][0]++)
]) test(String(mutate),async () => {
  const f = fixture(), use = f.issue(f.grant)
  mutate(f)
  assert.equal(await use(f.grant,assert.fail),'refused')
})
test('unknown and concurrent consumption',async () => {
  const f = fixture(), use = f.issue(f.grant)
  const pending = use(f.grant,async g => { assert.ok(Object.isFrozen(g)); return false })
  assert.equal(await use(f.grant,assert.fail),'refused')
  assert.equal(await pending,'unknown')
  assert.throws(() => f.issue(f.grant))
})
test('separate edit invalidates unused save',async () => {
  const f = fixture(), old = f.issue(f.grant)
  const edit = {...f.grant,id:'2'.repeat(32),op:'edit',line:12000,text:'[checked 12000] ',
    after:hash('\n'.repeat(12000)+'[checked 12000] word')}
  assert.throws(() => f.issue({...edit,after:edit.before}))
  assert.equal(await f.issue(edit)(edit,() => true),'acknowledged')
  assert.equal(await old(f.grant,assert.fail),'refused')
})
