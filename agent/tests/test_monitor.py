"""Unit tests for the monitor (mocked API — no network, no keys).

Fixtures use the real response shapes observed live on 2 Dec 2026
(HYPE mark 66.629, funding 0.0, OI 36.52, empty test-wallet account).
"""

import json
import os
import sys
import unittest
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from agent import monitor

META_AND_CTXS = [
    {"universe": [{"name": "HYPE", "szDecimals": 2, "maxLeverage": 50}]},
    [{"markPx": "66.629", "funding": "0.0", "openInterest": "36.52"}],
]
EMPTY_STATE = {
    "marginSummary": {"accountValue": "0.0"},
    "assetPositions": [],
    "crossMarginSummary": {"accountValue": "0.0"},
}
POSITION_STATE = {
    "marginSummary": {"accountValue": "10.0"},
    "assetPositions": [
        {
            "position": {
                "coin": "HYPE",
                "szi": "0.15",
                "entryPx": "60.00",
                "liquidationPx": "55.00",
                "leverage": {"value": 3},
                "unrealizedPnl": "0.99",
                "marginUsed": "3.33",
            }
        },
        {"position": {"coin": "HYPE", "szi": "0", "entryPx": "60.00"}},
    ],
}


class TestCoinCtx(unittest.TestCase):
    def test_picks_hype(self):
        entry, ctx = monitor.coin_ctx(META_AND_CTXS, "HYPE")
        self.assertEqual(ctx["markPx"], "66.629")
        self.assertEqual(ctx["funding"], "0.0")
        self.assertEqual(ctx["openInterest"], "36.52")

    def test_unknown_coin_raises(self):
        with self.assertRaises(KeyError):
            monitor.coin_ctx(META_AND_CTXS, "BTC")


class TestPositions(unittest.TestCase):
    def test_zero_size_filtered(self):
        self.assertEqual(len(monitor.open_positions(POSITION_STATE)), 1)

    def test_snapshot_math(self):
        snap = monitor.position_snapshot(
            monitor.open_positions(POSITION_STATE)[0], Decimal("66.629")
        )
        self.assertEqual(snap["side"], "LONG")
        self.assertEqual(snap["size"], "0.15")
        # (66.629 - 55) / 66.629 * 100 = 17.45%
        self.assertAlmostEqual(snap["distance_pct"], 17.45, places=1)
        self.assertEqual(snap["lens_status"], "AMAN")

    def test_short_snapshot(self):
        snap = monitor.position_snapshot(
            {"coin": "HYPE", "szi": "-0.5", "entryPx": "66.00",
             "liquidationPx": "72.00", "leverage": {"value": 3}},
            Decimal("66.629"),
        )
        self.assertEqual(snap["side"], "SHORT")
        self.assertAlmostEqual(snap["distance_pct"], 8.06, places=1)
        self.assertEqual(snap["lens_status"], "MENIPIS")


class TestSnapshot(unittest.TestCase):
    def _patch(self, state):
        return mock.patch.object(
            monitor, "_post",
            side_effect=lambda p: state if p["type"] == "clearinghouseState" else META_AND_CTXS,
        )

    def test_empty_account_snapshot(self):
        with self._patch(EMPTY_STATE):
            snap = monitor.snapshot()
        self.assertEqual(snap["account_value_usd"], "0.0")
        self.assertEqual(snap["positions"], [])
        self.assertEqual(snap["mark"]["HYPE"], "66.629")
        self.assertEqual(snap["funding_per_8h"]["HYPE"], "0.0")
        self.assertEqual(snap["open_interest"]["HYPE"], "36.52")
        self.assertFalse(snap["funding_alert"])
        self.assertEqual(snap["decisions"][0]["action"], "HOLD")
        self.assertEqual(snap["decisions"][0]["reason"], "no-position")

    def test_funded_position_snapshot(self):
        with self._patch(POSITION_STATE):
            snap = monitor.snapshot()
        self.assertEqual(len(snap["positions"]), 1)
        self.assertEqual(snap["decisions"][0]["action"], "HOLD")
        self.assertEqual(snap["decisions"][0]["reason"], "safe")

    def test_snapshot_is_json_serialisable(self):
        with self._patch(EMPTY_STATE):
            snap = monitor.snapshot()
        json.dumps(snap)  # must not raise


if __name__ == "__main__":
    unittest.main()
