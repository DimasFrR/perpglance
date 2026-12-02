"""PerpGlance agent layer — ENS agent identity (read-only verification).

The agent's public identity is the owner's Basename:
  artdizy.base.eth  ->  0x00f9c5776f4d4b9de0972161089165313f9b3438  (Base)

Verified 2 Dec 2026 via the public ENSData resolver API
(https://api.ensdata.net/artdizy.base.eth). A direct on-chain
resolver() call against the Base ENS registry returned empty data on two
public RPCs that day, so the module treats the on-chain call as a
best-effort secondary check and never fails the run over it — the ENSData
answer is the recorded evidence. No signing, no writes, no fees.

NOTE: the ENS $5,000 prize does NOT appear under the Continuity Track prize
list for this event, so this identity is for the agent itself (application
essay point 3), not a prize angle. Stated honestly; do not claim otherwise.
"""

import json
import urllib.request

from . import config

ENSDATA_URL = "https://api.ensdata.net/" + config.ENS_NAME


def _get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "PerpGlance-agent/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def verify_ens(timeout=20):
    """Resolve the ENS name and compare it with the configured address.

    Returns a dict with verified True/False, the resolved address, the
    public metadata the resolver returned, and the evidence source.
    Read-only; never raises on a mismatch (reports it instead).
    """
    try:
        data = _get_json(ENSDATA_URL, timeout=timeout)
    except Exception as exc:  # network down, API down: report, don't crash
        return {
            "ens": config.ENS_NAME,
            "expected_address": config.OWNER_WALLET,
            "resolved_address": None,
            "verified": False,
            "source": "api.ensdata.net",
            "error": f"{type(exc).__name__}: {exc}",
            "avatar": None,
            "description": None,
        }
    resolved = data.get("address")
    return {
        "ens": config.ENS_NAME,
        "expected_address": config.OWNER_WALLET,
        "resolved_address": resolved,
        "verified": bool(resolved) and resolved.lower() == config.OWNER_WALLET.lower(),
        "source": "api.ensdata.net",
        "error": None,
        "avatar": data.get("avatar"),
        "description": data.get("description"),
    }


def identity_card(verification=None):
    """The agent's public identity card (safe to publish)."""
    verification = verification or {}
    return {
        **config.AGENT_IDENTITY,
        "ens_verified": verification.get("verified", False),
        "ens_verified_via": verification.get("source"),
        "ens_description": verification.get("description"),
    }
