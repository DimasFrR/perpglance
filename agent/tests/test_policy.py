"""Unit tests for the risk policy engine (pure — no network, no keys)."""

import os
import sys
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from agent import config, policy


def pos(mark="66.63", liq="60.00", side="LONG", size="0.15"):
    return {"coin": "HYPE", "side": side, "size": size, "mark": mark, "liq_px": liq}


class TestDistance(unittest.TestCase):
    def test_long_distance(self):
        # (66.629 - 21.62) / 66.629 * 100 = 67.55% (the lens example mark)
        d = policy.liq_distance_pct("66.629", "21.62", is_long=True)
        self.assertAlmostEqual(float(d), 67.55, places=1)

    def test_short_distance_is_mirrored(self):
        d = policy.liq_distance_pct("66.629", "72.00", is_long=False)
        self.assertAlmostEqual(float(d), 8.06, places=1)

    def test_negative_when_past_liquidation(self):
        self.assertLess(policy.liq_distance_pct("20.00", "21.62", is_long=True), 0)

    def test_zero_mark_is_zero(self):
        self.assertEqual(policy.liq_distance_pct("0", "21.62"), Decimal("0"))


class TestLensWord(unittest.TestCase):
    def test_aman_at_ten(self):
        self.assertEqual(policy.lens_status_word("10.0"), "AMAN")
        self.assertEqual(policy.lens_status_word("67.5"), "AMAN")

    def test_menipis_below_ten(self):
        self.assertEqual(policy.lens_status_word("9.99"), "MENIPIS")
        self.assertEqual(policy.lens_status_word("0"), "MENIPIS")


class TestEvaluate(unittest.TestCase):
    def test_no_position_holds(self):
        d = policy.evaluate(None, "0")
        self.assertEqual((d["action"], d["reason"]), ("HOLD", "no-position"))

    def test_unfunded_never_trades(self):
        # Even at critical distance, a $0 account only alerts — never orders.
        d = policy.evaluate(pos(mark="21.90", liq="21.62"), "0.0", auto_close=True)
        self.assertEqual(d["action"], "ALERT")
        self.assertEqual(d["reason"], "unfunded")

    def test_safe_holds(self):
        # distance (66.63 - 55.00) / 66.63 = 17.45% -> SAFE
        d = policy.evaluate(pos(liq="55.00"), "10", auto_close=True)
        self.assertEqual((d["action"], d["reason"]), ("HOLD", "safe"))

    def test_watch_alerts(self):
        # distance (66.63-61.50)/66.63 = 7.7% -> WATCH
        d = policy.evaluate(pos(liq="61.50"), "10", auto_close=True)
        self.assertEqual((d["action"], d["reason"]), ("ALERT", "watch"))

    def test_warning_alert_only_by_default(self):
        # distance (66.63-64.00)/66.63 = 3.9% -> WARNING
        d = policy.evaluate(pos(liq="64.00"), "10", auto_close=False)
        self.assertEqual((d["action"], d["reason"]), ("ALERT", "warning"))

    def test_warning_closes_half_when_auto_close_on(self):
        d = policy.evaluate(pos(liq="64.00"), "10", auto_close=True)
        self.assertEqual((d["action"], d["reason"]), ("CLOSE_HALF", "warning-auto-close"))

    def test_critical_alert_only_by_default(self):
        # distance (66.63-65.50)/66.63 = 1.7% -> CRITICAL
        d = policy.evaluate(pos(liq="65.50"), "10", auto_close=False)
        self.assertEqual((d["action"], d["reason"]), ("ALERT", "critical"))

    def test_critical_closes_all_when_auto_close_on(self):
        d = policy.evaluate(pos(liq="65.50"), "10", auto_close=True)
        self.assertEqual((d["action"], d["reason"]), ("CLOSE_ALL", "critical-auto-close"))

    def test_default_is_alert_only(self):
        self.assertFalse(config.AUTO_CLOSE)
        d = policy.evaluate(pos(liq="65.50"), "10")  # auto_close=None -> config
        self.assertEqual(d["action"], "ALERT")

    def test_funding_alert_threshold(self):
        self.assertTrue(policy.funding_alert("0.001"))
        self.assertTrue(policy.funding_alert("-0.002"))
        self.assertFalse(policy.funding_alert("0.0009"))
        self.assertFalse(policy.funding_alert(None))


if __name__ == "__main__":
    unittest.main()
