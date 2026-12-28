import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js'
import { strict as assert } from 'node:assert'

const client = new Client({name:'integration',version:'1'})
try {
    await client.connect(new StdioClientTransport({command:process.argv[2],args:['mcp']}))
    await client.ping()
    const {tools} = await client.listTools()
    assert.deepEqual(tools.map(t=>t.name), ['observe_tree'])
    assert.equal(tools[0].annotations.readOnlyHint, true)
    for (let i=0;i<3;i++) {
        const result = await client.callTool({name:'observe_tree',arguments:{}})
        assert.deepEqual(result.content,[{type:'text',text:'[{"role":"label","name":"op"}]'}])
    }
    console.log('PASS SDK handshake, ping, list and three reads')
} finally {
    await client.close()
}
