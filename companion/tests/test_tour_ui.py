"""6.7.6 onboarding tests: no model artifacts or hosted requests required."""
import unittest
from unittest.mock import MagicMock

from companion.src.tour_ui import (
    DEMO_HINTS_HIDDEN, LIVE_HINTS_HIDDEN, demo_hint, live_hint, render_hint, tour_control,
)


class TourTests(unittest.TestCase):
    def test_six_demo_steps_and_navigation(self):
        self.assertEqual([demo_hint(i).view for i in range(1, 7)], [
            "Overview", "Overview", "Steering Trajectory", "Outcome Trajectory",
            "Outcome Trajectory", "Steering Profile",
        ])
        self.assertIsNone(demo_hint(0))
        self.assertIsNone(demo_hint(7))
        self.assertIn("0.751", demo_hint(4).text)
        self.assertIn("0.422", demo_hint(5).text)

    def test_live_progression(self):
        for n in range(5):
            state = {"turns": [{"status": "complete"}] * n}
            hint = live_hint(state)
            self.assertEqual(hint is not None, 1 <= n <= 3)
        self.assertIsNone(live_hint({"turns": [{"status": "generating"}]}))
        self.assertIsNone(live_hint({"turns": [{"status": "complete"}, {"status": "failed"}]}))

    def test_visibility_preferences_are_independent(self):
        ui = MagicMock()
        ui.session_state = {"conversation": {"turns": []}}
        self.assertTrue(tour_control(ui, DEMO_HINTS_HIDDEN, widget_key="demo"))
        callback = ui.button.call_args.kwargs
        callback["on_click"](*callback["args"])
        self.assertFalse(tour_control(ui, DEMO_HINTS_HIDDEN, widget_key="demo"))
        self.assertTrue(tour_control(ui, LIVE_HINTS_HIDDEN, widget_key="live"))
        self.assertEqual(ui.session_state["conversation"], {"turns": []})

    def test_jump_only_changes_view(self):
        ui = MagicMock()
        ui.session_state = {"view": "Overview", "conversation": {"turns": []}}
        render_hint(ui, demo_hint(4), navigation_key="view", selected_view="Overview")
        ui.info.assert_called_once()
        callback = ui.button.call_args.kwargs
        callback["on_click"](*callback["args"])
        self.assertEqual(ui.session_state, {"view": "Outcome Trajectory", "conversation": {"turns": []}})

    def test_no_redundant_jump(self):
        ui = MagicMock()
        render_hint(ui, demo_hint(4), navigation_key="view", selected_view="Outcome Trajectory")
        ui.info.assert_called_once()
        ui.button.assert_not_called()

    def test_mobile_hint_uses_tab_instruction(self):
        ui = MagicMock()
        render_hint(ui, demo_hint(3), mobile_chat=True)
        self.assertIn("Companion tab", ui.info.call_args.args[0])
        ui.button.assert_not_called()

    def test_hidden_hint_renders_nothing(self):
        ui = MagicMock()
        render_hint(ui, None)
        self.assertFalse(ui.mock_calls)

    def test_hints_focus_on_the_lesson(self):
        self.assertEqual(live_hint({"turns": [{"status": "complete"}]}).text,
                         "The Companion estimates how you guided the AI and offers suggestions for what to say next.")
        for position in range(1, 7):
            text = demo_hint(position).text.lower()
            for qualification in ("not grades", "not a measurement", "does not prove"):
                self.assertNotIn(qualification, text)
