import contextlib
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_scan_local_readings as scanner
from scripts.laif_review_local_scan import verify


MODEL = "instrument:v1"
GRANT = "We must give reasons."
DENIAL = "Sealed cases receive no reasons."
INTRO = "Public notice 🪶 for applicants."
TAIL = "Contact details are below this line."


class LocalTransport:
    """Deterministic transport fixture; the real assessor still prepares, generates and grounds."""

    def __init__(self):
        self.digest = "1" * 64
        self.version = "fixture-version"
        self.passages = []
        self.answer = self.document_answer

    def document_answer(self, passage):
        evidence = [{"direction": direction, "quote": quote} for direction, quote in
                    [("EXPLICIT", GRANT), ("CONTRARY", DENIAL)] if quote in passage]
        label = "MIXED" if len(evidence) == 2 else evidence[0]["direction"] if evidence else "UNRESOLVED"
        return {"label": label, "reason": "Fixture reading of this passage.", "evidence": evidence}

    def __call__(self, port, endpoint, data=None):
        if endpoint == "version":
            return {"version": self.version}
        if endpoint == "tags":
            return {"models": [{"name": MODEL, "digest": self.digest}]}
        if endpoint == "show":
            return {"details": {"parameter_size": "fixture"}}
        if endpoint == "generate":
            passage = json.loads(data["prompt"])["passage"]
            self.passages.append(passage)
            answer = self.answer(passage)
            return {"model": MODEL, "done": True, "done_reason": "stop", "response": json.dumps(answer)}
        raise AssertionError(endpoint)


class DocumentScanTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "notice.md"
        self.path.write_bytes(("\r\n" + "\r\n".join([INTRO, GRANT, DENIAL, TAIL]) + "\r\n").encode())
        self.transport = LocalTransport()
        patched = patch.object(reader, "request", side_effect=self.transport)
        self.request = patched.start()
        self.addCleanup(patched.stop)

    def scan(self, **kwargs):
        kwargs.setdefault("port", 11434)
        return scanner.scan(self.path, "Q3.0", MODEL, **kwargs)

    def test_default_and_selected_protocol_bind_to_each_window(self):
        for options, expected in (({}, reader.ORIGINAL_PROTOCOL), ({"protocol": reader.PROTOCOL}, reader.PROTOCOL)):
            result = self.scan(**options)
            self.assertEqual(result["method"]["reading_protocol"], expected)
            self.assertTrue(all(w["receipt"]["method"]["reading_protocol"] == expected for w in result["windows"]))

    def test_full_document_records_mixed_window_and_deduplicates_only_equal_positions(self):
        text, source_hash = reader.read_source(self.path)
        budget = max(len((INTRO + "\n" + GRANT + "\n").encode()), len((GRANT + "\n" + DENIAL + "\n").encode()))
        result = self.scan(window_bytes=budget, gpu_layers=0)
        self.assertEqual(result["source"]["source_sha256"], source_hash)
        self.assertEqual(result["source"]["extracted_text_sha256"], reader.sha(text.encode()))
        self.assertEqual(result["source"]["source_bytes"], self.path.stat().st_size)
        self.assertEqual(result["method"]["model_digest"], self.transport.digest)
        self.assertEqual(result["method"]["options"]["num_gpu"], 0)
        self.assertEqual(result["method_id"], reader.sha(reader.encoded(result["method"])))
        self.assertEqual(result["status"], "PROVISIONAL_REVIEW_REQUIRED")
        self.assertTrue(result["coverage"]["all_windows_read"])
        self.assertEqual(result["coverage"]["ranges_without_completed_reading"], [])
        self.assertEqual([r["receipt"]["reading"]["label"] for r in result["windows"]],
                         ["EXPLICIT", "MIXED", "UNRESOLVED"])
        self.assertEqual([(r["start_line"], r["end_line"]) for r in result["windows"]], [(1, 2), (2, 3), (4, 4)])
        grant, denial = result["witness_index"]
        self.assertEqual(grant["window_ids"], [1, 2])
        self.assertEqual((grant["direction"], denial["direction"]), ("EXPLICIT", "CONTRARY"))
        for witness in (grant, denial):
            self.assertEqual(text[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])
        self.assertNotIn("determination", result)

    def test_opposite_opinions_on_same_location_remain_visible(self):
        self.path.write_bytes(("\n".join([INTRO, GRANT, TAIL])).encode())
        def disagree(passage):
            direction = "EXPLICIT" if INTRO in passage else "CONTRARY"
            return {"label": direction, "reason": "Fixture disagreement.",
                    "evidence": [{"direction": direction, "quote": GRANT}]}
        self.transport.answer = disagree
        result = self.scan(window_bytes=len((GRANT + "\n" + TAIL).encode()))
        self.assertEqual(len(result["witness_index"]), 2)
        self.assertEqual({w["direction"] for w in result["witness_index"]}, {"EXPLICIT", "CONTRARY"})
        self.assertTrue(all(w["opposing_reading_at_same_span"] for w in result["witness_index"]))

    def test_repeated_quotation_at_different_positions_is_preserved(self):
        self.path.write_text("\n".join([GRANT, GRANT, GRANT]), encoding="utf-8")
        result = self.scan(window_bytes=len((GRANT + "\n").encode()))
        self.assertEqual([w["extracted_line"] for w in result["witness_index"]], [1, 2, 3])
        self.assertEqual(len({w["start_offset"] for w in result["witness_index"]}), 3)

    def test_split_pieces_partition_multibyte_source_without_skipping_damage_checks(self):
        for sample in ("ab😀 cd. 漢字。\n", "noSpacesAtAll", "a \t   b c", "😀", "\u2003x"):
            for budget in (1, 4, 6, 10):
                spans = scanner.blocks(sample, budget, whole_tokens=True)
                self.assertEqual("".join(sample[a:b] for a, b in spans), sample)
                self.assertTrue(all(a < b and (b == a + 1 or len(sample[a:b].encode()) <= budget or
                                    not any(c.isspace() for c in sample[a:b])) for a, b in spans))
        self.path.write_bytes(("A" * 200 + "\x00" + "B" * 200).encode())
        record = self.scan(window_bytes=40, split_long_lines=True)
        self.assertEqual(len(record["windows"]), 1)
        self.assertEqual(record["windows"][0]["status"], "withheld")

    def test_context_windows_recover_qualified_provisions_without_replacing_primary_ranges(self):
        cases = (
            ("Public notice for carriers. ", "The service must record a check\nbefore releasing the goods\n"
                                           "except during evacuation.", "\nThe report office closes at six. "),
            ("Registry memorandum. ", "The operator may share a receipt only after its recipient agrees.",
             " The next section addresses cash reconciliation. "),
            ("Communiqué du port 🪶. ", "Le dépôt doit consigner le contrôle\nsauf pendant une évacuation.",
             " Les références sont fournies à la page suivante. "),
        )
        recovered = 0
        for fill, provision, tail in cases:
            for shift in range(1, 25):
                for wrap in (False, True):
                    lead = fill * shift
                    if wrap:
                        lead = lead.replace(" ", "\n", 5)
                    text = lead + ("\n" if "\n" in provision else "") + provision + tail * 5
                    primary, _ = scanner.plan_windows(text, 145, split_long_lines=True)
                    planned, _ = scanner.plan_windows(text, 145, long_line_policy=scanner.BOUNDARY_CONTEXT)
                    old = {(w["start_offset"], w["end_offset"]) for w in primary if w["status"] == "pending"}
                    new = {(w["start_offset"], w["end_offset"]) for w in planned if w["status"] == "pending"}
                    self.assertLessEqual(old, new)
                    self.assertEqual(len(new), sum(w["status"] == "pending" for w in planned))
                    self.assertTrue(any(provision in text[a:b] for a, b in new), (provision, shift, wrap))
                    recovered += not any(provision in text[a:b] for a, b in old)
                    for a, b in new:
                        self.assertLessEqual(len(text[a:b].encode()), 145)
        self.assertEqual(recovered, 50)

    def test_context_window_recovers_exact_quote_and_offline_verification(self):
        quote = "répond par écrit\nsauf si la personne a retiré sa demande."
        text = ("Avis public et référence 🪶. Pour les décisions rendues, l’autorité " + quote +
                " Informations supplémentaires.")
        self.path.write_bytes(text.encode())
        self.transport.answer = lambda passage: {
            "label": "EXPLICIT" if quote in passage else "UNRESOLVED", "reason": "Fixture.",
            "evidence": [{"direction": "EXPLICIT", "quote": quote}] if quote in passage else [],
        }
        previous = self.scan(window_bytes=84, split_long_lines=True)
        self.assertTrue(previous["coverage"]["all_windows_read"])
        self.assertFalse(previous["witness_index"])
        current = self.scan(window_bytes=84, long_line_policy=scanner.BOUNDARY_CONTEXT)
        entry, = current["witness_index"]
        self.assertEqual(entry["exact_quote"], text[entry["start_offset"]:entry["end_offset"]])
        self.assertTrue(all(current["windows"][wid - 1]["boundary_context"] for wid in entry["window_ids"]))
        self.assertEqual(verify(current, self.path), text)
        current["windows"][entry["window_ids"][0] - 1]["boundary_context"] = False
        with self.assertRaisesRegex(ValueError, "different context role"):
            verify(current, self.path)

    def test_context_does_not_cross_nontext_or_oversized_source(self):
        for unavailable in ("damaged\x00content", "x" * 150):
            text = f"{GRANT}\n{unavailable}\n{DENIAL}"
            plan, _ = scanner.plan_windows(text, 70, long_line_policy=scanner.BOUNDARY_CONTEXT)
            self.assertTrue(any(w["status"] == "withheld" for w in plan))
            self.assertFalse(any(w.get("boundary_context") for w in plan))

    def test_context_fragments_do_not_duplicate_a_primary_quote_or_hide_opposition(self):
        def window(number, directions, start, end, *, context=False):
            return {"window_id": number, "boundary_context": context, "status": "read", "receipt": {
                "reading": {"witnesses": [{"start_offset": start, "end_offset": end, "direction": direction}
                                          for direction in directions]}}}
        primary = window(1, ["EXPLICIT"], 7, 31)
        fragment = window(2, ["EXPLICIT"], 9, 31, context=True)
        distinct = window(3, ["EXPLICIT"], 22, 36, context=True)
        self.assertEqual([row["window_ids"] for row in scanner.witness_index([primary, fragment, distinct])], [[1], [3]])
        opposing = window(4, ["CONTRARY"], 9, 31, context=True)
        review = scanner.witness_index([primary, fragment, distinct, opposing])
        self.assertEqual([row["window_ids"] for row in review if row["opposing_reading_at_same_span"]], [[4], [2]])

    def test_oversize_control_and_blank_lines_withheld_then_scan_resumes(self):
        lines = [GRANT, "🪶" * 1300, "\t", "damaged\x00source", DENIAL]
        self.path.write_bytes("\n".join(lines).encode())
        result = self.scan()
        self.assertEqual([r["status"] for r in result["windows"]], ["read", "withheld", "withheld", "withheld", "read"])
        self.assertEqual(result["status"], "INCOMPLETE_REVIEW_REQUIRED")
        self.assertEqual(len(self.transport.passages), 2)
        self.assertEqual([w["extracted_line"] for w in result["witness_index"]], [1, 5])
        self.assertEqual(result["coverage"]["ranges_without_completed_reading"], [
            {"start_line": 2, "end_line": 4, "start_offset": len(GRANT) + 1,
             "end_offset": len("\n".join(lines[:-1])) + 1}])

    def test_maximum_leaves_every_outstanding_range_in_the_report(self):
        self.path.write_bytes("\n".join([GRANT, DENIAL, TAIL]).encode())
        result = self.scan(window_bytes=36, max_windows=1)
        self.assertEqual([r["status"] for r in result["windows"]], ["read", "deferred", "deferred"])
        self.assertEqual(result["coverage"]["model_windows_attempted"], 1)
        self.assertEqual(result["coverage"]["ranges_without_completed_reading"],
                         [{"start_line": 2, "end_line": 3, "start_offset": len(GRANT) + 1,
                           "end_offset": len(reader.read_source(self.path)[0])}])
        self.assertEqual(len(self.transport.passages), 1)

    def test_failures_preserve_reason_and_later_readings(self):
        self.path.write_bytes("\n".join([GRANT, DENIAL, TAIL]).encode())
        def fabricate(passage):
            if DENIAL in passage:
                return {"label": "CONTRARY", "reason": "Testing a fabricated quotation.", "evidence": [
                    {"direction": "CONTRARY", "quote": "Fabricated exception"}]}
            return self.transport.document_answer(passage)
        self.transport.answer = fabricate
        result = self.scan(window_bytes=36)
        self.assertEqual([r["status"] for r in result["windows"]], ["read", "failed", "read"])
        self.assertIn("missing or ambiguous", result["windows"][1]["reason"])
        self.assertEqual(result["coverage"]["accepted_window_opinion_counts"], {"EXPLICIT": 1, "UNRESOLVED": 1})
        self.assertEqual([w["direction"] for w in result["witness_index"]], ["EXPLICIT"])

    def test_all_unresolved_is_completed_coverage_without_a_negative_finding(self):
        self.path.write_bytes(b"There is a printed leaflet at the reception desk.")
        result = self.scan()
        self.assertTrue(result["coverage"]["all_windows_read"])
        self.assertEqual(result["witness_index"], [])
        self.assertEqual(result["coverage"]["accepted_window_opinion_counts"], {"UNRESOLVED": 1})
        self.assertTrue(any("absent" in s for s in result["limits"]))

    def test_source_edit_while_model_reads_invalidates_index(self):
        def edit_source(passage):
            self.path.write_bytes(self.path.read_bytes() + b" ")
            return self.transport.document_answer(passage)
        self.transport.answer = edit_source
        result = self.scan()
        self.assertEqual(result["status"], "IDENTITY_UNVERIFIED")
        self.assertTrue(result["integrity_errors"])
        self.assertFalse(result["coverage"]["all_windows_read"])
        self.assertEqual(result["witness_index"], [])

    def test_model_or_version_drift_with_exact_same_tag_blocks_cross_window_combination(self):
        original = reader.assess
        for field, value in (("digest", "2" * 64), ("version", "changed-version")):
            with self.subTest(field=field):
                self.transport.digest, self.transport.version = "1" * 64, "fixture-version"
                def change_after_window(*args):
                    receipt = original(*args)
                    setattr(self.transport, field, value)
                    return receipt
                with patch.object(reader, "assess", side_effect=change_after_window):
                    result = self.scan(window_bytes=38)
                self.assertEqual(result["status"], "IDENTITY_UNVERIFIED")
                self.assertEqual([r["status"] for r in result["windows"]], ["read", "identity_mismatch", "blocked", "blocked"])
                self.assertEqual(result["witness_index"], [])

    def test_local_model_unavailable_is_distinct_from_an_unresolved_opinion(self):
        self.request.side_effect = ConnectionRefusedError("local endpoint offline")
        result = self.scan(window_bytes=38)
        self.assertIsNone(result["method"]["model_digest"])
        self.assertTrue(all(r["status"] == "blocked" for r in result["windows"]))
        self.assertEqual(result["coverage"]["model_windows_attempted"], 0)
        self.assertEqual(result["coverage"]["accepted_window_opinion_counts"], {})
        self.assertFalse(result["coverage"]["all_windows_read"])

    def test_source_gate_records_original_bytes_without_contacting_the_runtime(self):
        for content in (b"", b"tiny", b"undecodable \xff text", b" " * 100):
            with self.subTest(content=content):
                self.path.write_bytes(content)
                result = self.scan()
                self.assertEqual(result["status"], "SOURCE_WITHHELD")
                self.assertEqual(result["source"]["source_sha256"], reader.sha(content))
                self.assertIsNone(result["source"]["extracted_text_sha256"])
                self.assertFalse(result["coverage"]["all_windows_read"])
        self.request.assert_not_called()

    def test_byte_budget_line_fidelity_and_complete_planning(self):
        rng = random.Random(20261129)
        for _ in range(100):
            lines = [rng.choice(["a", "🪶", "abc", "x\u2028y", "a\x00b", "搓", "🪶" * 8, " "])
                     for _ in range(rng.randint(1, 20))]
            text = "\n".join(lines)
            budget = rng.randint(1, 34)
            windows, offsets = scanner.plan_windows(text, budget)
            covered = set()
            for row in windows:
                start, end = row["start_line"] - 1, row["end_line"]
                passage = text[offsets[start]:offsets[end]].encode()
                self.assertTrue(set(range(start, end)) - covered)
                self.assertLessEqual(len(covered.intersection(range(start, end))), 1)
                covered.update(range(start, end))
                self.assertEqual(reader.sha(passage), row["passage_sha256"])
                self.assertEqual(len(passage), row["utf8_bytes"])
                if row["status"] != "withheld":
                    self.assertLessEqual(len(passage), budget)
            self.assertEqual(covered, set(range(len(lines))))

    def test_cli_writes_new_artifact_and_never_overwrites(self):
        output = self.path.with_name("scan.json")
        args = [str(self.path), "--component", "Q3.0", "--backend", "ollama", "--model", MODEL, "--output", str(output)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(scanner.main(args), 0)
        initial = output.read_bytes()
        self.assertEqual(json.loads(initial)["schema"], scanner.SCHEMA)
        calls = self.request.call_count
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            scanner.main(args)
        self.assertEqual(self.request.call_count, calls)
        self.assertEqual(output.read_bytes(), initial)

    def test_invalid_options_fail_before_model_use(self):
        for opts in ({"window_bytes": 0}, {"window_bytes": 4601}, {"max_windows": 0}, {"port": -1}, {"gpu_layers": 1000}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                self.scan(**opts)
        self.request.assert_not_called()
