"""Unit tests for the ENS identity check (mocked resolver — no network)."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from agent import identity

ENSDATA_FIXTURE = {
    # Shape observed live from https://api.ensdata.net/artdizy.base.eth, 2 Dec 2026.
    "address": "0x00F9C5776f4D4B9De0972161089165313f9b3438",
    "avatar": "ipfs://bafkreigvpe4f4xe2b3p7jiwpb2wopuv6nzdfiojqbmw6zl2f3mdumcoiti",
    "description": "cryptoenthusiast",
    "ens": "artdizy.base.eth",
}


class TestVerifyEns(unittest.TestCase):
    def test_resolves_to_owner_wallet(self):
        with mock.patch.object(identity, "_get_json", return_value=dict(ENSDATA_FIXTURE)):
            v = identity.verify_ens()
        self.assertTrue(v["verified"])
        self.assertEqual(v["resolved_address"], "0x00F9C5776f4D4B9De0972161089165313f9b3438")
        self.assertEqual(v["ens"], "artdizy.base.eth")
        self.assertEqual(v["description"], "cryptoenthusiast")

    def test_mismatch_is_not_verified(self):
        bad = dict(ENSDATA_FIXTURE, address="0x0000000000000000000000000000000000000000")
        with mock.patch.object(identity, "_get_json", return_value=bad):
            v = identity.verify_ens()
        self.assertFalse(v["verified"])

    def test_network_failure_reports_instead_of_crashing(self):
        with mock.patch.object(identity, "_get_json", side_effect=RuntimeError("down")):
            v = identity.verify_ens()
        self.assertFalse(v["verified"])
        self.assertIsNone(v["resolved_address"])
        self.assertIn("down", v["error"])

    def test_identity_card_is_publishable(self):
        with mock.patch.object(identity, "_get_json", return_value=dict(ENSDATA_FIXTURE)):
            v = identity.verify_ens()
        card = identity.identity_card(v)
        self.assertEqual(card["ens"], "artdizy.base.eth")
        self.assertTrue(card["ens_verified"])
        self.assertNotIn("private", str(card).lower())


if __name__ == "__main__":
    unittest.main()
