"""Unit tests for the Hedera wrapper (mocked subprocess/network; no keys).

The Node action script itself is exercised live (check + dry-run) by the
staging runner, not here: these tests cover the wrapper's gating and
parsing logic only.
"""

import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from agent import hedera


class TestHederaWrapper(unittest.TestCase):
    def test_execute_refuses_unfunded_without_spawning_node(self):
        with mock.patch.object(hedera, "funded", return_value=False):
            with mock.patch.object(
                hedera.subprocess, "run",
                side_effect=AssertionError("node must not run while unfunded"),
            ):
                result = hedera.run_hedera_action("execute")
        self.assertFalse(result["executed"])
        self.assertIn("0 test HBAR", result["error"])
        self.assertIn("portal.hedera.com/faucet", result["error"])

    def test_execute_runs_node_when_funded(self):
        receipt = {
            "mode": "execute",
            "executed": True,
            "token_id": "0.0.123456",
            "hashscan_url": "https://hashscan.io/testnet/token/0.0.123456",
        }
        proc = mock.Mock(returncode=0, stdout=json.dumps(receipt), stderr="")
        with mock.patch.object(hedera, "funded", return_value=True):
            with mock.patch.object(hedera.subprocess, "run", return_value=proc) as run:
                result = hedera.run_hedera_action("execute", out_dir="/tmp/x")
        self.assertTrue(result["executed"])
        self.assertEqual(result["token_id"], "0.0.123456")
        argv = run.call_args[0][0]
        self.assertEqual(argv[:2], ["node", hedera.NODE_SCRIPT])
        self.assertIn("execute", argv)
        # The key is never passed as an argv value.
        self.assertNotIn("0x", " ".join(argv))

    def test_node_failure_is_reported(self):
        proc = mock.Mock(returncode=1, stdout="", stderr="Error: boom")
        with mock.patch.object(hedera, "funded", return_value=True):
            with mock.patch.object(hedera.subprocess, "run", return_value=proc):
                result = hedera.run_hedera_action("execute")
        self.assertFalse(result["executed"])
        self.assertIn("boom", result["error"])

    def test_parse_nested_json_output(self):
        # Regression: the old parser sliced from the LAST "{" and lost the
        # outer object (token came back None).
        nested = (
            '{"mode": "dry-run", "executed": false, '
            '"token": {"name": "PGAT", "symbol": "PGAT"}}'
        )
        result = hedera._parse_json_output(nested)
        self.assertEqual(result["token"]["name"], "PGAT")
        self.assertEqual(result["mode"], "dry-run")
        self.assertEqual(hedera._parse_json_output(""), {})
        self.assertEqual(hedera._parse_json_output("not json"), {})

    def test_balance_parsing(self):
        # eth_getBalance returns hex wei; 100 HBAR = 10_000_000_000 tinybars.
        body = json.dumps({"jsonrpc": "2.0", "result": "0x2540be400", "id": 1}).encode()

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return body

        with mock.patch.object(hedera.urllib.request, "urlopen", return_value=FakeResp()):
            self.assertEqual(hedera.hedera_balance_tinybars(), 10_000_000_000)


if __name__ == "__main__":
    unittest.main()
