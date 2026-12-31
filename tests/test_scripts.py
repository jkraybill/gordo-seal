"""Tests for the ceremony scripts in scripts/. Everything runs in a throwaway HOME."""

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO_ROOT, "scripts")

KEY_A = "A" * 40
KEY_B = "B" * 40

FAKE_SEAL = """#!/usr/bin/env bash
echo "$@" >> "$HOME/calls.txt"
out=""; while [[ $# -gt 0 ]]; do [[ "$1" == "-o" ]] && out="$2"; shift; done
[[ -n "$out" ]] && echo fake > "$out"
exit 0
"""


def preimage(content_hash, party_b_method):
    return f"""SEAL Ratification Record
Version: 0.6.0

Content: See record-900-content.md
Content-Hash: SHA3-256:{content_hash}

Party-A:
  Identity: Alice -- GPG fingerprint: {KEY_A}
  Attestation-Method: gpg-signature
  Attestation:
  Statement: I consent.
  Reservations: None from me.

Party-B:
  Identity: Bob -- GPG fingerprint: {KEY_B}
  Attestation-Method: {party_b_method}
  Attestation:
  Statement: I consent.
  Reservations: One, stated here.

Timestamp-Local: 2026-01-01T00:00:00Z
"""


class ScriptCase(unittest.TestCase):

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home)
        seal_dir = os.path.join(self.home, "gordo-seal")
        os.makedirs(seal_dir)
        seal = os.path.join(seal_dir, "seal")
        with open(seal, "w") as f:
            f.write(FAKE_SEAL)
        os.chmod(seal, 0o755)
        self.repo = os.path.join(self.home, "repo")
        self.rat = os.path.join(self.repo, "ratification")
        os.makedirs(self.rat)

    def write(self, name, text):
        with open(os.path.join(self.rat, name), "w") as f:
            f.write(text)

    def record(self, party_b_method, signed_by=""):
        content = "z1: a test\n"
        self.write("record-900-content.md", content)
        digest = hashlib.sha3_256(content.encode()).hexdigest()
        self.write("record-900-preimage.txt", preimage(digest, party_b_method))
        for party in signed_by:
            self.write(f"party-{party}-signature-900.asc", "fake\n")

    def run_script(self, name):
        return subprocess.run(
            ["bash", os.path.join(SCRIPTS, name), "900", self.repo],
            capture_output=True, text=True, timeout=30,
            env=dict(os.environ, HOME=self.home))

    def sealed(self):
        return os.path.exists(os.path.join(self.rat, "record-900.seal"))


class TestFinalize(ScriptCase):

    def test_refuses_when_party_b_should_sign_but_has_not(self):
        self.record("gpg-signature", signed_by="a")
        result = self.run_script("finalize.sh")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Party-B signature not found", result.stdout)
        self.assertFalse(self.sealed())

    def test_runs_when_both_have_signed(self):
        self.record("gpg-signature", signed_by="ab")
        result = self.run_script("finalize.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.sealed())
        self.assertIn("party-b-signature-900.asc", result.stdout.splitlines()[-1])

    def test_runs_without_party_b_signature_when_party_b_does_not_sign(self):
        self.record("behavioral", signed_by="a")
        result = self.run_script("finalize.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.sealed())
        self.assertNotIn("party-b-signature", result.stdout)

    def test_refuses_without_party_a_signature(self):
        self.record("gpg-signature", signed_by="b")
        self.assertNotEqual(self.run_script("finalize.sh").returncode, 0)
        self.assertFalse(self.sealed())


class TestSignPartyA(ScriptCase):

    def test_signs_with_the_key_party_a_names(self):
        self.record("gpg-signature")
        self.run_script("sign-party-a.sh")
        with open(os.path.join(self.home, "calls.txt")) as f:
            self.assertIn(f"--key {KEY_A}", f.read())

    def test_points_at_party_b_signing_next(self):
        self.record("gpg-signature")
        result = self.run_script("sign-party-a.sh")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        ending = result.stdout.split("Party-A signing complete")[1]
        self.assertIn("Party-B still has to sign", ending)
        self.assertNotIn("finalize.sh", ending)

    def test_points_at_finalize_when_party_b_does_not_sign(self):
        self.record("behavioral")
        result = self.run_script("sign-party-a.sh")
        ending = result.stdout.split("Party-A signing complete")[1]
        self.assertIn("finalize.sh", ending)


if __name__ == "__main__":
    unittest.main()
