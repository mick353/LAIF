"""Offline orchestration checks using generated answers to actual reading prompts."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from scripts import laif_llm_review as review
from tests.test_located_reading_source import docx, paragraph


class PromptSession:
    """Substitute only the model and storage boundary; keep the real validation callback."""

    def __init__(self, respond, budget, components):
        self.respond = respond
        self.model = "fixture"
        self.options = {"seed": 42}
        self.plan = {"components": components, "passage_bytes": budget}
        self.calls = []

    def ask(self, key, payload, validate):
        prompt = json.loads(payload["prompt"])
        self.calls.append((key, prompt))
        answer = self.respond(prompt, set(payload["format"]["required"]))
        try:
            return validate(answer)
        except ValueError as exc:
            raise review.ReadingFailure(str(exc)) from exc


def answer(prompt, fields, anchors, *, label="EXPLICIT", verdict="AGREES"):
    """Cite each supplied anchor in the numbered passage where the model saw it."""
    evidence = []
    for quote in anchors:
        passage, = [part["passage"] for part in prompt["source_passages"] if quote in part["text"]]
        evidence.append({"quote": quote, "passage": passage, "direction": label})
    reply = {"label": label, "reason": "Fixture reading of the supplied scope.", "evidence": evidence}
    if "verdict" in fields:
        reply["verdict"] = verdict
    return reply


class ReviewOrchestrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "policy.txt"

    def read(self, respond, budget=1024, components=("Q3.0",)):
        self.session = PromptSession(respond, budget, list(components))
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        with patch.object(review, "Session", return_value=self.session):
            with redirect_stdout(self.stdout), redirect_stderr(self.stderr):
                return review.review(self.path, self.folder, model="fixture", components=list(components))

    def test_whole_native_document_and_exact_quote_location(self):
        self.path = self.folder / "policy.docx"
        first = "Révision 🪶 and applications."
        provision = "The service officer may replace the original outcome."
        docx(self.path, paragraph(first) + paragraph("") + paragraph(provision))
        report = self.read(lambda prompt, fields: answer(prompt, fields, [provision]))
        row, = report["components"]
        self.assertEqual(report["status"], "REQUESTED_REVIEW_COMPLETED")
        self.assertEqual(report["source_units_without_text"], ["Paragraph 2"])
        self.assertEqual([key for key, _ in self.session.calls], ["Q3.0-read", "Q3.0-review"])
        document = first + "\n" + provision
        self.assertEqual(report["source_blocks"], [(0, len(document))])
        first_request, challenge = [request for _, request in self.session.calls]
        self.assertEqual(first_request["source_passages"], [{"passage": 1, "text": document}])
        self.assertNotIn("first_reading", first_request)
        self.assertEqual(challenge["source_passages"], first_request["source_passages"])
        self.assertEqual(challenge["first_reading"]["evidence"][0]["quote"], provision)
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        for reading in (row["proposal"], row["challenge"]):
            quote, = reading["evidence"]
            self.assertEqual((quote["start"], quote["end"]), (len(first) + 1, len(document)))
            self.assertEqual(quote["locations"], ["Paragraph 3"])
            self.assertEqual(quote["line"], 2)
            self.assertEqual(quote["sha256"], sha256(provision.encode()).hexdigest())

    def test_all_blocks_examined_then_distant_definition_and_power_return_together(self):
        definition = "A swap means replacing a recorded outcome."
        power = "The registrar may order a swap."
        filler = [f"Register page {i} lists the names of staff on duty and the day's opening hours."
                  for i in range(14)]
        document = "\n".join([definition, *filler, power])
        self.path.write_text(document, encoding="utf-8")

        def respond(prompt, fields):
            if "quotes" in fields:
                part, = prompt["source_passages"]
                return {"quotes": [q for q in [definition, power] if q in part["text"]], "overflow": False}
            return answer(prompt, fields, [definition, power])

        report = self.read(respond, budget=145)
        row, = report["components"]
        blocks = [prompt["source_passages"][0]["text"] for key, prompt in self.session.calls if "-map-" in key]
        self.assertEqual("".join(blocks), document)
        self.assertEqual(row["blocks_examined_for_evidence"], len(report["source_blocks"]))
        self.assertGreater(len(blocks), 2)
        self.assertEqual(row["selected_anchor_count"], 2)
        packed = self.session.calls[-2][1]["source_passages"]
        self.assertEqual([p["text"] for p in packed], [document[a:b] for a, b in row["decision_spans"]])
        self.assertEqual(len(packed), 2)
        self.assertLessEqual(sum(len(p["text"].encode()) for p in packed), 145)
        self.assertEqual(self.session.calls[-1][1]["source_passages"], packed)
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual([(q["quote"], q["passage"]) for q in row["challenge"]["evidence"]],
                         [(definition, 1), (power, 2)])

    def test_both_a_dispute_and_a_changed_label_withhold_the_provisional_answer(self):
        provision = "The board may replace a ruling."
        self.path.write_text(provision, encoding="utf-8")
        for label, verdict in [("EXPLICIT", "DISPUTES"), ("UNRESOLVED", "AGREES")]:
            def respond(prompt, fields):
                if "verdict" in fields:
                    return answer(prompt, fields, [provision] if label == "EXPLICIT" else [], label=label, verdict=verdict)
                return answer(prompt, fields, [provision])

            with self.subTest(label=label, verdict=verdict):
                row, = self.read(respond)["components"]
                self.assertEqual(row["status"], "READERS_DISAGREE")
                self.assertNotIn("provisional_label", row)
                self.assertEqual(row["proposal"]["label"], "EXPLICIT")
                self.assertEqual(row["challenge"]["label"], label)

    def test_changed_ambiguous_and_oppositely_overlapping_model_quotes_fail_validation(self):
        provision = "The board may replace a ruling."
        self.path.write_text(provision + " It may replace a ruling on review.", encoding="utf-8")
        for label, citations in [
            ("EXPLICIT", [("The board must replace a ruling.", "EXPLICIT")]),
            ("EXPLICIT", [("may replace a ruling", "EXPLICIT")]),
            ("MIXED", [(provision, "EXPLICIT"), ("The board may replace", "CONTRARY")]),
        ]:
            def respond(prompt, fields):
                return {"label": label, "reason": "Fixture.",
                        "evidence": [{"passage": 1, "quote": q, "direction": d} for q, d in citations]}

            with self.subTest(citations=citations):
                report = self.read(respond)
                row, = report["components"]
                self.assertEqual((report["status"], row["status"]), ("INCOMPLETE_READING", "INCOMPLETE_READING"))
                self.assertNotIn("provisional_label", row)
                self.assertNotIn("proposal", row)
                self.assertEqual(len(self.session.calls), 1)

    def test_selection_limits_and_no_anchor_do_not_become_substantive_answers(self):
        self.path.write_text("\n".join(f"Record {i} names individuals on the member register." for i in range(8)),
                             encoding="utf-8")
        for mode, expected in [("overflow", "EVIDENCE_EXCEEDS_SELECTION_LIMIT"),
                               ("all", "EVIDENCE_EXCEEDS_CONTEXT"), ("none", "NO_PASSAGES_SELECTED")]:
            def respond(prompt, fields):
                self.assertIn("quotes", fields)
                passage, = prompt["source_passages"]
                return {"quotes": [] if mode == "none" else [passage["text"].strip()], "overflow": mode == "overflow"}

            with self.subTest(mode=mode):
                report = self.read(respond, budget=75)
                row, = report["components"]
                self.assertEqual(row["status"], expected)
                self.assertEqual(row["blocks_examined_for_evidence"], len(report["source_blocks"]))
                self.assertNotIn("provisional_label", row)
                self.assertNotIn("proposal", row)
                if mode != "none":
                    self.assertEqual(report["status"], "INCOMPLETE_READING")

    def test_failed_challenge_leaves_first_opinion_provisional_and_next_component_runs(self):
        provision = "The board may replace a ruling."
        self.path.write_text(provision, encoding="utf-8")

        def respond(prompt, fields):
            if prompt["component"] == review.reader.COMPONENTS["Q3.0"][1]:
                if "first_reading" in prompt:
                    raise review.ReadingFailure("Synthetic failed challenge")
                return answer(prompt, fields, [provision])
            return answer(prompt, fields, [], label="UNRESOLVED")

        report = self.read(respond, components=("Q3.0", "A.1.0"))
        self.assertEqual(report["status"], "INCOMPLETE_READING")
        failed, unresolved = report["components"]
        self.assertEqual(failed["status"], "INCOMPLETE_READING")
        self.assertIn("failed challenge", failed["error"])
        self.assertNotIn("provisional_label", failed)
        self.assertEqual(failed["proposal"]["label"], "EXPLICIT")
        self.assertNotIn("challenge", failed)
        self.assertEqual(unresolved["status"], "UNRESOLVED")
        self.assertEqual(unresolved["challenge"]["evidence"], [])
        self.assertNotIn("provisional_label", unresolved)
        self.assertNotIn("EXPLICIT", self.stdout.getvalue() + self.stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
