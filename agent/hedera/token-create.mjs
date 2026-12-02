// PerpGlance agent layer — Hedera testnet DeFi action (Node, Hiero JS SDK).
// Creates ONE fungible HTS token (PerpGlance Agent Token, PGAT) on Hedera
// TESTNET and verifies it on the mirror node. This is the >=1 DeFi action
// the Smartest DeFi Agent prize requires (agent decides + executes a DeFi
// action on Hedera testnet).
//
// Modes:
//   --mode check    read-only: mirror lookup + test HBAR balance. No key needed.
//   --mode dry-run  build the TokenCreateTransaction (freeze, no broadcast).
//                   Needs the operator key file (to derive admin/supply keys).
//   --mode execute  pre-flight (funded? account exists?) -> broadcast ->
//                   receipt -> mirror verification -> receipt JSON on stdout.
//                   Refuses outright while the wallet holds 0 test HBAR.
//
// The operator key is read ONLY from HEDERA_OPERATOR_KEY_FILE (a local
// 0600 file) and is NEVER printed, logged, or written anywhere. The key
// file is not in the repo and must never be committed.
// TESTNET ONLY. No mainnet code path exists in this file.

import fs from "node:fs";
import { Client, PrivateKey, TokenCreateTransaction, AccountId } from "@hiero-ledger/sdk";

const MIRROR = "https://testnet.mirrornode.hedera.com";
const RELAY = "https://testnet.hashio.io/api";
const TOKEN_NAME = "PerpGlance Agent Token";
const TOKEN_SYMBOL = "PGAT";
const TOKEN_DECIMALS = 2;
const TOKEN_INITIAL_SUPPLY = 10000; // whole tokens

function arg(name, def = null) {
  const i = process.argv.indexOf(name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : def;
}
function out(obj) {
  console.log(JSON.stringify(obj, null, 2));
}
function fail(msg) {
  out({ mode: arg("--mode", "check"), executed: false, error: msg });
  process.exit(1);
}

async function rpc(method, params) {
  const res = await fetch(RELAY, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", method, params, id: 1 }),
  });
  const data = await res.json();
  if (data.error) throw new Error(`relay ${method}: ${data.error.message}`);
  return data.result;
}

async function mirrorAccount(evmAddress) {
  const res = await fetch(`${MIRROR}/api/v1/accounts/${evmAddress.toLowerCase()}`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`mirror account lookup HTTP ${res.status}`);
  return await res.json();
}

function readOperatorKey() {
  const file = process.env.HEDERA_OPERATOR_KEY_FILE;
  if (!file) fail("HEDERA_OPERATOR_KEY_FILE env var is not set (path to the testnet key file).");
  let raw;
  try {
    raw = fs.readFileSync(file, "utf8").trim();
  } catch {
    fail(`Cannot read operator key file: ${file}`);
  }
  if (!raw.startsWith("0x")) raw = "0x" + raw;
  return PrivateKey.fromStringECDSA(raw);
}

const mode = arg("--mode", "check");
const evmAddress = process.env.HEDERA_OPERATOR_EVM_ADDRESS || "";
if (!evmAddress) fail("HEDERA_OPERATOR_EVM_ADDRESS env var is not set.");

if (mode === "check") {
  const account = await mirrorAccount(evmAddress).catch((e) => ({ _error: String(e) }));
  const balanceHex = await rpc("eth_getBalance", [evmAddress, "latest"]).catch(() => "0x0");
  const balanceTinybars = BigInt(balanceHex).toString();
  out({
    mode: "check",
    network: "Hedera testnet (chain 296)",
    evm_address: evmAddress,
    account_id: account && !account._error ? account.account : null,
    account_exists: !!(account && !account._error && account.account),
    balance_tinybars: balanceTinybars,
    balance_hbar: (Number(balanceTinybars) / 1e8).toString(),
    funded: BigInt(balanceTinybars) > 0n,
    faucet: "https://portal.hedera.com/faucet",
  });
  process.exit(0);
}

if (mode === "dry-run") {
  const operatorKey = readOperatorKey();
  const account = await mirrorAccount(evmAddress).catch(() => null);
  const treasury = account?.account
    ? AccountId.fromString(account.account)
    : AccountId.fromEvmAddress(0, 0, evmAddress);
  const client = Client.forTestnet().setOperator(treasury, operatorKey);
  const tx = new TokenCreateTransaction()
    .setTokenName(TOKEN_NAME)
    .setTokenSymbol(TOKEN_SYMBOL)
    .setDecimals(TOKEN_DECIMALS)
    .setInitialSupply(TOKEN_INITIAL_SUPPLY)
    .setTreasuryAccountId(treasury)
    .setAdminKey(operatorKey.publicKey)
    .setSupplyKey(operatorKey.publicKey)
    .freezeWith(client);
  out({
    mode: "dry-run",
    executed: false,
    broadcast: false,
    token: {
      name: TOKEN_NAME,
      symbol: TOKEN_SYMBOL,
      decimals: TOKEN_DECIMALS,
      initial_supply_whole: TOKEN_INITIAL_SUPPLY,
      initial_supply_base_units: TOKEN_INITIAL_SUPPLY * 10 ** TOKEN_DECIMALS,
    },
    treasury: treasury.toString(),
    account_known: !!account?.account,
    note: account?.account
      ? "Account exists. Fund it via the faucet if balance is 0, then re-run with --mode execute."
      : "No Hedera account exists for this EVM address yet — fund it via the web faucet first (it auto-creates the account).",
  });
  process.exit(0);
}

if (mode === "execute") {
  const balanceHex = await rpc("eth_getBalance", [evmAddress, "latest"]);
  if (BigInt(balanceHex) === 0n) {
    fail("BLOCKED: 0 test HBAR. Fund the wallet via https://portal.hedera.com/faucet first.");
  }
  const account = await mirrorAccount(evmAddress);
  if (!account?.account) {
    fail("BLOCKED: no Hedera account exists for this EVM address yet (fund it via the faucet first).");
  }
  const operatorKey = readOperatorKey();
  const operatorId = AccountId.fromString(account.account);
  const client = Client.forTestnet().setOperator(operatorId, operatorKey);
  const tx = new TokenCreateTransaction()
    .setTokenName(TOKEN_NAME)
    .setTokenSymbol(TOKEN_SYMBOL)
    .setDecimals(TOKEN_DECIMALS)
    .setInitialSupply(TOKEN_INITIAL_SUPPLY)
    .setTreasuryAccountId(operatorId)
    .setAdminKey(operatorKey.publicKey)
    .setSupplyKey(operatorKey.publicKey);
  const txResponse = await tx.execute(client);
  const receipt = await txResponse.getReceipt(client);
  const tokenId = receipt.tokenId?.toString() || null;
  if (!tokenId) fail("No tokenId in receipt — token creation did not confirm.");
  const verifyRes = await fetch(`${MIRROR}/api/v1/tokens/${tokenId}`);
  const tokenInfo = verifyRes.ok ? await verifyRes.json() : null;
  const outDir = arg("--out-dir", null);
  const result = {
    mode: "execute",
    executed: true,
    network: "Hedera testnet (chain 296)",
    token_id: tokenId,
    token_name: TOKEN_NAME,
    token_symbol: TOKEN_SYMBOL,
    decimals: TOKEN_DECIMALS,
    initial_supply_whole: TOKEN_INITIAL_SUPPLY,
    treasury_account: operatorId.toString(),
    transaction_id: txResponse.transactionId.toString(),
    hashscan_url: `https://hashscan.io/testnet/token/${tokenId}`,
    mirror_verified: !!tokenInfo && tokenInfo.token_id === tokenId,
    status: receipt.status?.toString() || null,
  };
  if (outDir) {
    fs.mkdirSync(outDir, { recursive: true });
    fs.writeFileSync(`${outDir}/hedera-token-receipt.json`, JSON.stringify(result, null, 2));
  }
  out(result);
  process.exit(0);
}

fail(`unknown --mode ${mode} (expected check | dry-run | execute)`);
