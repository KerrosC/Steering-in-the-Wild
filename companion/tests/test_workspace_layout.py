"""Workspace preference and one-shot viewport detection regressions."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from companion.src.workspace_layout import (
    DETECTION_KEY,
    LAYOUT_OPTIONS,
    MOBILE_MAX_WIDTH,
    detect_initial_workspace,
    resolve_workspace_layout,
)


class WorkspaceLayoutTests(unittest.TestCase):
    def make_streamlit(self, layout):
        st = Mock()
        st.session_state = {}
        st.components.v2.component.return_value.return_value = (
            SimpleNamespace(layout=layout)
        )
        return st

    def test_auto_uses_detected_layout(self):
        for layout in ("Mobile", "Desktop"):
            self.assertEqual(resolve_workspace_layout("Auto", layout), layout)
        self.assertEqual(LAYOUT_OPTIONS[0], "Auto")

    def test_manual_preference_overrides_detection(self):
        self.assertEqual(resolve_workspace_layout("Mobile", "Desktop"), "Mobile")
        self.assertEqual(resolve_workspace_layout("Desktop", "Mobile"), "Desktop")
        self.assertEqual(resolve_workspace_layout("Mobile", None), "Mobile")

    def test_public_mode_ignores_manual_or_stale_preferences(self):
        for preference in (*LAYOUT_OPTIONS, None, "invalid"):
            for detected, expected in (
                ("Mobile", "Mobile"), ("Desktop", "Desktop"),
                (None, "Desktop"),
            ):
                with self.subTest(preference=preference, detected=detected):
                    self.assertEqual(
                        resolve_workspace_layout(
                            preference, detected, public_mode=True,
                        ),
                        expected,
                    )

    def test_unknown_detection_falls_back(self):
        for invalid in (None, "", "invalid", 390):
            self.assertEqual(resolve_workspace_layout("Auto", invalid), "Desktop")

    def test_valid_probe_persists_without_remounting(self):
        st = self.make_streamlit("Mobile")
        self.assertEqual(detect_initial_workspace(st), "Mobile")
        self.assertEqual(st.session_state[DETECTION_KEY], "Mobile")
        self.assertEqual(detect_initial_workspace(st, allow_probe=False), "Mobile")
        self.assertEqual(detect_initial_workspace(st), "Mobile")
        st.components.v2.component.assert_called_once()
        registration = st.components.v2.component.call_args.kwargs["js"]
        self.assertIn(f"max-width: {MOBILE_MAX_WIDTH}px", registration)
        self.assertNotIn("addEventListener", registration)

    def test_pending_or_invalid_probe_does_not_overwrite_state(self):
        for invalid in (None, "invalid"):
            st = self.make_streamlit(invalid)
            self.assertIsNone(detect_initial_workspace(st))
            self.assertNotIn(DETECTION_KEY, st.session_state)
            probe = st.components.v2.component.return_value
            self.assertEqual(probe.call_args.kwargs["default"], {"layout": None})
            self.assertTrue(callable(probe.call_args.kwargs["on_layout_change"]))

    def test_no_probe_during_existing_conversation(self):
        st = self.make_streamlit("Mobile")
        self.assertIsNone(detect_initial_workspace(st, allow_probe=False))
        st.components.v2.component.assert_not_called()
        self.assertNotIn(DETECTION_KEY, st.session_state)
