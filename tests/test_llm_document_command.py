import io
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import laif_llm_review as llm
from scripts import laif_read_document as cli


class Output:
    def __init__(self):
        self.buffer = io.BytesIO()


class LocalModelCommand(unittest.TestCase):
    def test_unresolved_and_unexamined_are_distinct_in_plain_text_and_json(self):
        review = {"schema": "test", "status": "INCOMPLETE_READING", "meaning": "Local review",
                  "source_sha256": "test", "model": "local", "source_blocks": [(0, 3)],
                  "extraction_limitations": [], "source_units_without_text": ["Page 3"],
                  "components": [{"component": "Q3.0", "question": "Revision",
                                  "status": "UNRESOLVED"},
                                 {"component": "Q3.1", "question": "Rollback",
                                  "status": "INCOMPLETE_READING", "error": "Generation interrupted"}]}
        for json_output in (False, True):
            with self.subTest(json=json_output), patch.object(llm, "review", return_value=review) as f:
                output = Output()
                with patch.object(cli.sys, "stdout", output):
                    code = cli.main(["consult-replay", "source.txt", "saved"] + (["--json"] if json_output else []))
                self.assertEqual(code, 1)
                f.assert_called_once_with(Path("source.txt"), Path("saved"), offline=True)
                text = output.buffer.getvalue().decode()
                self.assertIn("Page 3", text)
                self.assertIn("Generation interrupted", text)
                self.assertIn("UNRESOLVED" if json_output else "leaves this question open", text)

    def test_unavailable_model_is_a_command_error(self):
        with patch.object(llm, "review", side_effect=llm.ReadingFailure("model unavailable")), \
                patch("sys.stderr", new_callable=io.StringIO) as errors, self.assertRaises(SystemExit) as cm:
            cli.main(["consult", "source.txt", "saved", "--model", "local"])
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("model unavailable", errors.getvalue())
