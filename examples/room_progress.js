// SPDX-License-Identifier: MIT
// Read a fixed session using a Python stdio peer. No filesystem access or shell.
'use strict';
const {Client,VERSION}=require('./observation_client.js');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const path=require('node:path');

async function query(mode,id,peer) {
    assert(['live','closed'].includes(mode) && /^[a-f0-9]{32}$/.test(id));
    const win=process.platform==='win32';
    const args=['-I','-B','-S','examples/room_progress.py',mode,id];
    const c=new Client(peer || spawn(win?'py.exe':'python3',win?['-3',...args]:args,
        {cwd:path.resolve(__dirname,'..'),shell:false,windowsHide:true}));
    try {
        const init=await c.request('initialize',{protocolVersion:VERSION,capabilities:{},
            clientInfo:{name:'room-progress',version:'1'}});
        assert.equal(init.result.protocolVersion,VERSION);
        c.send(c.packet('notifications/initialized',{}));
        const listing=(await c.request('tools/list')).result.tools;
        assert.deepEqual(listing.map(t=>t.name),['rove_progress']);
        assert(listing[0].annotations.readOnlyHint);
        const call=args=>c.request('tools/call',{name:'rove_progress',arguments:args});
        const out={};
        for (const reader of ['ordinary','lagging','humidity']) {
            const {result}=await call({reader});
            assert.equal(result.isError,false);
            const s=result.structuredContent;
            assert.deepEqual(JSON.parse(result.content[0].text),s);
            assert(s.session===id && s.reader===reader && !s.retry && s.current==='unknown');
            out[reader]=s;
        }
        for(const args of [{reader:'../x'},{reader:'ordinary',path:'room'},{}])
            assert.equal((await call(args)).result.isError,true);
        return out;
    } finally { await c.close(); }
}
module.exports={query};
if (require.main===module) query(process.argv[2],process.argv[3]).then(r=>console.log(JSON.stringify(r))).catch(e=>{
    console.error(e.message);process.exitCode=1;
});
