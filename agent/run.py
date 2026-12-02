"""PerpGlance agent layer — orchestrator (read-only by default).

Modes:
  check    Monitor + policy + ENS verify + Hedera funding check. No signing,
           no orders, no deposits. This is the default and the SAMPLE-safe mode.
  dry-run  Everything in check, plus a preview of the reduce-only close order
           that WOULD be sent (built, never signed) and the Hedera token-create
           transaction that WOULD be broadcast (built, never sent).
  live     Actually enforce the policy (reduce-only close when WARNING /
           CRITICAL and auto-close is enabled). Requires --confirm-live AND
           config.AUTO_CLOSE True AND a funded account. Refuses otherwise.

The agent never deposits anything and never touches mainnet. State is
written to <out-dir>/agent-state.json (local only, never committed).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import config, execute, hedera, identity, monitor, policy  # noqa: E402


def proof_mode():
    """SAMPLE unless a real-close proof file exists locally with real_close=true."""
    path = os.path.expanduser(config.PROOF_JSON_LOCAL)
    try:
        with open(path) as f:
            raw = json.load(f)
        return "REAL" if raw.get("real_close") is True else "SAMPLE"
    except Exception:
        return "SAMPLE"


def main():
    ap = argparse.ArgumentParser(description="PerpGlance agent (Hyperliquid testnet + Hedera testnet).")
    ap.add_argument("--mode", choices=["check", "dry-run", "live"], default="check")
    ap.add_argument("--out-dir", default="agent-state")
    ap.add_argument("--confirm-live", action="store_true",
                    help="Required for --mode live, together with config.AUTO_CLOSE.")
    args = ap.parse_args()

    print(f"PerpGlance agent {config.AGENT_NAME} — mode {args.mode} — {config.ENS_NAME}")
    snap = monitor.snapshot(auto_close=config.AUTO_CLOSE if args.mode == "live" else False)
    snap["mode"] = proof_mode()
    snap["auto_close_enabled"] = bool(config.AUTO_CLOSE) and args.mode == "live"

    ens = identity.verify_ens()
    snap["identity"] = identity.identity_card(ens)
    print(f"ENS {config.ENS_NAME} -> {ens.get('resolved_address')} "
          f"(verified={ens.get('verified')}, via {ens.get('source')})")

    print(f"Hyperliquid testnet: accountValue ${snap['account_value_usd']}, "
          f"HYPE mark ${snap['mark'][config.COIN]}, funding "
          f"{snap['funding_per_8h'][config.COIN]}, OI {snap['open_interest'][config.COIN]}")
    for d in snap["decisions"]:
        print(f"  decision: {d['action']} ({d['reason']}) — {d['details']}")
    if not snap["positions"]:
        print("  no open position (SAMPLE state — nothing to close).")

    hb = hedera.run_hedera_action("check")
    snap["hedera"] = hb
    print(f"Hedera testnet: funded={hb.get('funded')} "
          f"(balance {hb.get('balance_hbar', '?')} tHBAR, "
          f"account {hb.get('account_id') or 'none yet'})")

    if args.mode == "dry-run":
        if snap["positions"]:
            pos = snap["positions"][0]
            preview = execute.dry_run_close(
                pos["mark"], pos["size"], is_long=(pos["side"] == "LONG")
            )
            snap["close_preview"] = preview
            print(f"  DRY-RUN close preview (NOT sent): {preview['would_send']}")
        else:
            print("  DRY-RUN: no position, so no close order to preview.")
        snap["hedera_dry_run"] = hedera.run_hedera_action("dry-run")
        print(f"  DRY-RUN Hedera token-create (NOT broadcast): "
              f"{snap['hedera_dry_run'].get('token')}")

    if args.mode == "live":
        if not args.confirm_live or not config.AUTO_CLOSE:
            print("LIVE REFUSED: needs --confirm-live AND config.AUTO_CLOSE=True "
                  "(default is alert-only). Nothing was sent.")
            snap["live"] = {"executed": False, "reason": "live-not-confirmed"}
        else:
            executed = []
            for pos, dec in zip(snap["positions"], snap["decisions"]):
                if dec["action"] in ("CLOSE_HALF", "CLOSE_ALL"):
                    size = float(pos["size"]) * (0.5 if dec["action"] == "CLOSE_HALF" else 1.0)
                    receipt = execute.live_close(size, is_long=(pos["side"] == "LONG"))
                    executed.append(receipt)
                    if receipt.get("sent"):
                        execute.write_receipt(receipt, args.out_dir)
                        print(f"  LIVE close sent: real_close={receipt.get('real_close')} "
                              f"(receipt in {args.out_dir}/agent-close-receipt.json)")
                    else:
                        print(f"  LIVE close blocked: {receipt.get('error')}")
            snap["live"] = {"executed": executed}

    path = monitor.write_snapshot(snap, args.out_dir)
    print(f"Snapshot written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
