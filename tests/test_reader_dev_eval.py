"""Development evaluation runner: development packets only, outputs fixed by the runner (no network)."""
import unittest

from scripts import laif_reader_dev_eval as dev


class DevEvalTests(unittest.TestCase):
    def test_only_development_packets_are_listed(self):
        self.assertEqual(set(dev.PACKETS), {"r1", "d", "e"})
        for spec in dev.PACKETS.values():
            self.assertNotIn("heldout-round-2", spec["dir"].as_posix())

    def test_outputs_and_digest_cannot_be_overridden(self):
        for flag in ("--predictions", "--result", "--no-score", "--expect-packet-sha256"):
            with self.assertRaises(SystemExit):
                dev.main(["--run-name", "x", "--packets", "d", flag, "y"])


if __name__ == "__main__":
    unittest.main()
