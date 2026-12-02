"""PerpGlance agent layer — risk policy engine (pure, no I/O, no signing).

Given a position snapshot (from monitor.py) and the policy in config.py,
decide exactly one action. Pure functions so they are unit-testable without
any network, wallet, or key.

Actions:
  HOLD        — nothing to do (safe, no position, or unfunded).
  ALERT       — tell the user (lens log + run output); no order.
  CLOSE_HALF  — hedge: reduce-only sell of 50% of the position.
  CLOSE_ALL   — reduce-only sell of 100% of the position.

Safety rules (non-negotiable):
  - No position            -> HOLD (reason "no-position").
  - accountValue < gate     -> HOLD (reason "unfunded") — never trade on $0.
  - auto_close off (default) -> the agent NEVER orders; worst case is ALERT.
  - CLOSE_* only when auto_close is on AND the account is funded.
"""

from decimal import Decimal

from . import config


def liq_distance_pct(mark, liq_px, is_long=True):
    """Liquidation distance in percent. Mirrored for shorts.

    Long:  (mark - liq) / mark * 100.  Short: (liq - mark) / mark * 100.
    Returns a Decimal; negative means already past liquidation.
    """
    mark = Decimal(str(mark))
    liq_px = Decimal(str(liq_px))
    if mark <= 0:
        return Decimal("0")
    if is_long:
        return (mark - liq_px) / mark * Decimal("100")
    return (liq_px - mark) / mark * Decimal("100")


def lens_status_word(distance_pct):
    """The one word the lens shows. Matches index.html (WARN_AT = 10)."""
    return "AMAN" if Decimal(str(distance_pct)) >= Decimal(str(config.WARN_DISTANCE_PCT)) else "MENIPIS"


def evaluate(position, account_value, funding_rate=None, auto_close=None):
    """Decide the action for one position snapshot.

    position: dict with keys coin, side ("LONG"/"SHORT"), size (Decimal/str),
        mark, liq_px, leverage — or None when there is no position.
    account_value: Decimal/str, perps accountValue in USD.
    funding_rate: Decimal/str or None (per-8h funding fraction).
    auto_close: bool or None (None -> config.AUTO_CLOSE).

    Returns a dict: {action, reason, distance_pct, lens_status, details}.
    """
    if auto_close is None:
        auto_close = config.AUTO_CLOSE
    acct = Decimal(str(account_value))

    if position is None:
        return _decision("HOLD", "no-position", None, details="No open position.")

    is_long = str(position.get("side", "LONG")).upper() != "SHORT"
    dist = liq_distance_pct(position["mark"], position["liq_px"], is_long=is_long)
    word = lens_status_word(dist)

    # Funding gate first: an empty account can never trade.
    gate = Decimal(str(config.NOTIONAL_USD)) / Decimal(str(config.LEVERAGE))
    if acct < gate:
        return _decision(
            "ALERT" if dist < Decimal(str(config.WARN_DISTANCE_PCT)) else "HOLD",
            "unfunded",
            dist,
            lens_status=word,
            details=(
                f"accountValue ${acct} < ${gate} margin gate "
                f"(${config.NOTIONAL_USD} notional at {config.LEVERAGE}x). "
                "No order possible; fund the wallet first."
            ),
        )

    if dist >= Decimal(str(config.WARN_DISTANCE_PCT)):
        action, reason = "HOLD", "safe"
    elif dist >= Decimal(str(config.WATCH_DISTANCE_PCT)):
        action, reason = "ALERT", "watch"
    elif dist >= Decimal(str(config.CRITICAL_DISTANCE_PCT)):
        action, reason = ("CLOSE_HALF", "warning-auto-close") if auto_close else ("ALERT", "warning")
    else:
        action, reason = ("CLOSE_ALL", "critical-auto-close") if auto_close else ("ALERT", "critical")

    details = (
        f"{position.get('coin', config.COIN)} {position.get('side', 'LONG')} "
        f"size {position.get('size')} @ mark ${position.get('mark')}, "
        f"liq ${position.get('liq_px')}, distance {dist:.2f}% ({word})."
    )
    if funding_rate is not None and abs(Decimal(str(funding_rate))) >= Decimal(str(config.FUNDING_ALERT_ABS)):
        details += f" Funding {funding_rate} per 8h is extreme — alert worthy."

    return _decision(action, reason, dist, lens_status=word, details=details)


def funding_alert(funding_rate):
    """True when |funding| per 8h is extreme enough to alert on."""
    if funding_rate is None:
        return False
    return abs(Decimal(str(funding_rate))) >= Decimal(str(config.FUNDING_ALERT_ABS))


def _decision(action, reason, distance_pct, lens_status=None, details=""):
    return {
        "action": action,
        "reason": reason,
        "distance_pct": None if distance_pct is None else float(distance_pct),
        "lens_status": lens_status,
        "details": details,
    }
