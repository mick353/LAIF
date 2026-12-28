"""Inspection only. No model runs or live archives required."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_evidence_chain as chain
from scripts import laif_inspect_chain as cli


class TestChain(unittest.TestCase):
    def test_list(self):
        text = "The owner must:\n(a) prepare plans;\n(b) notify residents.\nUnless the board consents."
        anchor = chain.Index(text).trace([2])["anchors"][0]
        self.assertEqual("The owner", anchor["roles"]["subject"]["quote"])
        self.assertEqual("prepare", anchor["roles"]["action"]["quote"])
        self.assertEqual(["governing wording", "list member", "after list"],
                         [v["reasons"][0]["kind"] for v in anchor["links"]])
        self.assertEqual("Unless the board consents.", anchor["links"][-1]["quote"])

    def test_multiple_roles(self):
        ops = chain.Index("The chair may permit entry, but the auditor must retain the file.").operations(0)
        self.assertEqual([("The chair", "permit", "entry"), ("the auditor", "retain", "the file")],
                         [tuple(o["roles"][k]["quote"] for k in ("subject", "action", "object")) for o in ops])
        ops = chain.Index("A tutor may act and must also give reasons.").operations(0)
        self.assertEqual("A tutor", ops[1]["roles"]["subject"]["quote"])
        self.assertIn("shared subject", ops[1]["flags"])
        self.assertEqual("reasons", ops[1]["roles"]["object"]["quote"])

    def test_qualifications(self):
        for text in ("The mill must inspect crops except for wheat, rye or corn.",
                     "Except for wheat, rye or corn, the mill must inspect crops.",
                     "(a) Except for wheat, rye or corn, the mill must inspect crops."):
            roles = chain.Index(text).operations(0)[0]["roles"]
            self.assertEqual("except for wheat, rye or corn", roles["exception"]["quote"].lower())
            self.assertEqual("the mill", roles["subject"]["quote"].lower())
            self.assertEqual("crops", roles["object"]["quote"])

    def test_order_identity_and_unresolved(self):
        text = "🧾 The panel must notify members.\n\nThe chair must notify members.\n\nNo further terms."
        idx = chain.Index(text)
        review = idx.trace([2, 1])
        self.assertEqual([2, 1], [v["passage"] for v in review["anchors"]])
        checks = {v["role"]: v["status"] for v in review["comparison"]}
        self.assertEqual("different wording", checks["subject"])
        self.assertEqual("same wording", checks["action"])
        self.assertTrue(all(v["status"] == "unresolved" for v in idx.trace([1, 3])["comparison"]))
        self.assertTrue(chain.verify(text, review))
        with self.assertRaises(ValueError):
            chain.verify(" "+text, review)
        for key, value in [("line", True), ("quote", "short"), ("operations", [])]:
            broken = deepcopy(review)
            broken["anchors"][1][key] = value
            with self.assertRaises(ValueError):
                chain.verify(text, broken)

    def test_embedded_qualification_has_no_invented_comma_boundary(self):
        for clause in ("subject to snow, hail or ice", "other than staff, contractors and volunteers",
                       "where a fault risks injury, loss or delay", "after a warning, recall or refusal"):
            text = f"Any resident {clause} may request transport."
            anchor = chain.Index(text).trace([1])["anchors"][0]
            roles = anchor["roles"]
            self.assertIn(clause, [r["quote"] for r in roles.values()])
            self.assertEqual("Any resident "+clause, roles["subject"]["quote"])
            self.assertEqual("request", roles["action"]["quote"])
            self.assertIn("qualification within the wording before the modal", anchor["operations"][0]["flags"])

    def test_modal_inside_condition_does_not_cut_the_hint(self):
        for opening in ("| Service | If you are required to apply for a permit",
                        "Residents who can apply where a clinic must register"):
            text = opening + ", check the schedule."
            role = chain.Index(text).operations(0)[0]["roles"]["condition"]["quote"]
            self.assertIn(opening.split(" | ")[-1].split("where ")[-1], role)

    def test_legacy_reconstruction_and_tamper(self):
        text = "Residents subject to heat, rain or flooding may apply."
        old = chain.Index(text, schema=chain.LEGACY).trace([1])
        self.assertEqual("subject to heat", old["anchors"][0]["roles"]["exception"]["quote"])
        self.assertTrue(chain.verify(text, old))
        old["schema"] = chain.SCHEMA
        with self.assertRaises(ValueError):
            chain.verify(text, old)
        with self.assertRaises(ValueError):
            chain.Index(text, schema="future")

    def test_intervening_text_preserves_order_and_scope(self):
        text = "A may collect. B must apply in advance. A may decline."
        idx = chain.Index(text)
        gap, = idx.trace([3, 1])["between"]
        self.assertEqual(" B must apply in advance. ", gap["quote"])
        self.assertEqual([2], gap["passages"])
        self.assertNotIn("direction", gap)
        self.assertEqual([], idx.between([dict(start=0, end=20), dict(start=2, end=5), dict(start=20, end=25)]))
        other = chain.Index("A. " + "word " * 500 + "end.")
        self.assertTrue(other.between([dict(start=0, end=2), dict(start=2503, end=2507)])[0]["omitted"])

    def test_invalid_selections(self):
        idx = chain.Index("One. Two. Three.")
        for ids in ([], [0], [True], [1, 1], [1, 2, 3], [4], [1.0], "1"):
            with self.assertRaises(ValueError):
                idx.trace(ids)

    def test_rebuild_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"note.txt"
            p.write_text("The panel must consider requests.\n\nThe council may withdraw decisions.", encoding="utf8")
            out = str(Path(tmp)/"review.json")
            cli.main([str(p), "--passages", "1", "2", "--component", "G.1.0", "--write", out])
            cli.main([str(p), "--verify", out])
            with self.assertRaises(FileExistsError):
                cli.main([str(p), "--passages", "1", "--write", out])
            with self.assertRaises(ValueError):
                cli.main([str(p), "--verify", out, "--component", "G.1.2"])
            with self.assertRaises(ValueError):
                cli.build(p, [1], archive=p)
            with self.assertRaises(ValueError):
                cli.build(p, [1], component="unknown")
            Path(out).write_text('{"selected":[1],"selected":[2]}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                cli.main([str(p), "--verify", out])

    def test_archive_is_mandatory_and_earlier_conflicts_separate(self):
        from scripts import laif_reading_context as saved
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"note.txt"
            p.write_text("The panel must consider requests.")
            receipt = Path(tmp)/"receipt.json"
            receipt.write_text(json.dumps({"individual_readings": []}))
            with self.assertRaisesRegex(ValueError, "archive"):
                cli.build(p, None, receipt)
            text, digest = saved.reader.read_source(p)
            w = dict(start_offset=0, end_offset=len(text), direction="EXPLICIT", exact_quote=text)
            prior = dict(w, direction="CONTRARY")
            part = dict(source=dict(source_sha256=digest), component_id="G.1.0",
                        reading=dict(witnesses=[w]),
                        linked_operations=dict(prior_reading=dict(witnesses=[w, prior])))
            with patch.object(saved, "verified_parts", return_value=[part]), \
                    patch.object(saved, "build", return_value={"window": (0, len(text))}):
                row = cli.build(p, None, receipt)["windows"][0]
                self.assertEqual(len(row["earlier_only"]), 1)
                self.assertTrue(row["earlier_only"][0]["opposes_selected_wording"])
                self.assertEqual("EXPLICIT", row["selected"][0]["direction"])
                prior["exact_quote"] = "changed"
                with self.assertRaisesRegex(ValueError, "Invalid archived selection"):
                    cli.build(p, None, receipt)
