"""Verify the migration receipt captures the effective router settings without private worker arguments."""
import json
from pathlib import Path
import runpy
import unittest

HELPER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "docs/reader-programme/check_runtime_migration.py"))
MODEL = "reader-plain"


def listing(port="7010", cache="f16"):
    flags = ["--port", port, "--host", "private.example", "--alias", MODEL,
             "--ctx-size", "16384", "--parallel", "1", "--n-gpu-layers", "999", "--flash-attn", "on",
             "--cache-type-k", cache, "--cache-type-v", cache, "--spec-type", "none",
             "--model", r"C:\private\reader.gguf", "--mmproj", r"C:\private\vision.gguf", "--no-mmproj-auto"]
    return {"data": [{"id": MODEL, "status": {"args": flags}}]}


class MigrationPresetTests(unittest.TestCase):
    def test_observed_settings_omit_private_data_and_ephemeral_port(self):
        evidence = HELPER["preset_evidence"](listing(), MODEL)
        self.assertEqual(evidence, HELPER["preset_evidence"](listing(port="7210"), MODEL))
        self.assertNotEqual(evidence["worker_flags_sha256"],
                            HELPER["preset_evidence"](listing(cache="q8_0"), MODEL)["worker_flags_sha256"])
        self.assertEqual(evidence["worker_flags"]["mmproj"], "vision.gguf")
        self.assertTrue(evidence["worker_flags"]["mmproj-auto-disabled"])
        self.assertNotIn("private", json.dumps(evidence))

    def test_unverifiable_router_flags_are_rejected(self):
        for flag, value in (("--alias", "unrelated"), ("--ctx-size", "--next")):
            info = listing()
            args = info["data"][0]["status"]["args"]
            args[args.index(flag) + 1] = value
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                HELPER["preset_evidence"](info, MODEL)
