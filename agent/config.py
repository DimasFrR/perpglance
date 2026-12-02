"""PerpGlance agent layer — configuration.

TESTNET ONLY. No secrets live here: no private key, no API key. Signing
keys are read from disk at runtime only, by the execution modules, and are
never printed, logged, or committed.

Sources (all verified read-only, 2 Dec 2026):
- Hyperliquid testnet API + HyperEVM RPC (chain 998), USDC + CoreDepositWallet
  addresses from the Day-3 evidence file.
- ENS identity verified via the public ENSData resolver API
  (artdizy.base.eth -> 0x00F9...3438).
- Hedera testnet JSON-RPC relay + mirror node (chain 296).
"""

# ---------------------------------------------------------------- wallets
# Trading wallet: Hyperliquid / HyperEVM testnet. Key ONLY at KEY_FILE.
TEST_WALLET = "0x7C845607FAf4eBB08a469DfF3E6C65455Ac88076"
# Owner wallet (= ENS identity below). Never used for signing by the agent.
OWNER_WALLET = "0x00f9c5776f4d4b9de0972161089165313f9b3438"
# Private key file (0600). Read at signing time only; never printed/logged.
KEY_FILE = "~/workspace/user/elysium-testnet-wallet/private_key.txt"

# ---------------------------------------------------------------- identity
ENS_NAME = "artdizy.base.eth"
ENS_CHAIN = "Base (chain 8453)"
ENS_CHAIN_ID = 8453
AGENT_NAME = "PerpGlance Agent"
AGENT_IDENTITY = {
    "agent": AGENT_NAME,
    "ens": ENS_NAME,
    "address": OWNER_WALLET,
    "chain": ENS_CHAIN,
    "trading_wallet_testnet": TEST_WALLET,
}

# ------------------------------------------------------- Hyperliquid testnet
HL_TESTNET_API = "https://api.hyperliquid-testnet.xyz"
HL_TESTNET_EXPLORER = "https://app.hyperliquid-testnet.xyz/explorer"
HYPEREVM_TESTNET_RPC = "https://rpc.hyperliquid-testnet.xyz/evm"
HYPEREVM_CHAIN_ID = 998
USDC_TESTNET = "0x2B3370eE501B4a559b57D449569354196457D8Ab"
CORE_DEPOSIT_WALLET = "0x0b80659a4076e9e93c7dbe0f10675a16a3e5c206"
COIN = "HYPE"

# ------------------------------------------------------------ Hedera testnet
HEDERA_TESTNET_RPC = "https://testnet.hashio.io/api"
HEDERA_CHAIN_ID = 296
HEDERA_MIRROR = "https://testnet.mirrornode.hedera.com"
HEDERA_HASHSCAN = "https://hashscan.io/testnet"
# Faucet: web faucet needs a browser click (portal.hedera.com/faucet);
# Faucet API needs a Hedera Portal Personal Access Token (human signup).
# Either funds the EVM address with 100 test HBAR and auto-creates the
# (hollow) account. The first signed tx from the key completes the account.
HEDERA_FAUCET_WEB = "https://portal.hedera.com/faucet"
HEDERA_FAUCET_API_DOCS = "https://docs.hedera.com/learn/getting-started/faucet-api"
# The DeFi action: create a fungible HTS token (name/symbol below).
HEDERA_TOKEN_NAME = "PerpGlance Agent Token"
HEDERA_TOKEN_SYMBOL = "PGAT"
HEDERA_TOKEN_DECIMALS = 2
HEDERA_TOKEN_INITIAL_SUPPLY = 10_000  # in whole tokens (=> 1_000_000 base units)

# ------------------------------------------------------------- risk policy
# Liquidation-distance tiers (longs; mirrored for shorts). WARN matches the
# lens page (WARN_AT = 10). Distances are in percent.
WARN_DISTANCE_PCT = 10.0      # < 10%  -> MENIPIS (lens) / WATCH (agent)
WATCH_DISTANCE_PCT = 5.0      # < 5%   -> WARNING (alert + prepare close)
CRITICAL_DISTANCE_PCT = 2.0   # < 2%   -> CRITICAL (auto-close if enabled)
# Funding alert: |funding| per 8h above this (0.1%) is worth an alert.
FUNDING_ALERT_ABS = 0.001
# Trade sizing (same as the proven Day-3 trade script).
NOTIONAL_USD = 10             # ~$10 notional per proof trade
LEVERAGE = 3
SLIPPAGE = 0.02               # 2% slippage tolerance on market IOC orders
# Funding gate: refuse any trade while accountValue < NOTIONAL / LEVERAGE.
# SAFE DEFAULT: the agent only alerts. Auto-close needs an explicit opt-in
# (AUTO_CLOSE = True) AND a funded account AND a live run.
AUTO_CLOSE = False

# ------------------------------------------------------------- mode / proof
# The REAL-mode flip lives in the existing build script
# (hidden_files/embed-real-close.js) and reads this proof file. The agent
# never writes it directly; it reports the receipt fields instead.
PROOF_JSON_LOCAL = (
    "~/workspace/goals/even-realities-g2-hackathon-4-concepts-choose-a-track"
    "/hidden_files/day3-real-close.json"
)
