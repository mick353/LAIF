import unittest

from scripts import laif_provision_references as references


class ProvisionReferenceTests(unittest.TestCase):
    @staticmethod
    def reading(text, line):
        start = text.index(line)
        return {"witnesses": [{"direction": "EXPLICIT", "start_offset": start, "end_offset": start + len(line)}]}

    def test_reference_keeps_the_stem_and_all_list_branches(self):
        target = "(a) The restriction applies if:\n(1) the permit is suspended; or\n(2) the permit has expired."
        operation = "(b) An appeal against the restriction in paragraph (a) of this section may go to the panel."
        text = f"{target}\n{operation}"
        reading = self.reading(text, operation)
        result = references.governing_references(text, {"start_offset": 0, "start_line": 1}, reading)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["exact_quote"], target)
        self.assertEqual(result[0]["supports_operation"], [len(target) + 1, len(text)])
        self.assertEqual(result[0]["source_reference_offsets"],
                         [text.index("paragraph (a)"), text.index("paragraph (a)") + len("paragraph (a)")])

    def test_identical_paragraph_labels_resolve_only_in_the_enclosing_section(self):
        a = "(a) Eligibility requires a licence."
        b = "(a) Eligibility requires a permit."
        operation = "(b) The panel can review denial under paragraph (a) of this section."
        text = f"Section 1\n{a}\nSection 2\n{b}\n{operation}"
        result = references.governing_references(text, {"start_offset": 0, "start_line": 1},
                                                 self.reading(text, operation))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["exact_quote"], f"Section 2\n{b}")

    def test_external_and_ambiguous_reference_cannot_supply_context(self):
        paragraphs = "(a) The applicant needs a licence.\n(a) The applicant needs a permit."
        for phrase in ("of the Act", "of this section"):
            with self.subTest(phrase=phrase):
                operation = f"(b) The panel may review a request under paragraph (a) {phrase}."
                text = f"{paragraphs}\n{operation}"
                result = references.governing_references(text, {"start_offset": 0, "start_line": 1},
                                                         self.reading(text, operation))
                self.assertEqual(result, [])
