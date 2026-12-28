"""Safety-oriented checks for the pure command planner."""

import importlib.util
import pathlib
import unittest

COMMANDS = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "assist_rewrite" / "commands.py"
spec = importlib.util.spec_from_file_location("assist_rewrite_commands", COMMANDS)
commands = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commands)
plan = commands.plan
plan_is_control = commands.plan_is_control
requires_live_data = commands.requires_live_data


class CommandPlanTests(unittest.TestCase):
    def test_explicit_semicolon_commands_are_kept_separate(self):
        self.assertEqual(
            plan(
                "Licht einschalten; Kaffeemaschine einschalten",
                "Licht einschalten; Kaffeemaschine einschalten",
            ),
            ["Licht einschalten", "Kaffeemaschine einschalten"],
        )

    def test_shared_switch_verb_is_expanded_to_each_target(self):
        self.assertEqual(
            plan("Licht und Kaffeemaschine einschalten", "Licht und Kaffeemaschine einschalten"),
            ["Licht einschalten", "Kaffeemaschine einschalten"],
        )

    def test_shared_area_context_does_not_count_as_an_extra_target(self):
        original = "Deckenlampe und Schreibtischlampe in Büro ausschalten"
        self.assertEqual(
            plan(original,
                 "Deckenlampe in Büro ausschalten; Schreibtischlampe in Büro ausschalten",
                 {"büro"}),
            ["Deckenlampe in Büro ausschalten", "Schreibtischlampe in Büro ausschalten"],
        )

    def test_exposed_assist_alias_is_equivalent_to_entity_name(self):
        original = "Deckenlampe und Schreibtischlampe in Büro einschalten"
        self.assertEqual(
            plan(original,
                 "Bürolampe einschalten; Schreibtischlampe einschalten",
                 {"büro"}, {"deckenlampe": "bürolampe"}),
            ["Bürolampe einschalten", "Schreibtischlampe einschalten"],
        )

    def test_negated_batch_is_rejected_before_execution(self):
        self.assertEqual(
            plan("Licht nicht ausschalten; Kaffeemaschine einschalten",
                 "Licht nicht ausschalten; Kaffeemaschine einschalten"),
            [],
        )

    def test_conditional_batch_is_rejected(self):
        self.assertEqual(
            plan("Wenn das Licht an ist, schalte die Kaffeemaschine ein",
                 "Licht einschalten; Kaffeemaschine einschalten"),
            [],
        )

    def test_duplicate_targets_are_rejected(self):
        self.assertEqual(plan("Licht an; Licht an", "Licht an; Licht an"), [])

    def test_more_than_five_commands_are_rejected(self):
        command = "; ".join(f"Gerät{i} einschalten" for i in range(1, 7))
        self.assertEqual(plan(command, command), [])

    def test_percentage_lamp_fragment_is_still_control_context(self):
        self.assertTrue(plan_is_control("Es Zimmerlampe dreißig Prozent."))
        self.assertFalse(plan_is_control("Was sind dreißig Prozent von hundert?"))

    def test_weather_queries_require_live_data(self):
        self.assertTrue(requires_live_data("Aktuelles Wetter."))
        self.assertTrue(requires_live_data("Wie warm ist es gerade?"))
        self.assertFalse(requires_live_data("Wie entsteht Regen?"))


if __name__ == "__main__":
    unittest.main()
