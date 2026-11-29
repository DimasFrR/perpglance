# PerpGlance — Even Realities G2 Hackathon (Crypto & DeFi)

Jarak ke likuidasi selalu terlihat di lensa G2; posisi **testnet** bisa ditutup dari lensa.
Satu angka besar, satu status kata, tiga aksi. Lensa diam saat aman.

Pre-existing work (before build week, 23 Nov 2026): only the concept document (4 concepts delivered 17 Nov; PerpGlance chosen 18 Nov) and the hackathon registration. No code existed before 23 Nov — index.html, the test harness, and the Hyperliquid testnet integration were all written during build week, 23–25 Nov 2026.

## Status — Day 3, Selasa 24 Nov 2026 ✅ (mode CONTOH — bukti tutup nyata belum ada)

Integrasi bukti tutup posisi testnet nyata selesai — tapi agen on-chain paralel
**tidak bisa** mendaratkan bukti (`hidden_files/day3-real-close.json` mendarat
24 Nov ~13:17 WIB dengan `real_close=false`): dompet testnet bersaldo $0 dan
tidak bisa didanai secara otonom — claimDrip resmi menolak (dompet belum pernah
deposit di mainnet), faucet Circle butuh reCAPTCHA yang hanya bisa diisi manusia
di browser, faucet test-HYPE lain butuh saldo mainnet yang tidak ada. Jadi
halaman berjalan dalam **mode CONTOH** dengan label jujur. Mekanisme flip ke mode REAL sudah jadi dan teruji: bila file bukti muncul
(`real_close=true`), jalankan `node hidden_files/embed-real-close.js` —
bukti (tx hash, explorer, saldo sebelum/sesudah) di-embed saat build ke konstanta
`REAL_CLOSE` di `index.html` dan tampil sebagai resi on-chain di lensa (status
"ditutup") + log harness. Halaman tetap satu file statis, tanpa private key /
API key / kode signing (dites: tanpa 64-hex, tanpa `ethers`/`privateKey`/
`signTransaction`, tanpa endpoint `/exchange`).

**Update 24 Nov ~13:52 WIB — deposit SUDAH dieksekusi, tapi HyperCore tidak
pernah mengkreditnya.** User mendanai dompet dari wallet utamanya (20,0 test
USDC + ~0,154 test HYPE, terverifikasi on-chain). Approve
`0x00a810d3…a2ee1` + deposit 19 USDC ke perps
`0x5ef8502d…d00e2` (blok 70455887, status 1) berhasil di HyperEVM; aksi
CoreWriter ter-decode benar (action 13 Send asset, EVM→perps, 19 USDC, user
benar). Namun `clearinghouseState` tetap `accountValue 0.0` dan spot kosong
setelah 15+ menit / 600+ blok — tidak ada order ditempatkan (funding gate
menahan). 19 test USDC kini di escrow bridge; saldo EVM tersisa USDC 1,0 +
HYPE ~0,154. Teori "evmContract hilang dari spotMeta" sudah dicek dan
GUGUR (spotMeta mainnet juga tidak punya key itu). Penyebab di level testnet
belum diketahui. Opsi: (A) tunggu & cek lagi, lalu `day3_trade.py --full`
bila kredit mendarat; (B) user trade manual di aplikasi testnet dan serahkan
resi ke agen; (C) submit mode CONTOH jujur 29 Nov. Detail lengkap:
`hidden_files/day3-real-close-evidence.md` (bagian SECOND RUN) +
`hidden_files/day3-real-close.json`.

**Cara membuka blokir dana (butuh manusia, ~5 menit di browser):** (1) klaim 20 test
USDC di faucet.circle.com → network HyperEVM Testnet → paste alamat dompet
`0x7C845607FAf4eBB08a469DfF3E6C65455Ac88076` → selesaikan captcha; (2) klaim test
HYPE untuk gas di faucet.zalalena.com/hyperliquid (captcha saja); (3) beri tahu
agen — agen lalu menjalankan `hidden_files/day3/day3_deposit.py --amount 19`
(deposit 19 USDC ke perps; 1 USDC fee deposit pertama) dan
`hidden_files/day3/day3_trade.py --full` (buka HYPE long ~$10, 3x, lalu tutup
via reduce-only, verifikasi). Kedua skrip sudah dry-run `--check` dan siap;
skrip trade menolak berdagang selama saldo $0. Alternatif (biaya uang asli,
TIDAK disarankan): deposit ≥5 USDC di Hyperliquid mainnet dengan dompet yang
sama, lalu claimDrip membayar 1.000 mock USDC.

Yang baru di Day 3:
- Konstanta `REAL_CLOSE` (penanda `__REAL_CLOSE_BEGIN__`/`__END__`) + helper
  `shortHash` / `realCloseLines` / `receiptHtml` — resi defensif terhadap field
  yang hilang (tampil `—`, tidak crash).
- Status "ditutup" di lensa: mode REAL menampilkan resi (posisi nyata, harga
  tutup + PnL, tx hash + link explorer, saldo sebelum → sesudah); mode CONTOH
  menampilkan "Tutup di atas SIMULASI — bukan transaksi nyata".
- Layar konfirmasi 2 langkah: mode REAL mencatat "Tutup NYATA sudah dieksekusi
  di testnet · tx … · explorer di log bawah"; mode CONTOH tanpa catatan itu.
- Log harness saat start: mode REAL mencetak baris `BUKTI TUTUP NYATA` (tx,
  explorer, saldo); mode CONTOH mencetak `Mode CONTOH` + alasan.
- Alur tutup tetap 2 langkah (ketuk = konfirmasi, geser = batal) di kedua mode;
  aksi tutup di lensa tetap simulasi atas posisi contoh.
- Tes logika: **57/57 lolos** (`hidden_files/perpglance-tests-day3.js` —
  28 tes Day 2 utuh + 29 tes Day 3: mode contoh jujur, mode REAL via fixture,
  2 langkah tetap, tanpa secret, lensa tetap 576×288). Tes Day 2 lama juga
  tetap **28/28 lolos**.
- Skrip embed: `hidden_files/embed-real-close.js` — validasi + whitelist field
  publik saja; fail-closed (field secret / tx / URL tidak valid → REAL_CLOSE
  tetap null).

## Status — Day 2, Selasa 24 Nov 2026 ✅

Kerangka WebView jalan; satu layar lensa tampil dengan **harga mark HYPE LIVE dari
Hyperliquid testnet** dan **posisi contoh** (dompet testnet 0x7C84…8076 tidak punya
posisi — accountValue 0 — jadi tidak ada posisi nyata yang bisa ditampilkan).
File: `index.html` — satu file, tanpa build step, tanpa dependensi eksternal,
tanpa API key / secret / private key apa pun. Harga saja, tidak ada dana.

Yang sudah jalan di Day 2 (harga live, posisi tetap contoh):
- Feed harga: REST POST `https://api.hyperliquid-testnet.xyz/info` `{type:"allMids"}`,
  poll tiap 5 detik, CORS terbuka (`access-control-allow-origin: *`).
  Mark live testnet HYPE ≈ **$66,31** (dicek 24 Nov 12:19 WIB — testnet HYPE jauh
  di atas mainnet ≈ $23; itu harga pasar testnet, bukan kesalahan).
- Status feed selalu terlihat di lensa + panel harness: **LIVE TESTNET** / **SIMULASI**
  (slider override) / **FALLBACK CONTOH** (feed gagal, mark contoh $23.20).
- Posisi contoh: HYPE LONG 10x, 120 HYPE @ $23.10, liq $21.62 — berlabel
  **POSISI CONTOH** di lensa. Matematika jarak likuidasi memakai mark live:
  di $66,31 jaraknya 67,4% → AMAN (lensa diam, sesuai aturan).
- Slider harga (15–80) = override simulasi: geser ke $23.20 → MENIPIS 6,8%,
  ketuk R1 2× → tutup 50% (simulasi); tombol "Kembali ke harga live" mengembalikan feed.
- R1 / tahan / geser / suara / reset tetap jalan seperti Day 1.
- Tes logika: **28/28 lolos** (`hidden_files/perpglance-tests-day2.js`, Node —
  14 tes Day 1 + tes feed live/fallback/manual/reset).

Yang sudah jalan di Day 1 (semua simulasi, data contoh):
- Lensa 576×288 monokrom hijau, sesuai layar G2.
- Posisi contoh: HYPE LONG 10x, 120 HYPE @ $23.10, liq $21.62, mark $23.20,
  PnL +4,3%, jarak likuidasi 6,8% — status MENIPIS (berkedip).
- Ketuk R1 → konfirmasi satu baris → ketuk lagi = tutup 50% (simulasi).
- Tahan R1 → konfirmasi → tutup semua (simulasi).
- Geser → diam 30 menit, lensa kosong.
- Tanya suara: "Berapa funding saya?" → jawaban satu baris di lensa.
- Slider harga: geser mark ke bawah untuk melihat status berubah AMAN ↔ MENIPIS.
- Saat AMAN (jarak ≥ 10%), lensa diam — sesuai aturan konsep.

## Cara coba (simulator Even Hub)

```bash
cd perpglance
python3 -m http.server 8000
```

Lalu buka `http://localhost:8000/index.html` sebagai WebView di simulator Even Hub.
Panel bawah halaman adalah **harness simulator** (tombol R1, slider harga, kolom suara) —
itu alat uji, bukan bagian dari aplikasi lensa.

Alur uji 60 detik:
1. Lensa menampilkan HYPE LONG 10x, jarak 6,8% MENIPIS.
2. Geser slider harga ke $23.00 → jarak 6,0%, makin menipis; ke $28 → status AMAN, lensa diam.
3. Kembali ke $23.20 → ketuk R1 dua kali → posisi tinggal 60 HYPE, log mencatat tutup 50%.
4. Tanya suara "Berapa funding saya?" → jawaban satu baris.
5. Geser → lensa kosong 30 menit → Reset untuk ulang.

## Rencana build week (dari dokumen konsep)

| Hari | Fokus |
|---|---|
| 23 Nov ✅ | Kerangka WebView + data contoh (file ini) |
| 24 Nov ✅ | Hyperliquid testnet: harga mark HYPE LIVE (REST allMids, poll 5 detik) + posisi contoh berlabel; posisi nyata TIDAK ADA (dompet testnet 0, tanpa posisi) |
| 25 Nov ✅ | Bukti tutup posisi testnet nyata (REAL_CLOSE, embed saat build) — mode CONTOH karena bukti belum mendarat; flip ke REAL tinggal jalankan embed bila `day3-real-close.json` muncul |
| 26 Nov | Input suara + konfirmasi R1; template cadangan bila bising |
| 27 Nov | Pengerasan: reconnect WebSocket, ambang peringatan, error handling |
| 28 Nov | Rekam video demo 3 menit dari simulator |
| 29 Nov | Cadangan + submit awal (deadline resmi 30 Nov 02:59 WIB) |

## Keamanan (non-negotiable)

- Demo **testnet saja**, mode read-only sebagai bawaan.
- Tidak ada dana pengguna, tidak ada penandatanganan mainnet, tidak ada API key di repo.
- Tidak ada nasihat keuangan / saran posisi di mana pun.
- Aksi destruktif (tutup posisi) selalu konfirmasi dulu — ketuk 2×, tahan untuk tutup semua.

## Aturan potong

Bila di akhir 25 Nov aksi tutup posisi testnet belum berjalan di simulator,
potong integrasi kedua (panel Polymarket opsional). Satu integrasi yang berjalan
penuh mengalahkan dua yang setengah jalan.

## Kriteria juri (DoraHacks)

Usefulness on G2 30% · Read and write 25% · Technical execution 20% ·
UX for display and voice 15% · Business potential and safety 10%.
Hadiah track Crypto & DeFi: 1st $1.250, 2nd $500.
