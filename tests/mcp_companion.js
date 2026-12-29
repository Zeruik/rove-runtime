// SPDX-License-Identifier: MIT
// Run from the extracted kit only. Test the unchanged packaged Node client.
'use strict';
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {Client,launch} = require('./examples/observation_client.js');

async function probe(alias, wsl) {
    const child = wsl ? spawn('wsl.exe', ['-d','Ubuntu-demo','--','python3','-I','-B','-S',
        'tools/observation_mcp.py',alias], {shell:false, windowsHide:true}) : launch(alias);
    const c = new Client(child);
    try {
        assert(await c.open());
        const results = {};
        for (const kind of ['temperature','humidity']) results[kind] = await c.read(kind,16);
        // End input without waiting for either reply. Drain both before checking process exit.
        const ids = [++c.seq, ++c.seq];
        child.stdin.end(ids.map((id,i) => c.packet('tools/call', {name:'rove_coverage',
            arguments:{kind:Object.keys(results)[i]}},id)).join(''));
        for (const [i,id] of ids.entries()) {
            const msg = await c.receive();
            assert.equal(msg.id,id);
            assert.deepEqual(msg.result.structuredContent,Object.values(results)[i].coverage);
        }
        return {protocol:c.negotiated,results};
    } finally { await c.close(); }
}

async function main() {
    assert.equal(process.platform,'win32');
    const out = {node:process.version};
    for (const alias of ['room','h5']) {
        out[alias] = await probe(alias,false);
        assert.deepEqual(await probe(alias,true),out[alias]);
    }
    console.log(JSON.stringify(out));
}
main().catch(err => {console.error(err.message); process.exitCode = 1;});
