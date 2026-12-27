"""The checked reader is the default only for new readings with the managed Swift model."""
from argparse import Namespace
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import laif_linked_operations as linked
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_read_document as document
from scripts import laif_scope_windows as scope


def chosen(**values):
    return scope.default_profile(Namespace(**{"reading_profile": None, "records": None, **values}))


class ReaderDefaultTest(unittest.TestCase):
    def test_new_swift_readings_use_the_checked_reader(self):
        self.assertEqual(chosen(backend="server", model=models.DEFAULT_MODEL), linked.PROFILE)
        self.assertEqual(chosen(), linked.PROFILE)  # `plan` has no backend options

    def test_other_routes_keep_their_original_default(self):
        self.assertEqual(chosen(backend="server", model="another-model"), "standard")
        self.assertEqual(chosen(backend="ollama", model="another-model"), "standard")
        self.assertEqual(chosen(backend="cloud", model="another-model"), "standard")

    def test_an_explicit_choice_wins(self):
        self.assertEqual(chosen(backend="server", model=models.DEFAULT_MODEL, reading_profile="standard"), "standard")

    def test_replay_follows_the_method_that_was_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp) / "old.jsonl", Path(tmp) / "new.jsonl"
            old.write_text(json.dumps({"request": {"system": "one reading"}}) + "\n", encoding="utf-8")
            new.write_text(json.dumps({"request": {"system": linked.INVENTORY}}) + "\n", encoding="utf-8")
            self.assertEqual(chosen(backend="replay", model=None, records=old), "standard")
            self.assertEqual(chosen(backend="replay", model=None, records=new), linked.PROFILE)

    def test_earlier_swift_captures_remain_verifiable(self):
        self.assertEqual(set(scope.FIRST_SWIFT), set(scope.READERS))
        for protocol, digest in scope.FIRST_SWIFT.items():
            scope.verify_fingerprint(protocol, digest)
        with self.assertRaises(ValueError):
            scope.verify_fingerprint(linked.PROTOCOL, "0" * 64)

    def test_document_plan_counts_the_checked_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "policy.txt"
            source.write_text("An officer may cancel the decision.\n", encoding="utf-8")
            with mock.patch.object(document, "discover", return_value=("", {}, {})) as discover, \
                    mock.patch.object(document, "render", return_value=b""), mock.patch.object(document.sys, "stdout"):
                document.main(["plan", str(source), "--component", "Q3.0"])
            self.assertEqual(discover.call_args.kwargs["protocol"], linked.PROTOCOL)

    def test_a_saved_folder_keeps_its_original_method(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, folder = Path(tmp) / "policy.txt", Path(tmp) / "reading"
            source.write_text("An officer may cancel the decision.\n", encoding="utf-8")
            folder.mkdir()
            (folder / "plan.json").write_text(json.dumps({"config": {"protocol": reader.ORIGINAL_PROTOCOL}}), encoding="utf-8")
            with mock.patch.object(document.mb, "from_arguments"), mock.patch.object(document, "run", return_value={}) as run, \
                    mock.patch.object(document, "render", return_value=b""), mock.patch.object(document.sys, "stdout"):
                document.main(["run", str(source), str(folder)])
            self.assertEqual(run.call_args.args[7], reader.ORIGINAL_PROTOCOL)


if __name__ == "__main__":
    unittest.main()
