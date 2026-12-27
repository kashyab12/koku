const test = require('node:test')
const assert = require('node:assert/strict')
const book = require('./permit')
const hash = b => require('crypto').createHash('sha256').update(b).digest('hex')
function fixture(factory=book,log) {
  const buffers = ['\n'.repeat(12000)+'word','peer','disk','protected'].map(x => Buffer.from(x))
  const [before,peer,disk,peerDisk] = buffers.map(hash)
  const grant = {session:'session',target:'A/coast-archive.log',tab:'pinned-A',
    sibling:'B/coast-archive.log',id:'1'.repeat(32),version:7,peerVersion:9,
    before,after:before,peer,disk,peerDisk,dirty:true,op:'save',line:null,text:''}
  const state = {focused:true,editor:true,group:true,selection:[0],ranges:[[0,10]],
    tabs:[[true,true,true],[true,false,true]],live:[[[true,7,true,before]],[[true,9,true,peer]]]}
  let clock = 0
  return {grant,state,buffers,expire:() => clock+=60000,
    ...factory('session',() => state,() => buffers.map(b => Buffer.from(b)),() => clock,log)}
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

const original = require('./original')
const invalidations = ['active','window','selection','tabs','groups','close',
  ['document',0,7,false,0],['document',1,9,true,1]]
const cases = [
  ...invalidations.map(event => ['epoch',f => f.invalidate(event),event]),
  ['focused',f => f.state.focused=false],
  ['editor',f => f.state.editor=false],
  ['group',f => f.state.group=false],
  ['selection',f => f.state.selection=[]],
  ['tabs',f => f.state.tabs[1][2]=false],
  ['live',f => f.state.live[0][0][1]++],
  ['live',f => f.state.live[1][0][0]=false],
  ['snapshot',f => f.state.selection[0]++],
  ['snapshot',f => f.state.ranges[0][1]++],
  ['snapshot',f => f.state.events=['save']],
  ['deadline',f => f.expire()],
  ['frame',f => f.grant.id='2'.repeat(32)],
  ['focused',f => { f.state.focused=false; f.state.group=false; f.expire() }],
  ...['liveA','liveB','diskA','diskB'].map((label,i) => [label,f => f.buffers[i][0]++]),
  ['acknowledged',()=>{}],['unknown',()=>{}]
]
for (const [index,[label,change,event]] of cases.entries()) {
  test('paired '+index+' '+label+' '+JSON.stringify(event),async () => {
    async function run(factory,log) {
      const f = fixture(factory,log), use = f.issue(f.grant), saved = {...f.grant}
      let calls = 0
      const invoke = () => { calls++; return label!=='unknown' }
      change(f)
      return [await use(f.grant,invoke),await use(saved,invoke),calls]
    }
    const log = [], expected = await run(original)
    assert.deepEqual(await run(book),expected)
    assert.deepEqual(await run(book,log),expected)
    const dispatched = ['acknowledged','unknown'].includes(label)
    assert.deepEqual(expected,[dispatched?label:'refused','refused',Number(dispatched)])
    assert.equal(log.at(-1).detail,'spent')
    const decision = log.at(-2)
    assert.equal(decision.kind,dispatched?'consume':'refused')
    assert.equal(decision.detail,dispatched?'save':label)
    assert.equal(decision.start,0)
    assert.equal(decision.epoch,Number(!!event || dispatched))
    if (event) assert.deepEqual(log[1],{seq:2,kind:'invalidate',detail:event,id:null,start:null,epoch:1})
  })
}
const authorize = require('./readback')
test('observer is scoped, independent and one shot after edit refusal',async () => {
  const session = 'session', f = fixture()
  const ticket = {id:'3'.repeat(32),session,op:'read-on-refusal',target:f.grant.target,sibling:f.grant.sibling}
  const paths = [ticket.target,ticket.sibling].map(x=>'/fixture/'+x)
  const docs = paths.map((fileName,i)=>({fileName,getText:()=>f.buffers[i].toString()}))
  let reads = 0
  const permit = t => authorize(t,session,paths,docs,()=>f.state,p=>{ reads++; return f.buffers[2+paths.indexOf(p)] })
  for (const field of Object.keys(ticket)) assert.throws(permit({...ticket,[field]:'invalid'}))
  assert.throws(permit(f.grant))
  const sample = permit(ticket)
  docs[1].isClosed=true
  assert.throws(permit(ticket))
  docs[1].isClosed=false
  assert.equal(reads,0)
  const edit = {...f.grant,op:'edit',line:12000,text:'[checked 12000] ',
    after:hash('\n'.repeat(12000)+'[checked 12000] word')}
  const use = f.issue(edit)
  f.invalidate('tabs')
  assert.equal(await use(edit,assert.fail),'refused')
  assert.deepEqual(sample(),{state:f.state,bytes:f.buffers,id:ticket.id})
  assert.throws(sample)
  assert.equal(await use(edit,assert.fail),'refused')
  assert.equal(reads,2)
})
