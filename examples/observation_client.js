// SPDX-License-Identifier: MIT
// Node 22+ stdio client. No server imports or archive access.
'use strict';
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const path = require('node:path');
const VERSION = '2025-11-25';
const ROOT = path.resolve(__dirname, '..');
const fixtures = ['room', 'h5'];
const kinds = ['temperature', 'humidity'];

function launch(alias) {
    assert(fixtures.includes(alias), 'Select room or h5');
    const win = process.platform === 'win32';
    const args = ['-I', '-B', '-S', 'tools/observation_mcp.py', alias];
    return spawn(win ? 'py.exe' : 'python3', win ? ['-3', ...args] : args,
                 {cwd: ROOT, windowsHide: true, shell: false, stdio: 'pipe'});
}

async function* frames(stream) {
    const decoder = new TextDecoder('utf-8', {fatal:true});
    let buffer = Buffer.alloc(0);
    for await (const chunk of stream) {
        buffer = Buffer.concat([buffer, chunk]);
        let end;
        while ((end = buffer.indexOf(10)) >= 0) {
            assert(end > 0 && end < 65536, 'Invalid frame size');
            const line = buffer.subarray(0,end);
            buffer = buffer.subarray(end+1);
            yield decoder.decode(line);
        }
        assert(buffer.length < 65536, 'Reply too large');
    }
    assert.equal(buffer.length, 0, 'Unterminated reply');
}

class Client {
    constructor(child) {
        this.child = child;
        this.lines = frames(child.stdout);
        this.seq = 0;
        this.diagnostics = 0;
        child.stderr.on('data', () => this.diagnostics++);
        this.failure = null;
        child.stdin.on('error', e => { this.failure = e; });
        this.exit = new Promise(resolve => {
            child.on('error', e => { this.failure = e; });
            child.on('close', (code, signal) => resolve({code, signal}));
        });
        // A timeout is a failed test, never a normal shutdown.
        this.timer = setTimeout(() => {
            this.failure = Error('timeout');
            child.stdin.destroy();
            child.stdout.destroy();
            child.stderr.destroy();
            child.kill();
        }, 15000);
    }
    packet(method, params, id) {
        return JSON.stringify({jsonrpc:'2.0', method, params, id}) + '\n';
    }
    send(packet) {
        if (this.failure) throw this.failure;
        this.child.stdin.write(packet);
    }
    async receive() {
        const {value, done} = await this.lines.next();
        assert(!done, 'Server closed before reply. Check fixture and Python availability.');
        const msg = JSON.parse(value);
        assert.equal(msg.jsonrpc, '2.0');
        assert(Object.hasOwn(msg, 'id') && Object.hasOwn(msg, 'result') !== Object.hasOwn(msg, 'error'));
        return msg;
    }
    async request(method, params = {}) {
        const id = ++this.seq;
        this.send(this.packet(method, params, id));
        const reply = await this.receive();
        assert.equal(reply.id, id);
        return reply;
    }
    async open(preferred = VERSION, supported = [VERSION]) {
        const {result} = await this.request('initialize', {
            protocolVersion: preferred, capabilities: {},
            clientInfo: {name:'rove-local-reader', version:'0.1.0'}
        });
        this.negotiated = result.protocolVersion;
        if (!supported.includes(result.protocolVersion)) return false;
        assert.deepEqual(result.capabilities, {tools:{}});
        this.send(this.packet('notifications/initialized', {}));
        const listing = (await this.request('tools/list')).result;
        assert.equal(listing.nextCursor, undefined);
        assert.deepEqual(listing.tools.map(t => t.name).sort(), ['rove_coverage','rove_observations']);
        for (const t of listing.tools) {
            assert.equal(t.annotations.readOnlyHint, true);
            assert.equal(t.annotations.openWorldHint, false);
            assert.equal(t.inputSchema.additionalProperties, false);
            assert.deepEqual(t.inputSchema.required, ['kind']);
            assert.deepEqual(t.inputSchema.properties.kind.enum, kinds);
        }
        return true;
    }
    async call(name, args) {
        const {result} = await this.request('tools/call', {name, arguments:args});
        assert.equal(result.isError, false);
        assert.equal(result.content[0].type, 'text');
        assert.deepEqual(JSON.parse(result.content[0].text), result.structuredContent);
        const data = result.structuredContent;
        assert.equal(data.kind, args.kind);
        assert.equal(data.status, 'history');
        for (const k of ['readerGaps','readerExpiry','callbackOutcome','historicalRecovery'])
            assert.equal(data[k], 'unknown');
        return data;
    }
    async read(kind, limit = 7) {
        assert(kinds.includes(kind), 'Select temperature or humidity');
        const coverage = await this.call('rove_coverage', {kind});
        const rows = [];
        let pages = 0, cursor = 0;
        do {
            const page = await this.call('rove_observations', {kind, limit, afterSeq:cursor});
            assert.equal(page.fileSha256, coverage.fileSha256);
            assert.equal(page.archive, coverage.archive);
            assert.equal(page.unit, coverage.unit);
            assert(page.rows.length <= limit && ++pages <= 96);
            for (const row of page.rows) {
                assert.equal(row.seq, rows.length + 1);
                rows.push(row);
            }
            cursor = page.nextAfterSeq;
            if (cursor !== null) assert(cursor === rows.length && page.rows.length > 0);
        } while (cursor !== null);
        assert.equal(rows.length, coverage.recorded);
        return {coverage, pages, rows};
    }
    async close() {
        if (!this.child.stdin.writableEnded) this.child.stdin.end();
        try {
            const exit = await this.exit;
            if (this.failure) throw this.failure;
            assert.deepEqual(exit, {code:0, signal:null});
            assert((await this.lines.next()).done, 'Unexpected trailing reply');
        } finally { clearTimeout(this.timer); }
    }
}

async function main(args) {
    const [alias, kind] = args;
    assert(args.length === 2 && fixtures.includes(alias) && kinds.includes(kind),
           'Usage: node examples/observation_client.js room|h5 temperature|humidity');
    const client = new Client(launch(alias));
    try {
        assert(await client.open(), 'Unsupported protocol');
        const data = await client.read(kind);
        assert.equal(data.coverage.archive, alias);
        assert.equal(data.coverage.fileSha256, alias === 'room'
            ? '820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f'
            : '7755db32d1def6652a30135567dabb3f41fe15e0736b974d67468d93641f570a');
        console.log(JSON.stringify(data, null, 2));
    } finally { await client.close(); }
}

module.exports = {Client, launch, VERSION, frames};
if (require.main === module) main(process.argv.slice(2)).catch(e => {
    console.error(e.message);
    process.exitCode = 1;
});
