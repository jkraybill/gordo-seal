"""A record must say what was signed."""

import os
import tempfile
import unittest

from seal.verifier import changed_lines

SIGNED = """SEAL Ratification Record
Party-A:
  Attestation:
  Statement: I consent to z1.
  Reservations: None.

Record-Hash: SHA3-256:<preimage>

Amendments: none
"""
FINAL = SIGNED.replace("Attestation:", "Attestation: See a.asc").replace("<preimage>", "ab" * 32)


class TestRecordText(unittest.TestCase):

    def changed(self, final):
        with tempfile.TemporaryDirectory() as d:
            paths = [os.path.join(d, n) for n in ("p.txt", "r.seal")]
            for path, text in zip(paths, (SIGNED, final)):
                with open(path, "w") as f:
                    f.write(text)
            return changed_lines(*paths)

    def test_filled_in_fields_are_fine(self):
        self.assertEqual(self.changed(FINAL), [])

    def test_changed_statement(self):
        self.assertEqual(self.changed(FINAL.replace("I consent", "I do not consent")),
                         ["  Statement: I do not consent to z1."])

    def test_removed_line(self):
        self.assertTrue(self.changed(FINAL.replace("  Reservations: None.\n", "")))

    def test_added_line(self):
        self.assertTrue(self.changed(FINAL + "Extra: words\n"))


if __name__ == "__main__":
    unittest.main()
