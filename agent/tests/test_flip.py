"""Unit tests for the REAL-mode flip (reads workspace files as TEXT only).

Verifies the existing Day-3 flip mechanism is intact and the page is
honestly in SAMPLE mode — without executing any of the repo's JavaScript.
The flip script (hidden_files/embed-real-close.js) embeds the proof from
hidden_files/day3-real-close.json into files/perpglance/index.html only
when real_close=true; today the proof says false, so REAL_CLOSE must be
null in both the workspace copy and the repo checkout.
"""

import json
import os
import re
import unittest

GOAL = os.path.expanduser(
    "~/workspace/goals/even-realities-g2-hackathon-4-concepts-choose-a-track"
)
PROOF = os.path.join(GOAL, "hidden_files", "day3-real-close.json")
WORKSPACE_HTML = os.path.join(GOAL, "files", "perpglance", "index.html")
REPO_HTML = os.path.expanduser("~/workspace/perpglance/index.html")
BEGIN = "/* __REAL_CLOSE_BEGIN__ */"
END = "/* __REAL_CLOSE_END__ */"
SECRET_RE = re.compile(r"private[_-]?key|api[_-]?key|seed|mnemonic|signature", re.I)


def real_close_block(html):
    m = re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), html, re.S)
    assert m, "REAL_CLOSE markers missing from index.html"
    return m.group(1)


class TestFlip(unittest.TestCase):
    def test_proof_says_sample(self):
        with open(PROOF) as f:
            raw = json.load(f)
        self.assertIs(raw.get("real_close"), False)
        self.assertIsNone(raw.get("close_tx_hash"))

    def test_workspace_page_is_sample(self):
        with open(WORKSPACE_HTML) as f:
            html = f.read()
        block = real_close_block(html)
        self.assertIn("const REAL_CLOSE = null;", block)
        self.assertNotRegex(block, SECRET_RE)

    def test_repo_page_is_sample(self):
        with open(REPO_HTML) as f:
            html = f.read()
        block = real_close_block(html)
        self.assertIn("const REAL_CLOSE = null;", block)
        self.assertNotRegex(block, SECRET_RE)

    def test_flip_script_is_fail_closed(self):
        # Read-only check of the embed script's own rules: it must fail
        # closed on secret-looking fields and require a valid tx + https URL.
        with open(os.path.join(GOAL, "hidden_files", "embed-real-close.js")) as f:
            src = f.read()
        self.assertIn("FORBIDDEN", src)
        self.assertIn("real_close !== true", src)
        self.assertIn("0x[0-9a-fA-F]", src)
        self.assertIn("https://", src)


if __name__ == "__main__":
    unittest.main()
