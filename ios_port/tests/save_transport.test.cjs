const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

const source = fs.readFileSync(process.argv[2] ||
  'ios_port/src/garagemobile/upstream/ui/app.js', 'utf8');
const start = source.indexOf('  function saveAct(path, body)');
const end = source.indexOf('  // the last resort:', start);
assert.ok(start >= 0 && end > start);

function fixture(read, write = async () => {}) {
  const reads = [], writes = [];
  const S = {state: {localEdit: true}, saving: null};
  const context = {
    S, Error, Date, AbortSignal, setTimeout: callback => callback(),
    renderPending() {}, renderJob() {}, onState() {},
    fetch: async (url, options) => {
      reads.push([url, options]);
      return read(reads.length);
    },
    api: async (path, body) => {
      if (body) {
        writes.push([path, body]);
        await write();
      }
    },
  };
  const saveAct = vm.runInNewContext(source.slice(start, end) + '\nsaveAct;', context);
  return {saveAct, S, reads, writes};
}

const body = {selectionId: 'fixture', slot: 'SARC0005'};
const valid = () => ({ok: true, json: async () => ({selectionId: 'fixture'})});
test('a transient local failure retries the read but sends exactly one write', async () => {
  const f = fixture(n => { if (n === 1) throw new TypeError('Load failed'); return valid(); });
  await f.saveAct('/api/patch', body);
  assert.equal(f.reads.length, 2);
  assert.notEqual(f.reads[0][0], f.reads[1][0]);
  assert.deepEqual(f.writes, [['/api/patch', body]]);
});
test('an unreachable local engine sends no write and preserves the failure', async () => {
  const f = fixture(() => { throw new TypeError('Load failed'); });
  await f.saveAct('/api/patch', body);
  assert.equal(f.reads.length, 3);
  assert.equal(f.writes.length, 0);
  assert.match(f.S.localError.detail, /No save request was sent/);
});
test('changed file selection refuses the write', async () => {
  const f = fixture(() => ({ok: true, json: async () => ({selectionId: 'other'})}));
  await f.saveAct('/api/patch', body);
  assert.equal(f.writes.length, 0);
  assert.equal(f.S.localError.code, 'selection_changed');
});
test('an uncertain save response is never automatically replayed', async () => {
  const f = fixture(valid, async () => { throw new TypeError('Load failed'); });
  await f.saveAct('/api/patch', body);
  assert.equal(f.writes.length, 1);
  assert.equal(f.S.localError.code, 'request_failed');
});
