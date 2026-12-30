import copy
import unittest
from scripts.laif_response_contract import choice_lines, with_choices


class ContractTests(unittest.TestCase):
    def test_array_choices_keep_order_and_do_not_change_the_schema(self):
        fields = {"role": {"type": "string", "enum": ["reader", "reviewer", "neither"]},
                  "party": {"type": "string"}}
        schema = {"type": "object", "properties": {
            "rows": {"type": "array", "items": {"type": "object", "properties": fields}}}}
        before = copy.deepcopy(schema)
        self.assertEqual(choice_lines(schema), ['$.rows[].role = ["reader", "reviewer", "neither"]'])
        self.assertIn("No item is a default", with_choices("Test", schema))
        self.assertEqual(schema, before)
        fields["role"]["enum"].reverse()
        self.assertIn('["neither", "reviewer", "reader"]', with_choices("Test", schema))

    def test_ordinary_string_and_boolean_do_not_change_a_prompt(self):
        for field in ("string", "boolean", "number", "integer"):
            self.assertEqual(with_choices("A", {"type": field}), "A")

    def test_reject_invalid_or_ambiguous_contract(self):
        for value in ([], ["a", "a"], [""], [True], "value"):
            with self.assertRaises(ValueError):
                choice_lines({"type": "string", "enum": value})
        for schema in ({"type": "array"}, {"$ref": "unknown"}, {"oneOf": []},
                       {"type": "object", "properties": {"x.y": {"type": "integer"}}}):
            with self.assertRaises(ValueError):
                choice_lines(schema)
