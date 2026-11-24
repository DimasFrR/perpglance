// PerpGlance Day 2 — logic tests (node, no browser needed).
// Reads index.html (repo root), evals its <script> with DOM/fetch stubs,
// drives the R1/voice/slider/feed logic and asserts.
// Run: node hidden_files/perpglance-tests-day2.js
"use strict";
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const html = fs.readFileSync(
  path.join(__dirname, '..', 'index.html'), 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.error('FAIL: no <script> block found'); process.exit(1); }

function makeEl(id) {
  return {
    id, value: '', textContent: '', innerHTML: '',
    scrollTop: 0, scrollHeight: 0, listeners: {},
    addEventListener(ev, fn) { this.listeners[ev] = fn; },
  };
}
const els = {};
['lens', 'log', 'feedLine', 'price', 'priceOut', 'voiceQ',
 'btnTap', 'btnHold', 'btnSwipe', 'btnLive', 'btnReset', 'btnVoice'
].forEach(id => { els[id] = makeEl(id); });
els.price.value = '23.2';
els.voiceQ.value = 'Berapa funding saya?';

let fetchMode = 'fail'; // 'ok' | 'fail' | 'bad'
const sandbox = {
  console,
  Date, Math, JSON, AbortController,
  setInterval: () => 0, clearInterval: () => {},
  setTimeout: (fn) => 0, clearTimeout: () => {},
  document: { getElementById: (id) => els[id] || makeEl(id) },
  fetch: async () => {
    if (fetchMode === 'ok') return { ok: true, json: async () => ({ HYPE: '66.308' }) };
    if (fetchMode === 'bad') return { ok: true, json: async () => ({}) };
    throw new Error('network down');
  },
};
vm.createContext(sandbox);
// Expose internals for the tests by appending an export line in the same scope.
const driver = `
;globalThis.__t = {
  state, feed, liqDistance, pnlPct, tapR1, holdR1, swipe, askVoice, reset,
  backToLive, pollFeed, render,
  lensEl: lens, logEl, feedEl, priceInput, priceOut,
};`;
vm.runInContext(m[1] + driver, sandbox);
const T = sandbox.__t;

let pass = 0, fail = 0;
function check(name, cond, extra = '') {
  if (cond) { pass++; console.log(`PASS ${name}`); }
  else { fail++; console.log(`FAIL ${name} ${extra}`); }
}
const lensHas = (s) => T.lensEl.innerHTML.includes(s);
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

(async () => {
  // Let the fire-and-forget initial pollFeed() settle (mock is 'fail').
  await sleep(10);
  await T.pollFeed();

  // 1. Fallback on feed failure: mark 23.20, MENIPIS 6,8%.
  check('1 fallback mark 23.20 saat feed gagal', T.state.mark === 23.20, `mark=${T.state.mark}`);
  check('1b feed status fallback', T.feed.status === 'fallback', T.feed.status);
  check('1c lensa MENIPIS 6,8% di fallback', lensHas('MENIPIS') && lensHas('6,8'), T.lensEl.innerHTML.slice(0, 200));

  // 2. Live feed success: mark 66.308, AMAN 67,4%.
  fetchMode = 'ok';
  await T.pollFeed();
  check('2 feed live, mark 66.308', T.feed.status === 'live' && Math.abs(T.state.mark - 66.308) < 1e-9,
    `status=${T.feed.status} mark=${T.state.mark}`);
  check('2b lensa AMAN di harga live', lensHas('AMAN') && !lensHas('MENIPIS'),
    T.lensEl.innerHTML.slice(0, 300));
  check('2c jarak likuidasi 67,4% di harga live', Math.abs(T.liqDistance() - 67.4) < 0.1,
    `d=${T.liqDistance()}`);

  // 3. Slider override -> manual, mark 28, AMAN.
  T.priceInput.value = '28';
  T.priceInput.listeners.input();
  check('3 slider override manual', T.feed.status === 'manual' && T.state.mark === 28,
    `status=${T.feed.status} mark=${T.state.mark}`);
  check('3b lensa AMAN di $28', lensHas('AMAN'));

  // 4. Slider ke 23.2 -> MENIPIS.
  T.priceInput.value = '23.2';
  T.priceInput.listeners.input();
  check('4 slider $23.20 MENIPIS', lensHas('MENIPIS') && lensHas('6,8'));

  // 5. Tap R1 2x -> tutup 50%, size 60.
  T.tapR1();
  check('5a tap R1 minta konfirmasi tutup 50%', lensHas('TUTUP 50%'));
  T.tapR1();
  check('5b tutup 50% -> size 60', T.state.size === 60, `size=${T.state.size}`);

  // 6. Tap R1 -> konfirmasi; geser -> batal.
  T.tapR1();
  check('6a konfirmasi muncul lagi', lensHas('TUTUP 50%'));
  T.swipe();
  check('6b geser batalkan konfirmasi', !lensHas('TUTUP 50%') && T.state.confirm === null);

  // 7. Tahan R1 2x -> tutup semua.
  T.holdR1();
  check('7a tahan R1 minta konfirmasi tutup semua', lensHas('TUTUP SEMUA'));
  T.holdR1();
  check('7b posisi ditutup', T.state.closed === true && T.state.size === 0);

  // 8. Reset -> kembali ke harga live 66.308.
  T.reset();
  check('8 reset: size 120, mark live', T.state.size === 120 && !T.state.closed &&
    Math.abs(T.state.mark - 66.308) < 1e-9, `size=${T.state.size} mark=${T.state.mark}`);
  check('8b reset: feed live lagi', T.feed.status === 'live');

  // 9. Geser (snooze) dari mark manual 23.2.
  T.priceInput.value = '23.2';
  T.priceInput.listeners.input();
  T.swipe();
  check('9 geser -> lensa diam 30 mnt', lensHas('DIAM 30 MNT') || lensHas('DIAM'));

  // 10. Tap R1 saat dijeda -> tetap diam.
  T.tapR1();
  check('10 R1 saat dijeda tetap diam', lensHas('DIAM'));

  // 11. Suara funding -> jawaban tampil. (Bangun ulang state: reset dulu.)
  T.reset();
  T.priceInput.value = '23.2';
  T.priceInput.listeners.input();
  els.voiceQ.value = 'Berapa funding saya?';
  T.askVoice();
  check('11 suara funding dijawab', lensHas('Funding'));

  // 12. Suara "aman?" -> jawaban MENIPIS.
  els.voiceQ.value = 'Apakah saya aman dari likuidasi?';
  T.askVoice();
  check('12 suara likuidasi dijawab MENIPIS', lensHas('MENIPIS'));

  // 13. Tap R1 saat AMAN -> tidak ada aksi.
  T.reset();
  check('13a reset ke live = AMAN', lensHas('AMAN'));
  T.tapR1();
  check('13b R1 saat AMAN tidak minta konfirmasi', T.state.confirm === null && lensHas('AMAN'));

  // 14. Feed gagal setelah live -> tetap di mark terakhir, status fallback.
  fetchMode = 'fail';
  await T.pollFeed();
  check('14 feed gagal pasca-live: mark terakhir dipertahankan',
    Math.abs(T.state.mark - 66.308) < 1e-9 && T.feed.status === 'fallback',
    `mark=${T.state.mark} status=${T.feed.status}`);

  // 15. "Kembali ke harga live" dari manual.
  T.priceInput.value = '23.2';
  T.priceInput.listeners.input();
  check('15a manual dulu', T.feed.status === 'manual');
  fetchMode = 'ok';
  T.backToLive();
  check('15b kembali ke harga live', T.feed.status === 'live' &&
    Math.abs(T.state.mark - 66.308) < 1e-9, `status=${T.feed.status} mark=${T.state.mark}`);

  // 16. Label POSISI CONTOH tampil di lensa.
  check('16 lensa berlabel POSISI CONTOH', lensHas('POSISI CONTOH'));
  check('16b footer HARGA LIVE saat live', lensHas('HARGA LIVE'));

  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error('HARNESS ERROR', e); process.exit(2); });
