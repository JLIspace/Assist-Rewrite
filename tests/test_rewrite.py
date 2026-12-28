"""Tests for the rewrite model's high-level routing protocol."""

import importlib.util
import pathlib
import unittest

REWRITE = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "assist_rewrite" / "rewrite.py"
spec = importlib.util.spec_from_file_location("assist_rewrite_rewrite", REWRITE)
rewrite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rewrite)


class RewriteRouteTests(unittest.TestCase):
    def test_explicit_control_and_query_routes(self):
        self.assertEqual(rewrite.classify("STEUERUNG: Licht einschalten"),
                         ("STEUERUNG", "Licht einschalten"))
        self.assertEqual(rewrite.classify("ABFRAGE: Wie warm ist es?"),
                         ("ABFRAGE", "Wie warm ist es?"))

    def test_knowledge_and_unclear_signals(self):
        self.assertEqual(rewrite.classify("WISSEN."), ("WISSEN", None))
        self.assertEqual(rewrite.classify("UNKLAR"), ("UNKLAR", None))

    def test_untagged_custom_prompt_output_remains_compatible(self):
        self.assertEqual(rewrite.classify("Licht einschalten"),
                         ("STEUERUNG", "Licht einschalten"))


if __name__ == "__main__":
    unittest.main()
