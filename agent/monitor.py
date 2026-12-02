"""PerpGlance agent layer — autonomous monitor (read-only, no signing).

Polls the Hyperliquid TESTNET public API and computes, per open position:
liquidation distance, the lens status word, funding rate and open interest.
Never signs, never orders, never deposits. Works in SAMPLE mode (empty
account) — it just reports "no position / unfunded" honestly.

Live shapes (verified 2 Dec 2026):
  metaAndAssetCtxs -> [{"universe": [...]}, [{"markPx": "66.629",
    "funding": "0.0", "openInterest": "36.52", ...}]]
  clearinghouseState -> {"marginSummary": {"accountValue": "0.0", ...},
    "assetPositions": [{"position": {"coin": "HYPE", "szi": "...",
    "entryPx": "...", "liquidationPx": "...", "leverage": {"value": 3},
    "unrealizedPnl": "...", "marginUsed": "..."}}]}
"""

import json
import os
import time
import urllib.request
from decimal import Decimal

from . import config
from . import policy


def _post(payload, timeout=20):
    req = urllib.request.Request(
        config.HL_TESTNET_API + "/info",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def fetch_clearinghouse_state(wallet=None):
    """Perps account state for a wallet (public read)."""
    return _post({"type": "clearinghouseState", "user": wallet or config.TEST_WALLET})


def fetch_meta_and_asset_ctxs():
    """Perps universe + per-coin ctx (mark, funding, open interest)."""
    return _post({"type": "metaAndAssetCtxs"})


def fetch_all_mids():
    """All mid prices (fallback when ctxs are unavailable)."""
    return _post({"type": "allMids"})


def coin_ctx(meta_and_ctxs, coin=None):
    """(universe_entry, ctx) for one coin out of a metaAndAssetCtxs reply."""
    coin = coin or config.COIN
    # metaAndAssetCtxs replies as [{"universe": [...]}, [{ctx}, ...]].
    universe = meta_and_ctxs[0].get("universe", [])
    ctxs = meta_and_ctxs[1]
    for entry, ctx in zip(universe, ctxs):
        if entry.get("name") == coin:
            return entry, ctx
    raise KeyError(f"{coin} not in perps universe")


def open_positions(state):
    """Non-zero asset positions from a clearinghouseState reply."""
    out = []
    for p in state.get("assetPositions", []):
        pos = p.get("position", {})
        if Decimal(str(pos.get("szi", "0"))) != 0:
            out.append(pos)
    return out


def position_snapshot(pos, mark):
    """One position -> the snapshot the policy engine consumes."""
    szi = Decimal(str(pos.get("szi", "0")))
    is_long = szi > 0
    liq_px = pos.get("liquidationPx")
    mark = Decimal(str(mark))
    dist = None
    if liq_px is not None:
        dist = policy.liq_distance_pct(mark, liq_px, is_long=is_long)
    return {
        "coin": pos.get("coin", config.COIN),
        "side": "LONG" if is_long else "SHORT",
        "size": str(abs(szi)),
        "entry": str(pos.get("entryPx")),
        "mark": str(mark),
        "liq_px": None if liq_px is None else str(liq_px),
        "leverage": (pos.get("leverage") or {}).get("value"),
        "unrealized_pnl": str(pos.get("unrealizedPnl", "0")),
        "margin_used": str(pos.get("marginUsed", "0")),
        "distance_pct": None if dist is None else float(dist),
        "lens_status": None if dist is None else policy.lens_status_word(dist),
    }


def snapshot(wallet=None, auto_close=None):
    """Full monitor snapshot: account + positions + funding + OI + decisions.

    Pure reads. Returns a JSON-serialisable dict and never raises on an
    empty account (the normal SAMPLE-mode state).
    """
    state = fetch_clearinghouse_state(wallet)
    meta_ctxs = fetch_meta_and_asset_ctxs()
    _, ctx = coin_ctx(meta_ctxs)
    mark = Decimal(str(ctx.get("markPx", "0")))
    funding = ctx.get("funding")
    oi = ctx.get("openInterest")

    acct = Decimal(str(state.get("marginSummary", {}).get("accountValue", "0")))
    positions = [position_snapshot(p, mark) for p in open_positions(state)]

    decisions = []
    for snap in positions:
        decisions.append(
            policy.evaluate(
                {
                    "coin": snap["coin"],
                    "side": snap["side"],
                    "size": snap["size"],
                    "mark": snap["mark"],
                    "liq_px": snap["liq_px"],
                },
                acct,
                funding_rate=funding,
                auto_close=auto_close,
            )
        )
    if not positions:
        decisions.append(
            policy.evaluate(None, acct, funding_rate=funding, auto_close=auto_close)
        )

    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mode": "SAMPLE",  # flipped to REAL only when a real-close proof exists
        "wallet": wallet or config.TEST_WALLET,
        "network": "Hyperliquid testnet",
        "account_value_usd": str(acct),
        "mark": {config.COIN: str(mark)},
        "funding_per_8h": {config.COIN: funding},
        "open_interest": {config.COIN: oi},
        "funding_alert": policy.funding_alert(funding),
        "positions": positions,
        "decisions": decisions,
    }


def write_snapshot(snap, out_dir):
    """Write the snapshot JSON to a local out dir (never committed)."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "agent-state.json")
    with open(path, "w") as f:
        json.dump(snap, f, indent=2)
    return path
