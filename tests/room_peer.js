// SPDX-License-Identifier: MIT
// Windows Node, Linux peer. Run only from the extracted test folder.
'use strict';
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {query}=require(process.cwd()+'/examples/room_progress.js');
const [mode,id]=process.argv.slice(2);
assert(process.platform==='win32' && ['live','closed'].includes(mode) && /^[a-f0-9]{32}$/.test(id));
const peer=spawn('wsl.exe',['-d','Ubuntu-demo','--','python3','-I','-B','-S',
    'examples/room_progress.py',mode,id],{shell:false,windowsHide:true});
query(mode,id,peer).then(s=>console.log(JSON.stringify(s))).catch(e=>{
    console.error(e.message);process.exitCode=1;
});
