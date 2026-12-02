# PerpGlance agent layer (ETHGlobal Agentic Markets — Continuity Track)

The autonomous agent behind the lens. It watches the trader's Hyperliquid
testnet position, enforces the user's risk policy, and carries the agent's
public identity — while the page itself stays a single static file.

Built 2 Dec 2026 for the ETHGlobal Agentic Markets build week (solo, hack on
existing project). Submission due **7 Dec 2026 00:00 WIB**.

## What it does

| Piece | File | Status |
|---|---|---|
| Autonomous monitor: liquidation distance + funding + open interest (Hyperliquid testnet) | `agent/monitor.py` | ✅ Live-verified (HYPE $63.7, funding 0.0, OI 36.52 on 2 Dec) |
| Risk policy: alert, auto close / hedge via reduce-only orders, on-chain receipt | `agent/policy.py` + `agent/execute.py` | ✅ Built + tested (dry-run); live close gated on funding + opt-in |
| ENS agent identity: `artdizy.base.eth` | `agent/identity.py` | ✅ Verified (resolves to the owner's wallet `0x00F9…3438`) |
| Hedera testnet DeFi action: create a fungible HTS token (PGAT) | `agent/hedera.py` + `agent/hedera/token-create.mjs` | 🟡 Built + dry-run verified; **blocked on funding** (see below) |
| REAL-mode flip (SAMPLE → REAL when a real close proof exists) | existing `hidden_files/embed-real-close.js` | ✅ Verified intact, 57/57 tests green; page is honestly SAMPLE today |

## Run it

```bash
# Read-only check: monitor + policy + ENS verify + Hedera funding check.
# No signing, no orders, no deposits. Safe anywhere.
python3 -m agent.run --mode check

# Dry-run: everything above, plus a preview of the reduce-only close order
# that WOULD be sent and the Hedera token-create tx that WOULD be broadcast.
# Nothing is signed or sent.
python3 -m agent.run --mode dry-run

# Live enforcement (only when funded + explicitly enabled):
#   1. set AUTO_CLOSE = True in agent/config.py
#   2. python3 -m agent.run --mode live --confirm-live
```

State lands in `agent-state/agent-state.json` (local only — gitignored).

Trade execution needs the Hyperliquid Python SDK (already in the Day-3 venv):
`hidden_files/day3/venv/bin/python -m agent.run --mode check`.

## Policy (the rules the agent enforces)

Liquidation distance (same 10% warning line as the lens page):

| Distance | Lens word | Agent (alert-only default) | Agent (auto-close on) |
|---|---|---|---|
| ≥ 10% | AMAN | HOLD | HOLD |
| 5–10% | MENIPIS | ALERT (watch) | ALERT (watch) |
| 2–5% | MENIPIS | ALERT (warning) | CLOSE_HALF — hedge, reduce-only sell 50% |
| < 2% | MENIPIS | ALERT (critical) | CLOSE_ALL — reduce-only sell 100% |

Plus: funding |rate| ≥ 0.1% / 8h triggers an alert. No position → HOLD.
**Funding gate (non-negotiable):** the agent refuses any trade while
`accountValue < $10 / 3` margin. On a $0 account it only alerts.

## Hedera funding — the one step that needs a human

The trading wallet holds **0 test HBAR** on Hedera testnet (verified 2 Dec —
no Hedera account exists yet for `0x7C84…8076`). Fund it once, free:

1. Open https://portal.hedera.com/faucet in a browser.
2. Paste `0x7C845607FAf4eBB08a469DfF3E6C65455Ac88076`, click
   **RECEIVE 100 TESTNET HBAR**. (Auto-creates the account; the first signed
   tx from the key completes it.)
3. Then run the action:
   ```bash
   cd agent/hedera && npm install   # once
   python3 -m agent.run --mode dry-run   # preview (no broadcast)
   node agent/hedera/token-create.mjs --mode execute   # creates PGAT
   ```
   The receipt (token id + HashScan link) prints as JSON. That is the
   Smartest DeFi Agent proof (≥1 DeFi action on Hedera testnet).

(Alternative for scripts/CI: the Hedera Faucet API needs a Portal Personal
Access Token — human signup at portal.hedera.com. Same 100 HBAR/day.)

## REAL-mode — why the page is still SAMPLE (honest)

Three deposits (19 + 2 + 5 = 26 test USDC) were confirmed on-chain but the
HyperCore testnet bridge never credited any of them; perps balance is $0.0
and `claimDrip` rejects both wallets (no mainnet history). So no real
position exists to close — the page stays in SAMPLE mode with its honest
label. The flip is ready: when a real close proof lands
(`hidden_files/day3-real-close.json` with `real_close=true`), run
`node hidden_files/embed-real-close.js` and the receipt (tx hash, explorer,
balances) embeds into `index.html` — the page flips to REAL automatically.
A deposit retry is scheduled for 3 Dec ~10:50 WIB.

## Security (non-negotiable)

- **Testnet only.** No mainnet code path exists anywhere in this package.
- **No secrets in the repo.** The trading key is read from disk at signing
  time only (`~/workspace/user/elysium-testnet-wallet/private_key.txt`,
  0600) and is never printed, logged, or committed. The agent never
  deposits anything.
- **Alert-only by default.** Auto-close needs an explicit opt-in
  (`AUTO_CLOSE = True` + `--confirm-live`) and a funded account.
- **Destructive actions need confirmation** — same 2-step rule as the lens.

## Tests

```bash
python3 -m unittest discover -s agent/tests -v   # 45 tests, stdlib only
node hidden_files/perpglance-tests-day3.js        # 57 tests (lens + flip)
```

All green as of 2 Dec 2026. The agent tests run without network, keys, or
funds (live API shapes are mocked from real responses observed that day).
