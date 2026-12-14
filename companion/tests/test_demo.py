"""Demonstration isolation, prefix integrity and offline artifact contract.

The minimal records used in unit tests are intentionally fabricated test data;
no such records are packaged as demonstration predictions.
"""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock, patch

from companion.src.aggravation import aggravation_for_turn
from companion.src.demo_fixture import EXCHANGES, VERSION, demo_prefix, load_fixture, validate_fixture
from companion.src.demo_ui import ACTIVE_KEY, POSITION_KEY, enter_demo, exit_demo
from companion.src.welcome_ui import PROMPT_COMPOSER_KEY
from companion.src.steering_profile import profile_for_turn


def unit_test_fixture():
    state = {"data_origin": "demo", "task_number": 1, "task_id": "test-task",
             "conversation_id": "test-demo", "turns": []}
    for i, (prompt, response) in enumerate(EXCHANGES, 1):
        turn_id = f"test-{i}"
        prior_ids = [turn["turn_id"] for turn in state["turns"]]
        turn = {"turn_id": turn_id, "task_id": state["task_id"],
                "conversation_id": state["conversation_id"], "task_position": i,
                "conversation_position": i, "status": "complete",
                "user_prompt": prompt, "assistant_response": response,
                "response_metadata": {},
                "steering_analysis": {"turn_id": turn_id, "prior_turn_ids": prior_ids,
                                      "prediction": {"inference_status": "ok",
                                                     "tactics": [], "no_steering": True}},
                "dsat_analysis": {"turn_id": turn_id, "inference_status": "ok",
                                  "dsat_score": i / 10, "dsat_status": "restricted", "dsat_pred": False},
                "recommendation_analysis": {"status": "ready", "position": i,
                                            "task_id": state["task_id"],
                                            "messages": [], "selected_ids": []}}
        state["turns"].append(turn)
        turn["aggravation_analysis"] = aggravation_for_turn(state, turn_id)
    return {"version": VERSION, "state": state}


class DemoUnitTests(unittest.TestCase):
    def test_six_turn_prefixes_are_independent(self):
        fixture = validate_fixture(unit_test_fixture())
        original = deepcopy(fixture)
        self.assertEqual(len(EXCHANGES), 6)
        for i in range(1, len(EXCHANGES) + 1):
            prefix = demo_prefix(fixture, i)
            self.assertEqual(len(prefix["turns"]), i)
            profile = profile_for_turn(prefix, prefix["turns"][-1]["turn_id"])
            self.assertEqual(profile["n_available_turns"], i)
            prefix["turns"][-1]["user_prompt"] = "changed"
        self.assertEqual(fixture, original)

    def test_invalid_steps_are_rejected(self):
        for position in (0, len(EXCHANGES) + 1, -1, 1.5, True):
            with self.subTest(position=position), self.assertRaises(ValueError):
                demo_prefix(unit_test_fixture(), position)

    def test_rejects_unavailable_or_invalid_analytics(self):
        for key, field, value in (("dsat_analysis", "dsat_score", 1.1),
                                  ("aggravation_analysis", "aggravation", 0.9),
                                  ("recommendation_analysis", "position", 4),
                                  ("steering_analysis", "prior_turn_ids", ["future"])):
            fixture = unit_test_fixture()
            fixture["state"]["turns"][0][key][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_fixture(fixture)

    def test_rejects_hosted_metadata_and_changed_script(self):
        for field, value in (("response_metadata", {"model": "hosted"}),
                             ("contextual_analysis", {}), ("user_prompt", "changed")):
            fixture = unit_test_fixture()
            fixture["state"]["turns"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_fixture(fixture)

    def test_missing_fixture_never_triggers_generation(self):
        with tempfile.TemporaryDirectory() as root, patch(
            "companion.src.demo_fixture.build_fixture"
        ) as build:
            path = Path(root) / "missing.json"
            with self.assertRaises(FileNotFoundError):
                load_fixture(path)
            build.assert_not_called()

    def test_fixture_roundtrip_and_version_gate(self):
        fixture = unit_test_fixture()
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "demo.json"
            path.write_text(json.dumps(fixture), encoding="utf-8")
            self.assertEqual(load_fixture(path), fixture)
            fixture["version"] = "b2b-gtm-1.0.0"
            path.write_text(json.dumps(fixture), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_fixture(path)

    def test_enter_exit_preserves_live_state_and_draft(self):
        ui = MagicMock()
        ui.session_state = {"conversation": {"turns": []}, "qa_events": [],
                            "public_prompt_attempts": [1],
                            "next_prompt_presentation": {"visible_ids": ["live"]},
                            PROMPT_COMPOSER_KEY: "My own task"}
        original = deepcopy(ui.session_state)
        enter_demo(ui)
        self.assertTrue(ui.session_state[ACTIVE_KEY])
        self.assertEqual(ui.session_state[POSITION_KEY], 0)
        # Simulate Streamlit removing a widget not rendered in the demo.
        del ui.session_state[PROMPT_COMPOSER_KEY]
        exit_demo(ui)
        self.assertEqual(ui.session_state, original)
        self.assertEqual(ui.rerun.call_count, 2)


class DemoFrozenPipelineTests(unittest.TestCase):
    def test_real_offline_fixture_generation(self):
        """Same frozen models required by the existing analytical integration tests."""
        from companion.src.demo_fixture import build_fixture
        with patch("companion.src.contextual_service.reason_about_recommendations",
                   side_effect=AssertionError("Hosted inference not allowed")) as hosted:
            fixture = build_fixture()
        hosted.assert_not_called()
        validate_fixture(fixture)
        for turn in fixture["state"]["turns"]:
            self.assertEqual(turn["response_metadata"], {})
            self.assertTrue(turn["aggravation_analysis"]["aggravation_valid"])
        # Captured GTM-11 discovery results, not authored target labels.
        # Compare with regenerated model outputs; tolerate tiny float differences.
        expected = (
            (
                ('goal_specification', 'requirements_constraints'),
                0.0016589314709458043, 0.0016589314709458043,
                ('IND-REQ-REINF', 'CTXMSG-REQ-CTX'),
                False, False,
            ),
            (
                ('context_provision', 'requirements_constraints'),
                0.01209938638977954, 0.006879158930362672,
                ('CTXMSG-CTX-REQ-CTX', 'MULTIMSG-CLA-APX'),
                False, False,
            ),
            (
                ('clarification_elaboration', 'correction_revision', 'approach_exploration_brainstorming'),
                0.04181720780262812, 0.02695829709620383,
                ('DIAGMSG-CTX-REV', 'CTXMSG-REV-CLA'),
                False, False,
            ),
            (
                ('correction_revision',),
                0.7508896739360527, 0.3963534408693404,
                ('CTXMSG-REV-CTX', 'CTXMSG-REV-CLA'),
                True, False,
            ),
            (
                ('verification_challenge',),
                0.09402602451666736, 0.42245784922636,
                ('CTXMSG-VER-CLA', 'IND-REQ-REINF'),
                False, False,
            ),
            (
                ('requirements_constraints', 'collaborative_task_management'),
                0.0067871480388046615, 0.05040658627773601,
                ('DIAGMSG-CLA-VER', 'CTXMSG-REQ-CTX'),
                False, False,
            ),
        )
        self.assertEqual(len(fixture["state"]["turns"]), len(expected))
        for turn, (tactics, dsat, recent, guidance, detected, uncertain) in zip(
            fixture["state"]["turns"], expected
        ):
            with self.subTest(position=turn["task_position"]):
                self.assertEqual(tuple(turn["steering_analysis"]["prediction"]["tactics"]), tactics)
                self.assertAlmostEqual(turn["dsat_analysis"]["dsat_score"], dsat, places=8)
                self.assertAlmostEqual(turn["aggravation_analysis"]["aggravation"], recent, places=8)
                self.assertEqual(tuple(turn["recommendation_analysis"]["selected_ids"]), guidance)
                self.assertEqual(turn["dsat_analysis"]["dsat_pred"], detected)
                self.assertEqual(turn["dsat_analysis"]["dsat_uncertain"], uncertain)
