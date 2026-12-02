"""Unit tests for trade execution (pure order math + gates; no keys, no network).

The funding gate and the dry-run path are tested without the Hyperliquid
SDK. live_close is tested only for the gate refusal (check_state mocked);
a real send is never attempted in tests.
"""

import os
import sys
import unittest
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from agent import execute


class TestFundingGate(unittest.TestCase):
    def test_zero_is_blocked(self):
        self.assertFalse(execute.funding_gate("0"))

    def test_below_margin_is_blocked(self):
        self.assertFalse(execute.funding_gate("3.33"))  # needs >= 10/3

    def test_at_margin_is_allowed(self):
        self.assertTrue(execute.funding_gate("3.34"))
        self.assertTrue(execute.funding_gate("10"))


class TestBuildCloseOrder(unittest.TestCase):
    def test_long_close_sells_below_mark(self):
        o = execute.build_close_order("66.63", "0.15", is_long=True)
        self.assertEqual(o["coin"], "HYPE")
        self.assertFalse(o["is_buy"])
        self.assertEqual(o["sz"], 0.15)
        # 66.63 * 0.98 = 65.2974 -> 65.29 (rounded down, sell side)
        self.assertEqual(o["px"], 65.29)
        self.assertTrue(o["reduce_only"])
        self.assertEqual(o["order_type"], {"limit": {"tif": "Ioc"}})

    def test_short_close_buys_above_mark(self):
        o = execute.build_close_order("66.63", "0.15", is_long=False)
        self.assertTrue(o["is_buy"])
        # 66.63 * 1.02 = 67.9626 -> 67.97 (rounded up, buy side)
        self.assertEqual(o["px"], 67.97)

    def test_size_rounds_down(self):
        o = execute.build_close_order("66.63", "0.157", is_long=True)
        self.assertEqual(o["sz"], 0.15)  # never over-size a reduce-only close

    def test_dry_run_never_signs_or_sends(self):
        d = execute.dry_run_close("66.63", "0.15", is_long=True)
        self.assertEqual(d["mode"], "DRY-RUN")
        self.assertFalse(d["signed"])
        self.assertFalse(d["sent"])
        self.assertIn("would_send", d)


class TestLiveCloseGate(unittest.TestCase):
    def test_live_close_refuses_unfunded_without_touching_key(self):
        unfunded = {
            "wallet": execute.WALLET,
            "account_value_usd": "0.0",
            "positions": [],
            "mark": "66.63",
            "funded": False,
            "required_margin_usd": str(execute.required_margin()),
            "checked_at": "x",
        }
        with mock.patch.object(execute, "read_key",
                              side_effect=AssertionError("key must not be read")):
            receipt = execute.live_close("0.15", is_long=True, _state=unfunded)
        self.assertFalse(receipt["sent"])
        self.assertIn("BLOCKED", receipt["error"])


if __name__ == "__main__":
    unittest.main()
