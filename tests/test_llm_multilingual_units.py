"""Check opt-in multilingual evidence boundaries and legacy citation identity."""

import unittest

from scripts.laif_llm_citation_ids import MAX_UNIT_BYTES, catalog, resolve, units


class MultilingualCitationUnits(unittest.TestCase):
    def split(self, text, *, multilingual=True):
        spans = [(0, len(text))]
        ranges = units(text, spans, multilingual=multilingual)
        quotes = []
        for source_id, (start, end) in enumerate(ranges, 1):
            found = resolve(text, spans, ranges, source_id)
            self.assertEqual((found["start"], found["end"]), (start, end))
            self.assertEqual(found["id"], source_id)
            self.assertEqual(found["quote"], text[start:end])
            self.assertLessEqual(len(found["quote"].encode("utf-8")), MAX_UNIT_BYTES)
            quotes.append(found["quote"])
        return quotes

    def test_legacy_mode_retains_the_old_catalogue(self):
        text = "၁. Scope.\nهل ينطبق؟نعم۔जाँच करें।承認する。終了する。"
        spans = [(0, len(text))]
        expected = ["၁. Scope.", "هل ينطبق؟نعم۔जाँच करें।承認する。", "終了する。"]
        self.assertEqual(self.split(text, multilingual=False), expected)
        self.assertEqual(units(text, spans), units(text, spans, multilingual=False))
        self.assertEqual(catalog(text, units(text, spans)), "\n".join(
            f"[{index}] {quote}" for index, quote in enumerate(expected, 1)))

    def test_arabic_and_urdu_end_marks_keep_digits_and_bidi_controls_exact(self):
        text = "\u2067۲۔ ضابطہ نافذ ہے۔\u2069هل ينطبق؟نعم۔"
        self.assertEqual(self.split(text), ["\u2067۲۔ ضابطہ نافذ ہے۔\u2069", "هل ينطبق؟", "نعم۔"])
        self.assertEqual(self.split("٢٫١. يبقى النص. ثم ينتهي."), ["٢٫١. يبقى النص.", "ثم ينتهي."])

    def test_danda_and_double_danda_open_a_new_unit_without_spaces(self):
        text = "१।पहला अंश।दूसरा अंश॥अगला नियम।"
        self.assertEqual(self.split(text), ["१।पहला अंश।", "दूसरा अंश॥", "अगला नियम।"])
        self.assertEqual(self.split("নিয়মটি কার্যকর।অবকাশ থাকবে॥শেষ।"),
                         ["নিয়মটি কার্যকর।", "অবকাশ থাকবে॥", "শেষ।"])

    def test_cjk_punctuation_keeps_closing_quotes_and_localized_section_numbers(self):
        text = "３．１． 規則を適用する。「続けますか？」終了する。"
        self.assertEqual(self.split(text), ["３．１． 規則を適用する。", "「続けますか？」", "終了する。"])

    def test_astral_and_combining_marks_round_trip_without_normalization(self):
        text = "併記する🙂。Cafe\u0301 is the recorded spelling. ختام؟"
        quotes = self.split(text)
        self.assertEqual(quotes, ["併記する🙂。", "Cafe\u0301 is the recorded spelling.", "ختام؟"])
        self.assertNotIn("Café", "".join(quotes))
        long_text = "漢e\u0301🙂" * 130 + "।"
        self.assertEqual("".join(self.split(long_text)), long_text)
