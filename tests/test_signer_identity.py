"""The key that signs must be the key the record names."""

import argparse
import os
import tempfile
import unittest
from unittest.mock import patch

from seal.cli import cmd_sign
from seal.signer import SignatureResult
from seal.verifier import verify

KEY_A = "A" * 40
KEY_B = "B" * 40


class TestSignerIdentity(unittest.TestCase):

    def check(self, identity, signed_by):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "record-900.seal")
            with open(path, "w") as f:
                f.write("SEAL Ratification Record\nVersion: 0.6.0\n\nParty-B:\n"
                        f"  Identity: {identity}\n"
                        "  Attestation-Method: gpg-signature\n"
                        "  Attestation: See sig.asc\n\nTimestamp-Local: 2026-01-01T00:00:00Z\n")
            open(os.path.join(d, "sig.asc"), "w").close()
            result = SignatureResult(True, signed_by, signed_by, "", None)
            with patch("seal.verifier.verify_signature", return_value=result):
                report = verify(path)
        return [c for c in report.checks if c.name == "Party-B-signer"][0].status

    def test_named_key_passes(self):
        self.assertEqual(self.check(f"Bob; GPG fingerprint: {KEY_B}", KEY_B), "pass")

    def test_other_partys_key_fails(self):
        self.assertEqual(self.check(f"Bob; GPG fingerprint: {KEY_B}", KEY_A), "fail")

    def test_no_fingerprint_warns(self):
        self.assertEqual(self.check("Bob", KEY_B), "warn")

    @patch("seal.cli.sign_hash")
    def test_sign_refuses_without_a_key(self, sign):
        args = argparse.Namespace(preimage="unused.txt", output="unused.asc", key=None)
        self.assertEqual(cmd_sign(args), 1)
        sign.assert_not_called()


if __name__ == "__main__":
    unittest.main()
