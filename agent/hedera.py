"""PerpGlance agent layer — Hedera testnet DeFi action (Python wrapper).

The action itself is a Node script (agent/hedera/token-create.mjs) using
the official Hiero JS SDK (@hiero-ledger/sdk): it creates a fungible HTS
token (PerpGlance Agent Token, PGAT) on Hedera TESTNET and verifies it on
the mirror node. That is the >=1 DeFi action the Smartest DeFi Agent prize
requires (agent decides + executes a DeFi action on Hedera testnet).

Funding (the one step the agent cannot do alone): the trading wallet holds
0 test HBAR on Hedera testnet (verified 2 Dec 2026 — no account exists yet
for 0x7C84...8076). Fund it first, either:
  - Web faucet (browser, ~1 min): https://portal.hedera.com/faucet
    -> paste the EVM address, click RECEIVE 100 TESTNET HBAR. Auto-creates
    the (hollow) account; the first signed tx completes it.
  - Faucet API (needs a Hedera Portal Personal Access Token — human signup):
    POST https://portal.hedera.com/api/disbursement/cli
    {"address": "0x7C84...", "amount": 100, "network": "testnet"}.
This wrapper refuses to execute while the balance is 0 (pre-flight check).

The operator key is read from disk at runtime only (same testnet key file
as the Hyperliquid side) and is never printed, logged, or committed.
"""

import json
import os
import subprocess
import urllib.request

from . import config

NODE_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hedera", "token-create.mjs")
KEY_FILE = os.path.expanduser(config.KEY_FILE)


def hedera_balance_tinybars(evm_address=None):
    """Test HBAR balance (tinybars) of the EVM address via the JSON-RPC relay."""
    payload = {
        "jsonrpc": "2.0",
        "method": "eth_getBalance",
        "params": [evm_address or config.TEST_WALLET, "latest"],
        "id": 1,
    }
    req = urllib.request.Request(
        config.HEDERA_TESTNET_RPC,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode())
    return int(data["result"], 16)


def funded():
    """True when the trading wallet holds any test HBAR on Hedera testnet."""
    try:
        return hedera_balance_tinybars() > 0
    except Exception:
        return False


def run_hedera_action(mode, out_dir=None):
    """Run the Node action script. mode: check | dry-run | execute.

    Returns the parsed receipt JSON (or the check/dry-run summary).
    mode=execute refuses outright when the wallet is unfunded.
    The key is passed to Node ONLY as a file path (env var), never as a
    value in argv, stdout, or this wrapper's logs.
    """
    if mode not in ("check", "dry-run", "execute"):
        raise ValueError(f"unknown mode {mode!r}")
    if mode == "execute" and not funded():
        return {
            "mode": "execute",
            "executed": False,
            "error": "BLOCKED: 0 test HBAR on Hedera testnet. Fund the wallet "
            f"first via {config.HEDERA_FAUCET_WEB} (100 test HBAR, browser) "
            "or the Faucet API, then re-run.",
        }
    env = dict(os.environ)
    env["HEDERA_OPERATOR_KEY_FILE"] = KEY_FILE
    env["HEDERA_OPERATOR_EVM_ADDRESS"] = config.TEST_WALLET
    cmd = ["node", NODE_SCRIPT, "--mode", mode]
    if out_dir:
        cmd += ["--out-dir", out_dir]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env)
    result = _parse_json_output(proc.stdout)
    if proc.returncode != 0:
        result.setdefault("error", (proc.stderr.strip() or proc.stdout.strip())[-500:])
        result.setdefault("mode", mode)
        result.setdefault("executed", False)
    return result


def _parse_json_output(stdout):
    """Parse the Node script's stdout (a single JSON object)."""
    text = (stdout or "").strip()
    if not text:
        return {}
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        pass
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[text.find("{"):])
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}
