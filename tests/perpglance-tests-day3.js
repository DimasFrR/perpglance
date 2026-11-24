// PerpGlance Day 3 — logic tests (node, no browser needed).
// Reads index.html (repo root), evals its <script> with DOM/fetch stubs,
// drives the R1/voice/slider/feed logic and asserts.
// Day 2 tests (1–16, 28 assertions) run unchanged in SAMPLE mode
// (REAL_CLOSE null — no day3-real-close.json), then Day 3 tests cover:
//   - sample mode stays honest (simulasi, no tx);
//   - REAL mode (fixture-injected REAL_CLOSE) renders the on-chain receipt
//     in the closed state + harness log, and the confirm screen notes it;
//   - close flow is still 2-step in both modes;
//   - no secrets / signing code anywhere in the page.
// Run: node hidden_files/perpglance-tests-day3.js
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
  backToLive, pollFeed, render, REAL_CLOSE, realCloseLines, receiptHtml, shortHash,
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

  // ================= DAY 3 — mode CONTOH (REAL_CLOSE null) =================
  // 17. Tanpa bukti, REAL_CLOSE null dan log menyatakan mode CONTOH.
  check('17 sample: REAL_CLOSE null', T.REAL_CLOSE === null, `REAL_CLOSE=${JSON.stringify(T.REAL_CLOSE)}`);
  check('17b sample: log menyatakan Mode CONTOH', T.logEl.textContent.includes('Mode CONTOH'),
    T.logEl.textContent.slice(-300));

  // 18. Layar konfirmasi mode contoh: tanpa catatan tx nyata.
  T.reset();
  T.priceInput.value = '23.2';
  T.priceInput.listeners.input();
  T.tapR1();
  check('18 konfirmasi contoh tanpa catatan tx nyata',
    lensHas('TUTUP 50%') && !lensHas('Tutup NYATA'), T.lensEl.innerHTML.slice(0, 400));
  T.swipe(); // batalkan konfirmasi

  // 19. Tutup semua di mode contoh -> status ditutup jujur SIMULASI, tanpa tx.
  T.holdR1();
  check('19a konfirmasi tutup semua muncul', lensHas('TUTUP SEMUA'));
  T.holdR1();
  check('19b closed state berlabel SIMULASI', T.state.closed && lensHas('SIMULASI'),
    T.lensEl.innerHTML.slice(0, 400));
  check('19c closed state jujur: bukan transaksi nyata',
    lensHas('bukan transaksi nyata') && !lensHas('BUKTI TUTUP NYATA') && !/0x[0-9a-fA-F]{6,}/.test(T.lensEl.innerHTML),
    T.lensEl.innerHTML.slice(0, 600));

  // 20. Tidak ada secret / kode signing di halaman (statis, tanpa kredensial).
  check('20a tanpa private key 64-hex', !/0x[0-9a-fA-F]{64}/.test(html), '64-hex ditemukan');
  check('20b tanpa ethers/privateKey/signTransaction', !html.includes('ethers') && !html.includes('privateKey') && !html.includes('signTransaction'));
  check('20c tanpa endpoint tulis exchange', !html.includes('/exchange'), 'endpoint /exchange ditemukan');
  check('20d tanpa Wallet(/sign( di kode', !html.includes('Wallet(') && !html.includes('.sign('));

  // 21. Lensa tetap 576x288.
  check('21 lensa tetap 576x288', html.includes('width:576px;height:288px'));

  // ================= DAY 3 — mode REAL (fixture REAL_CLOSE) =================
  // Bangun sandbox kedua dengan REAL_CLOSE di-inject seperti hasil embed.
  const fixture = {
    real_close: true,
    wallet: '0x7C845607FAf4eBB08a469DfF3E6C65455Ac88076',
    coin: 'HYPE', side: 'LONG', leverage: 10, size: 1, entry: 23.10, liq: 21.62,
    close_price: 23.45, pnl_usd: 0.35,
    open_order_id: 123456789, close_order_id: 123456790,
    close_tx_hash: '0x' + 'ab'.repeat(32),
    explorer_url: 'https://app.hyperliquid-testnet.xyz/explorer/tx/0x' + 'ab'.repeat(32),
    account_before: { accountValue: 10.00, position: '1 HYPE LONG' },
    account_after: { accountValue: 10.35, position: 'tidak ada' },
    closed_at: '2026-11-25T06:00:00Z',
  };
  const realScript = m[1].replace(
    /\/\* __REAL_CLOSE_BEGIN__ \*\/[\s\S]*?\/\* __REAL_CLOSE_END__ \*\//,
    `/* __REAL_CLOSE_BEGIN__ */\nconst REAL_CLOSE = ${JSON.stringify(fixture)};\n/* __REAL_CLOSE_END__ */`);
  check('22 fixture REAL_CLOSE ter-inject ke script', realScript.includes('"real_close":true') || realScript.includes('"real_close": true'));

  const els2 = {};
  ['lens', 'log', 'feedLine', 'price', 'priceOut', 'voiceQ',
   'btnTap', 'btnHold', 'btnSwipe', 'btnLive', 'btnReset', 'btnVoice'
  ].forEach(id => { els2[id] = makeEl(id); });
  els2.price.value = '23.2';
  els2.voiceQ.value = 'Berapa funding saya?';
  let fetchMode2 = 'ok';
  const sandbox2 = {
    console,
    Date, Math, JSON, AbortController,
    setInterval: () => 0, clearInterval: () => {},
    setTimeout: (fn) => 0, clearTimeout: () => {},
    document: { getElementById: (id) => els2[id] || makeEl(id) },
    fetch: async () => {
      if (fetchMode2 === 'ok') return { ok: true, json: async () => ({ HYPE: '66.308' }) };
      throw new Error('network down');
    },
  };
  vm.createContext(sandbox2);
  vm.runInContext(realScript + driver, sandbox2);
  const R = sandbox2.__t;
  const lensHasR = (s) => R.lensEl.innerHTML.includes(s);
  await sleep(10);
  await R.pollFeed();

  // 23. REAL_CLOSE terbaca + shortHash benar.
  check('23 real: REAL_CLOSE terbaca', R.REAL_CLOSE && R.REAL_CLOSE.real_close === true &&
    R.REAL_CLOSE.close_tx_hash === fixture.close_tx_hash);
  check('23b real: shortHash 0xababab…ababab', R.shortHash(fixture.close_tx_hash) === '0xababab…ababab',
    R.shortHash(fixture.close_tx_hash));

  // 24. Log harness berisi resi tutup nyata (tx + explorer + saldo).
  check('24 real: log berisi BUKTI TUTUP NYATA', R.logEl.textContent.includes('BUKTI TUTUP NYATA'),
    R.logEl.textContent.slice(-500));
  check('24b real: log berisi tx hash lengkap', R.logEl.textContent.includes(fixture.close_tx_hash));
  check('24c real: log berisi explorer URL', R.logEl.textContent.includes(fixture.explorer_url));
  check('24d real: log berisi saldo sebelum/sesudah', R.logEl.textContent.includes('$10.00 → $10.35'));
  check('24e real: log menyatakan Mode BUKTI NYATA', R.logEl.textContent.includes('Mode BUKTI NYATA'));

  // 25. Layar konfirmasi mencatat tutup nyata sudah dieksekusi (dengan tx).
  R.priceInput.value = '23.2';
  R.priceInput.listeners.input();
  R.tapR1();
  check('25 real: konfirmasi mencatat tutup nyata + tx',
    lensHasR('TUTUP 50%') && lensHasR('Tutup NYATA sudah dieksekusi') && lensHasR('0xababab…ababab'),
    R.lensEl.innerHTML.slice(0, 500));

  // 26. Alur tutup tetap 2 langkah: geser membatalkan konfirmasi.
  R.swipe();
  check('26 real: geser batalkan konfirmasi (2 langkah tetap)',
    R.state.confirm === null && !lensHasR('TUTUP 50%'));

  // 27. Tutup semua -> status ditutup menampilkan resi on-chain lengkap.
  R.holdR1();
  check('27a real: konfirmasi tutup semua muncul', lensHasR('TUTUP SEMUA'));
  R.holdR1();
  check('27b real: closed state menampilkan BUKTI TUTUP NYATA', R.state.closed && lensHasR('BUKTI TUTUP NYATA'));
  check('27c real: resi berisi posisi nyata (1 HYPE @ $23.10)',
    lensHasR('1 HYPE @ $23.10') && lensHasR('liq $21.62'));
  check('27d real: resi berisi harga tutup + PnL', lensHasR('Tutup @ $23.45') && lensHasR('+$0.35'));
  check('27e real: resi berisi tx hash + explorer link',
    lensHasR(fixture.close_tx_hash) && lensHasR(fixture.explorer_url));
  check('27f real: resi berisi saldo sebelum/sesudah', lensHasR('$10.00 → $10.35') && lensHasR('tidak ada'));
  check('27g real: tutup lensa tetap berlabel SIMULASI (tidak diklaim nyata)',
    lensHasR('SIMULASI') && lensHasR('POSISI CONTOH DITUTUP'));

  // 28. realCloseLines() mengembalikan baris resi (dipakai log harness).
  const lines = R.realCloseLines();
  check('28 real: realCloseLines berisi explorer + saldo',
    lines.some(l => l.includes(fixture.explorer_url)) && lines.some(l => l.includes('$10.00 → $10.35')),
    lines.join(' | '));

  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error('HARNESS ERROR', e); process.exit(2); });
