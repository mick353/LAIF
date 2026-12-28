"""Guard a research evidence supplement against cross-source and role errors."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    "proof", Path(__file__).resolve().parents[1] / "docs/research/swift-paired-20261228/proof.py")
proof = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proof)


class OverlayTests(unittest.TestCase):
    text = "Regulator must\nrespond.\r\n\r\nNo access to records."

    def prediction(self, *spans, polarity="support"):
        return dict(id="p", component="A.1.2", input_sha256=sha256(self.text.encode()).hexdigest(),
                    label="EXPLICIT" if polarity == "support" else "CONTRARY",
                    witnesses=[dict(start=a, end=b, quote=self.text[a:b], polarity=polarity) for a,b in spans])

    def test_no_interpolation(self):
        base = self.prediction((0, 9), (15, 23))
        check = self.prediction((15, 23), (27, 36))
        output = proof.overlay(base, check, self.text, defer_disputes=False)
        self.assertEqual([w["quote"] for w in output["witnesses"]], ["Regulator", "respond.", "No access"])
        self.assertEqual(len(base["witnesses"]), 2)

    def test_agreed_fragments_retain_original_line_break(self):
        base = self.prediction((0, 14))
        check = self.prediction((10, 14), (15, 23))
        output = proof.overlay(base, check, self.text, defer_disputes=True)
        self.assertEqual(output["label"], "EXPLICIT")
        self.assertEqual(output["witnesses"][0]["quote"], "Regulator must\nrespond.")

    def test_disagreements_and_nonoverlap(self):
        base = self.prediction((0, 9))
        for check in [self.prediction((15, 23)), self.prediction((0, 9), polarity="contrary")]:
            held = proof.overlay(base, check, self.text, defer_disputes=True)
            self.assertEqual((held["label"],held["witnesses"]), ("REVIEW", []))
            original = proof.overlay(base, check, self.text, defer_disputes=False)
            self.assertEqual(original["witnesses"], base["witnesses"])

    def test_wrong_source_component_coordinates_or_polarity(self):
        base = self.prediction((0, 9))
        for extra in [dict(component="A.2.0"), dict(id="x"), dict(input_sha256="no"), dict(witnesses=[]),
                      dict(label="CONTRARY"), dict(witnesses=[dict(start=False, end=9, quote="Regulator")])]:
            with self.assertRaises(ValueError):
                proof.overlay(base, dict(base, **extra), self.text, defer_disputes=False)
        with self.assertRaises(ValueError):
            proof.overlay(base, base, self.text.upper(), defer_disputes=False)
