// SPDX-License-Identifier: MIT
// Independent protocol assertions. Only the fixed local Python server is launched.
'use strict';
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const path = require('node:path');
const {Client, launch, VERSION, frames} = require('../examples/observation_client.js');
const wsl = process.argv[2] === '--wsl';
assert(process.argv.length === (wsl ? 3 : 2));
const pins = {
    room:'820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f',
    h5:'7755db32d1def6652a30135567dabb3f41fe15e0736b974d67468d93641f570a'
};
const evidence = {node:process.version, client:process.platform, server:wsl?'WSL Ubuntu':process.platform,
                  runs:[], cleanEOF:0, diagnostics:false};

function start(alias) {
    assert(Object.hasOwn(pins, alias));
    if (!wsl) return launch(alias);
    assert.equal(process.platform, 'win32');
    return spawn('wsl.exe', ['-d','Ubuntu-demo','--','python3','-I','-B','-S',
                 'tools/observation_mcp.py',alias],
                 {cwd:path.resolve(__dirname,'..'), shell:false, windowsHide:true, stdio:'pipe'});
}
async function using(alias, test) {
    const client = new Client(start(alias));
    try { await test(client); }
    finally {
        await client.close();
        evidence.cleanEOF++;
        evidence.diagnostics ||= client.diagnostics > 0;
    }
}

function reference(alias, kind) {
    const temp = kind === 'temperature', room = alias === 'room';
    const n = (room ? 6 : 60) / (temp ? 1 : 2);
    return Array.from({length:n}, (_, i) => {
        const tick = temp ? i : i*2;
        const captureNs = tick*10000000;
        const ageNs = (room ? (tick===3 ? 8 : 1) : ([20,40].includes(tick) ? 9 : 1))*1000000;
        const value = room ? (temp ? 21000+100*tick : 45000+50*tick)
                           : (temp ? 20000+10*tick+(tick>=30?2000:0) : 40000+100*(tick%8));
        return {seq:i+1, captureNs, visibleNs:captureNs+ageNs, value, ageNs,
                expiredAtVisibility:ageNs>=8000000};
    });
}

async function check(alias, c) {
    assert.equal((await c.request('tools/list')).error.code, -32002);
    assert(await c.open());
    const stats = {alias, protocol:c.negotiated};
    for (const kind of ['temperature','humidity']) {
        const ref = reference(alias, kind);
        const {coverage, rows, pages} = await c.read(kind, 4);
        assert.equal(coverage.fileSha256, pins[alias]);
        assert.equal(coverage.archive, alias);
        assert.equal(coverage.clock, 'sim_ns');
        assert.equal(coverage.unit, kind==='temperature'?'mC':'m%RH');
        assert.equal(pages, Math.ceil(ref.length/4));
        assert.equal(coverage.expected, ref.length);
        assert.deepEqual(coverage.missingSequences, []);
        assert.deepEqual(rows, ref);
        const late = ref.filter(r => r.expiredAtVisibility);
        assert.deepEqual(coverage.expiredSequences, late.map(r => r.seq));
        const expired = await c.call('rove_observations',{kind,expiredOnly:true});
        assert.deepEqual(expired.rows,late);
        const empty = await c.call('rove_observations',{kind,afterSeq:ref.length});
        assert.deepEqual(empty.rows, []);
        assert.equal(empty.nextAfterSeq,null);
        stats[kind] = {rows:rows.length,pages,expired:coverage.expiredSequences};
    }
    const invalid = await c.request('tools/call',{name:'rove_coverage',
                                      arguments:{kind:'temperature',path:'another.rn1'}});
    assert.equal(invalid.result.isError,true);
    assert.equal((await c.request('resources/list')).error.code,-32601);
    // One write, no test-specific server delay. A later FIFO call fences earlier jobs.
    const request = id => c.packet('tools/call',
        {name:'rove_observations',arguments:{kind:'temperature',limit:16}},id);
    const cancel = requestId => c.packet('notifications/cancelled',{requestId});
    c.send(request('first') + request('second') + cancel('first') + cancel('second') + request('fence'));
    const replied = new Set();
    while (true) {
        const msg = await c.receive();
        assert.equal(msg.result.isError, false);
        if (msg.id === 'fence') break;
        assert(['first','second'].includes(msg.id) && !replied.has(msg.id));
        replied.add(msg.id);
    }
    stats.cancel = {suppressed:2-replied.size,raced:replied.size};
    c.send(cancel('fence'));
    assert.deepEqual((await c.request('ping')).result,{});
    // Close stdin with an outstanding request. Its reply must still arrive.
    c.child.stdin.end(request('drain'));
    const last = await c.receive();
    assert.equal(last.id,'drain');
    assert.equal(last.result.isError,false);
    evidence.runs.push(stats);
}

async function suite() {
    for (const alias of ['room','h5']) await using(alias, c => check(alias, c));
    await using('room', async c => {
        const prior = '2025-06-18';
        assert.equal(await c.open(prior,[prior]),false);
        assert.equal(c.negotiated,VERSION);
        evidence.olderOnly = {offered:prior, returned:c.negotiated, initialized:false};
    });
    await using('room', async c => {
        assert(await c.open('2025-06-18',['2025-06-18',VERSION]));
        assert.equal(c.negotiated,VERSION);
        assert.equal((await c.call('rove_coverage',{kind:'humidity'})).recorded,3);
        evidence.negotiated = c.negotiated;
    });
    const partial = frames([Buffer.from('{"jsonrpc":"2.0"}')]);
    await assert.rejects(partial.next(), /Unterminated reply/);
    evidence.observedSuppression = evidence.runs.some(r => r.cancel.suppressed > 0);
    console.log(JSON.stringify(evidence));
    assert(evidence.observedSuppression, 'Cancellation inconclusive: all replies won the race');
}

suite().catch(e => { console.error(e.message); process.exitCode = 1; });
