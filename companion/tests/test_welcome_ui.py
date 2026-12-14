"""Local onboarding regressions: no Streamlit server or inference required."""

import unittest
from unittest.mock import MagicMock

from companion.src.presentation import TACTIC_NAMES
from companion.src.welcome_ui import (
    PROMPT_COMPOSER_KEY, STARTER_PROMPTS, render_welcome,
)


class WelcomeTests(unittest.TestCase):
    def make_ui(self):
        ui = MagicMock()
        ui.session_state = {
            "conversation": {"turns": []},
            "public_prompt_attempts": [],
            "next_prompt_presentation": {"visible_ids": ["opening"]},
        }
        ui.button.return_value = False
        return ui

    def test_starters_are_distinct_and_within_public_limits(self):
        self.assertEqual(len(STARTER_PROMPTS), 4)
        self.assertEqual(len({topic for topic, _ in STARTER_PROMPTS}), 4)
        for _, prompt in STARTER_PROMPTS:
            self.assertTrue(prompt.strip())
            self.assertLessEqual(len(prompt.encode("utf-8")), 4000)

    def test_idle_render_does_not_modify_state(self):
        ui = self.make_ui()
        ui.session_state[PROMPT_COMPOSER_KEY] = "My own draft"
        before = dict(ui.session_state)
        self.assertIsNone(render_welcome(ui))
        self.assertEqual(ui.session_state, before)
        self.assertEqual(ui.button.call_count, 4)
        # Render only concise task labels; expose the full prompt separately.
        for call, (topic, prompt) in zip(ui.button.call_args_list, STARTER_PROMPTS):
            self.assertEqual(call.args, (topic,))
            self.assertLessEqual(len(topic), 24)
            self.assertEqual(call.kwargs["help"], prompt)
        ui.grid.assert_called_once_with(2, min_column_width=240, gap="xsmall")

    def test_each_starter_only_populates_the_composer(self):
        for index, (_, prompt) in enumerate(STARTER_PROMPTS):
            with self.subTest(index=index):
                ui = self.make_ui()
                ui.button.side_effect = [i == index for i in range(4)]
                before = dict(ui.session_state)
                self.assertIsNone(render_welcome(ui))
                self.assertEqual(ui.session_state, {
                    **before, PROMPT_COMPOSER_KEY: prompt,
                })
                self.assertEqual(ui.session_state["conversation"]["turns"], [])
                self.assertEqual(ui.session_state["public_prompt_attempts"], [])
                ui.rerun.assert_not_called()
                ui.chat_input.assert_not_called()

    def test_research_explains_all_tactics_and_limitations(self):
        ui = self.make_ui()
        render_welcome(ui)
        text = "\n".join(c.args[0] for c in ui.markdown.call_args_list)
        for name in TACTIC_NAMES.values():
            self.assertIn(name, text)
        self.assertIn("do not establish", text)
        ui.expander.assert_called_once_with("About the Research", expanded=False)
