import {spawnSync} from 'node:child_process'
import {renameSync} from 'node:fs'
import {strict as assert} from 'node:assert'

const dir = process.argv[2]
const tree = '[{"role":"label","name":"op"}]'
const request = (method,id,params) => JSON.stringify({jsonrpc:'2.0',method,id,params})+'\n'
const init = request('initialize',1,{protocolVersion:'2025-11-25',clientInfo:{name:'fixture',version:'1'},capabilities:{}})
const ready = request('notifications/initialized')
const list = request('tools/list',2)
const call = (id,args={}) => request('tools/call',id,{name:'observe_tree',arguments:args})
const base = init+ready+list
function run(exe,args,input='',exit=0){
    const r=spawnSync(dir+'/'+exe,args,{input,encoding:'utf8',timeout:12000,env:{MD_ADAPTER:'/nonexistent'}})
    assert.equal(r.status,exit,r.error?.message || r.stderr)
    return r.stdout
}
function tests(){
    assert.equal(run('koku',['observe']),tree+'\n')
    for(const args of [[],['unknown'],['observe','42'],['observe','/other']])
        assert.equal(run('koku',args,'',2),'')
    const mcp=(input,exit)=>run('koku',['mcp'],input,exit).trim().split('\n').filter(Boolean).map(JSON.parse)
    const id='x"\n\\\u0000💧'
    const rows=mcp(init+call(3)+ready+list+request('ping',id)+call(4)+call(5)+request('notifications/cancelled',undefined,{requestId:5}))
    assert.equal(rows.length,6)
    assert.deepEqual(rows[0].result.capabilities,{tools:{}})
    assert.equal(rows[1].error.code,-32600)
    assert.deepEqual(rows[2].result.tools.map(x=>x.name),['observe_tree'])
    const [observer] = rows[2].result.tools
    assert.equal(observer.annotations.readOnlyHint,true)
    assert.deepEqual(observer.inputSchema,{type:'object',properties:{},additionalProperties:false})
    assert.equal(rows[3].id,id)
    for(const r of rows.slice(4)) assert.equal(r.result.content[0].text,tree)
    const bad=['{\n','[]\n',request('run',5),request('tools/call',6,{}),call(7,{pid:42}),call(8,{worker:'/other'}),call(9,null),call(10,[]),call(11).replace('"arguments":','"arguments":{},"argum\\u0065nts":'),init,request('tools/call',12,{name:'run'})]
    assert.deepEqual(mcp('{}\n'+request('initialize',1,{})).map(x=>x.error.code),[-32600,-32602])
    assert.equal(mcp(request("ping",99).trim().padEnd(16384)+"\n")[0].id,99)
    const rejected=mcp(base+bad.join('')+call(13))
    assert.deepEqual(rejected.slice(2,-1).map(x=>x.error.code),[-32700,-32600,-32601,-32602,-32602,-32602,-32602,-32602,-32600,-32600,-32602])
    assert.equal(rejected.at(-1).id,13)
    assert.deepEqual(mcp(' '.repeat(16385)+'\n'+base,1),[])
    assert.deepEqual(mcp(init.trim(),1),[])
    assert.equal(mcp('['.repeat(80)+']'.repeat(80)+'\n')[0].error.code,-32700)
    const extra = [
        request('tools/call',13,{name:'observe_tree',pid:42}),
        request('tools/call',14,{name:'observe_tree',_meta:1}),
        request('tools/list',15,{worker:'no'}),
        request('tools/call',16),
        call(17).replace('"id"', '"result":{},"id"'),
        request('ping',null),
    ]
    assert.deepEqual(mcp(base+extra.join('')).slice(2).map(r=>r.error.code),
        [-32602,-32602,-32602,-32602,-32600,-32600])
    assert.equal(mcp(init+request('notifications/initialized',undefined,{bad:true})+call(3))[1].error.code,-32600)
    const fixture=dir+'/md_fake.so'
    renameSync(fixture,fixture+'.away')
    try {
        const failed=mcp(base+call(3)+call(4),1)
        assert.equal(failed.length,3)
        assert.equal(failed[2].result.isError,true)
    } finally {renameSync(fixture+'.away',fixture)}
    console.log('PASS arguments, CLI, initialization, discovery, ping, repeated reads, invalid requests, framing, terminal worker failure')
}

tests()
