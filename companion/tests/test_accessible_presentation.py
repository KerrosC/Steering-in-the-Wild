"""Presentation regressions for milestone 6.7.2; no hosted inference."""

import unittest
from unittest.mock import patch

from companion.src.presentation import (
    TACTIC_NAMES, TACTIC_SHORT_NAMES, TACTIC_DEFINITIONS,
)
from companion.src.steering_profile import STEERING_LABELS


class AccessibleTerminologyTests(unittest.TestCase):
    def test_taxonomy_display_coverage(self):
        for mapping in (TACTIC_NAMES, TACTIC_SHORT_NAMES, TACTIC_DEFINITIONS):
            self.assertEqual(set(mapping), set(STEERING_LABELS))
            self.assertTrue(all(mapping.values()))
        self.assertEqual(len(set(TACTIC_SHORT_NAMES.values())), 8)

    def test_detected_tactic_overview_rendering(self):
        # Import and invoke the actual rendering path; do not mock the
        # label helper itself, so missing imports fail this regression.
        from companion.src.steering_ui import render_overview

        state = {
            "task_id": "A",
            "turns": [{
                "task_id": "A",
                "steering_analysis": {"prediction": {
                    "inference_status": "ok",
                    "no_steering": False,
                    "tactics": ["goal_specification"],
                }},
            }],
        }
        with patch("companion.src.steering_ui.st"), \
             patch("companion.src.steering_ui.render_outcome_overview"), \
             patch("companion.src.steering_ui.render_recommendations"), \
             patch("companion.src.ui_theme.st") as ui:
            render_overview(state)
            ui.html.assert_called_once()
            self.assertIn("Goal Specification", ui.html.call_args.args[0])

    def test_recommendation_card_compact_names_and_full_tooltips(self):
        from companion.src.recommendation_ui import render_recommendation_card

        message = {
            "role": "opening",
            "pattern": "GOAL + REQ",
            "message": "Describe your goal and requirements.",
        }
        with patch("companion.src.recommendation_ui.st"), \
             patch("companion.src.ui_theme.st") as ui:
            render_recommendation_card(message)
            ui.html.assert_called_once()
            html = ui.html.call_args.args[0]
            self.assertIn("Goal Specification", html)
            self.assertIn("Requirements &amp; Constraints", html)
            self.assertIn("(REQ)", html)
            self.assertIn("(GOAL)", html)
            self.assertIn("Goals", html)
            self.assertIn("aria-label=", html)
            self.assertNotIn("<strong>REQ</strong>", html)

    def test_responsive_outcome_metrics_keep_full_labels_and_values(self):
        from companion.src.outcome_ui import render_outcome_overview

        state = {
            "task_id": "A",
            "turns": [{
                "task_id": "A",
                "dsat_analysis": {
                    "inference_status": "ok", "dsat_score": 0.123,
                    "dsat_pred": 0,
                },
                "aggravation_analysis": {
                    "aggravation_valid": True, "aggravation": 0.234,
                },
            }],
        }
        with patch("companion.src.outcome_ui.st") as ui:
            render_outcome_overview(state)
            ui.grid.assert_called_once_with(2, min_column_width=200, gap="xsmall")
            values = [call.args for call in ui.metric.call_args_list]
            self.assertEqual(values, [
                ("Estimated Dissatisfaction", "0.123"),
                ("Recent Dissatisfaction", "0.234"),
            ])
