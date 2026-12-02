"""PerpGlance agent layer — trade execution (Hyperliquid TESTNET only).

Reduce-only market IOC orders (close / hedge) via the official
hyperliquid-python-sdk. Same proven approach as the Day-3 trade script:
same funding gate, same sizing, same slippage handling — repackaged here
so the public repo carries the full agent, not just the lens page.

SAFETY (non-negotiable):
  - TESTNET ONLY: the API URL is asserted to be the testnet URL.
  - Default mode is DRY-RUN: the order is built and printed, never signed.
  - The private key is read from disk at signing time only (KEY_FILE) and
    is never printed, logged, or written anywhere. The key file is NOT in
    this repo and must never be committed.
  - Funding gate: refuse to trade while accountValue < NOTIONAL / LEVERAGE.
  - No deposits, no opens for speculation: this module only CLOSES
    (reduce-only) an existing position. Opens live in the Day-3 proof
    script, not here.
"""

import json
import os
import time
from decimal import Decimal, ROUND_DOWN, ROUND_UP

from . import config

TESTNET_API_URL = config.HL_TESTNET_API
WALLET = config.TEST_WALLET
KEY_FILE = os.path.expanduser(config.KEY_FILE)
COIN = config.COIN
NOTIONAL_USD = Decimal(str(config.NOTIONAL_USD))
LEVERAGE = config.LEVERAGE
SLIPPAGE = Decimal(str(config.SLIPPAGE))


def ts():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def funding_gate(account_value):
    """True when the account may trade: accountValue >= NOTIONAL/LEVERAGE."""
    return Decimal(str(account_value)) >= NOTIONAL_USD / Decimal(str(LEVERAGE))


def required_margin():
    return NOTIONAL_USD / Decimal(str(LEVERAGE))


def build_close_order(mark, size, is_long=True):
    """Pure order construction (no network, no signing).

    Returns the exact order fields a reduce-only market IOC close would
    send: side, size (rounded down to 2dp — HYPE szDecimals), limit price
    with slippage buffer (2dp). Sell when closing a long, buy when closing
    a short.
    """
    mark = Decimal(str(mark))
    # Size: always round DOWN (never over-size a reduce-only close).
    size = Decimal(str(size)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    # Price: round toward the aggressive side so the IOC is likelier to fill
    # (down for a sell, up for a buy). The limit is only a slippage bound.
    px = mark * (Decimal("1") - SLIPPAGE) if is_long else mark * (Decimal("1") + SLIPPAGE)
    px = px.quantize(Decimal("0.01"), rounding=ROUND_DOWN if is_long else ROUND_UP)
    return {
        "coin": COIN,
        "is_buy": not is_long,
        "sz": float(size),
        "px": float(px),
        "order_type": {"limit": {"tif": "Ioc"}},
        "reduce_only": True,
        "mark": str(mark),
    }


def read_key():
    """Read the testnet key from disk (signing time only). Never log it."""
    with open(KEY_FILE) as f:
        key = f.read().strip()
    if not key.startswith("0x"):
        key = "0x" + key
    return key


def check_state():
    """Read-only account state (no key, no signing). Returns a summary dict."""
    from hyperliquid.info import Info
    from hyperliquid.utils import constants

    assert constants.TESTNET_API_URL == TESTNET_API_URL, "SDK URL is not testnet"
    info = Info(TESTNET_API_URL, skip_ws=True)
    state = info.user_state(WALLET)
    acct = Decimal(str(state["marginSummary"]["accountValue"]))
    positions = [
        p["position"]
        for p in state.get("assetPositions", [])
        if Decimal(str(p["position"].get("szi", "0"))) != 0
    ]
    mark = Decimal(str(info.all_mids()[COIN]))
    return {
        "wallet": WALLET,
        "account_value_usd": str(acct),
        "positions": positions,
        "mark": str(mark),
        "funded": funding_gate(acct),
        "required_margin_usd": str(required_margin()),
        "checked_at": ts(),
    }


def dry_run_close(mark, size, is_long=True):
    """Build (do not send) the reduce-only close order. No signing."""
    order = build_close_order(mark, size, is_long=is_long)
    return {"mode": "DRY-RUN", "would_send": order, "signed": False, "sent": False}


def live_close(size, is_long=True, _state=None):
    """Send the reduce-only close order on TESTNET. Requires a funded account.

    Reads the key from disk, asserts it matches the trading wallet, sends
    one market IOC reduce-only order, re-checks the position, and returns
    the receipt dict (order response + position after close). Refuses
    outright when the funding gate fails — before any key is read or any
    SDK import happens (pass _state in tests to exercise the gate offline).
    """
    if _state is None:
        state = check_state()
    else:
        state = _state
    if not funding_gate(state["account_value_usd"]):
        return {
            "sent": False,
            "error": "BLOCKED by funding gate: accountValue "
            f"{state['account_value_usd']} < required margin "
            f"{required_margin()}. No order placed.",
            "state": state,
        }
    from hyperliquid.exchange import Exchange
    from hyperliquid.utils import constants
    from eth_account import Account

    assert constants.TESTNET_API_URL == TESTNET_API_URL, "SDK URL is not testnet"
    key = read_key()
    account = Account.from_key(key)
    assert account.address.lower() == WALLET.lower(), "key does not match trading wallet"
    exchange = Exchange(account, TESTNET_API_URL, account_address=WALLET)
    order = build_close_order(state["mark"], size, is_long=is_long)
    resp = exchange.order(
        order["coin"],
        order["is_buy"],
        order["sz"],
        order["px"],
        order["order_type"],
        reduce_only=True,
    )
    time.sleep(3)
    after = check_state()
    still_open = [
        p for p in after["positions"] if p.get("coin") == COIN
    ]
    receipt = {
        "sent": True,
        "order": order,
        "order_response": resp,
        "position_after_close": still_open or None,
        "real_close": not still_open,
        "account_value_after_usd": after["account_value_usd"],
        "closed_at": ts(),
        "explorer_address_url": f"{config.HL_TESTNET_EXPLORER}/address/{WALLET}",
    }
    return receipt


def write_receipt(receipt, out_dir):
    """Write a receipt JSON to a local out dir (never committed)."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "agent-close-receipt.json")
    with open(path, "w") as f:
        json.dump(receipt, f, indent=2)
    return path
