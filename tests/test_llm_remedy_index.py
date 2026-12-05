import json
import unittest

from scripts import laif_llm_remedy_index as remedy


class RankSession:
    def __init__(self, answers):
        self.answers = iter(answers)
        self.calls = []

    def ask(self, key, payload, validate):
        self.calls.append((key, json.loads(payload["prompt"])))
        return validate(next(self.answers))


def request(session, component, text, spans, instruction, form, *, scope):
    return {"system": instruction}


class RemedyIndexTests(unittest.TestCase):
    def test_joint_ranking_can_retain_material_from_separate_groups(self):
        text = "relief one" + "other rule" + "background" + "conditions" + "many terms" + "denied one"
        selected = {"outcomes": {(0, 10), (10, 20)},
                    "scope": {(20, 30), (30, 40), (40, 50)}, "exclusions": {(50, 60)}}
        first = {"outcomes": [1], "scope": [], "exclusions": [], "overflow": False}
        empty = {"outcomes": [], "scope": [], "exclusions": [], "overflow": False}
        third = {"outcomes": [], "scope": [], "exclusions": [2], "overflow": False}
        joint = {"outcomes": [1], "scope": [], "exclusions": [2], "overflow": False}
        session = RankSession([first, empty, third, joint])
        row = {"remedy_index": {"overflow": False}}
        result = remedy.rank_index(session, "Q1.2", text, selected, request, 20, row)
        self.assertEqual(result["outcomes"], {(0, 10)})
        self.assertEqual(result["exclusions"], {(50, 60)})
        self.assertEqual([node["text"] for node in session.calls[-1][1]["source_units"]],
                         ["relief one", "denied one"])
        self.assertEqual(len(row["remedy_index"]["ranked_groups"][0]), 3)

    def test_compact_retry_ranks_before_dropping_material_clauses(self):
        text = "grant.\ntopic.\ndeny.\n"
        original = {"outcomes": [(0, 6)], "scope": [(7, 13)], "exclusions": [(14, 19)],
                    "overflow": False}
        first = {"outcomes": [1], "scope": [], "exclusions": [], "overflow": False}
        second = {"outcomes": [], "scope": [], "exclusions": [1], "overflow": False}
        combined = {"outcomes": [1], "scope": [], "exclusions": [2], "overflow": False}
        session = RankSession([first, second, combined])
        row = {"remedy_index": original}
        spans, clauses = remedy.tighter_view(text, 14, session, "Q1.2", request, row)
        self.assertEqual([text[start:end].strip() for start, end in spans], ["grant.", "deny."])
        self.assertEqual(clauses, {"outcomes": [1], "scope": [], "exclusions": [2]})
        self.assertEqual(row["remedy_index"]["selection"]["exclusions"], [(14, 19)])

    def test_groups_count_utf8_bytes_and_keep_scope_roles(self):
        text = "語語abcé"
        selected = {"outcomes": {(0, 2)}, "scope": {(0, 2), (2, 5)}, "exclusions": {(5, 6)}}
        groups = remedy.ranking_groups(text, selected, 6)
        self.assertEqual(groups, [
            {"outcomes": {(0, 2)}, "scope": {(0, 2)}, "exclusions": set()},
            {"outcomes": set(), "scope": {(2, 5)}, "exclusions": {(5, 6)}},
        ])
