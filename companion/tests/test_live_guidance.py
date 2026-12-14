"""Live recommendation visibility, editable drafts and public defaults."""
import unittest
from copy import deepcopy
from unittest.mock import patch, MagicMock
from companion.src.conversation_state import create_conversation, start_new_task
from companion.src.live_guidance import (
    ANALYTICAL_VIEWS, initialize_public_defaults, guidance_visible_for_submission,
    prompt_starter, starter_identity, apply_prompt_starter,
)
from companion.src.welcome_ui import PROMPT_COMPOSER_KEY
from companion.src.tour_ui import LIVE_HINTS_HIDDEN
from companion.src.augmentation_ui import capture_presentation, prepare_submission_augmentation
from companion.src import recommendation_ui as recommendations
from companion.src import steering_ui as steering


def workspace():
    state = create_conversation('test')
    message = {'recommendation_id': 'CONTEXTUAL-1-1', 'role': 'primary',
               'source': 'generated', 'target_tactics': ['REQ', 'CTM'],
               'message': 'Define the cost per lead and conversion-rate criteria for the pilot.'}
    record = {'task_id': state['task_id'], 'position': 1, 'guidance_for_position': 2,
              'status': 'ready', 'guidance_source': 'contextual', 'engine_version': 'test',
              'messages': [message], 'selected_ids': [message['recommendation_id']],
              'displayed_ids': [message['recommendation_id']], 'first_displayed_at': {}}
    state['turns'].append({'task_id': state['task_id'], 'task_position': 1,
                           'status': 'complete', 'contextual_analysis': {'status': 'ready', 'presentation': record}})
    session = {'conversation': state, 'recommendation_intelligence': 'contextual'}
    identity = starter_identity(state, record, message, 'contextual')
    return state, record, message, session, identity


class LiveGuidanceTests(unittest.TestCase):
    def test_defaults_preserve_explicit_preference(self):
        session = {}
        initialize_public_defaults(session, public_mode=False)
        self.assertNotIn(LIVE_HINTS_HIDDEN, session)
        initialize_public_defaults(session, public_mode=True)
        self.assertTrue(session[LIVE_HINTS_HIDDEN])
        session[LIVE_HINTS_HIDDEN] = False
        initialize_public_defaults(session, public_mode=True)
        self.assertFalse(session[LIVE_HINTS_HIDDEN])

    def test_visibility_contract(self):
        for view in ANALYTICAL_VIEWS:
            self.assertTrue(guidance_visible_for_submission('Desktop', view, show_chat=True))
        self.assertFalse(guidance_visible_for_submission('Desktop', 'QA Diagnostics', show_chat=True))
        self.assertTrue(guidance_visible_for_submission('Mobile', 'QA Diagnostics', show_chat=True))
        self.assertFalse(guidance_visible_for_submission('Mobile', 'Overview', show_chat=False))

    def test_draft_preserves_exact_advice(self):
        _, _, message, _, _ = workspace()
        self.assertIn(message['message'], prompt_starter(message))
        self.assertIsNone(prompt_starter({'message': '界' * 2000}))
        self.assertIsNone(prompt_starter({'message': ''}))

    def test_callback_only_changes_composer(self):
        state, record, message, session, identity = workspace()
        before = deepcopy(session)
        self.assertTrue(apply_prompt_starter(session, identity, False, True))
        self.assertEqual(session.pop(PROMPT_COMPOSER_KEY), prompt_starter(message))
        self.assertEqual(session, before)

    def test_mobile_returns_to_conversation(self):
        _, _, _, session, identity = workspace()
        session['mobile_workspace_tab'] = 'Companion'
        self.assertTrue(apply_prompt_starter(session, identity, True, True))
        self.assertEqual(session['mobile_workspace_tab'], 'Conversation')

    def test_stale_context_rejected(self):
        for change in ('task', 'conversation', 'position', 'mode', 'pending', 'hidden', 'demo', 'synthetic', 'fallback'):
            with self.subTest(change=change):
                state, record, _, session, identity = workspace()
                if change == 'task': start_new_task(state)
                elif change == 'conversation': session['conversation'] = create_conversation('test')
                elif change == 'position': state['turns'].append(deepcopy(state['turns'][-1]))
                elif change == 'mode': session['recommendation_intelligence'] = 'historical'
                elif change == 'pending': state['turns'][-1]['status'] = 'pending'
                elif change == 'hidden': record['displayed_ids'] = []
                elif change == 'demo': session['public_demo_active'] = True
                elif change == 'synthetic': session['synthetic_workspace'] = {}
                elif change == 'fallback': record['guidance_source'] = 'historical'
                self.assertFalse(apply_prompt_starter(session, identity, False, True))
                self.assertNotIn(PROMPT_COMPOSER_KEY, session)

    def test_limit_rejected(self):
        state, _, _, session, identity = workspace()
        from companion.src.public_access import MAX_CONVERSATION_TURNS
        state['turns'][:0] = [{'task_id': 'previous', 'status': 'complete'}] * (MAX_CONVERSATION_TURNS - 1)
        self.assertFalse(apply_prompt_starter(session, identity, False, True))
        self.assertTrue(apply_prompt_starter(session, identity, False, False))

    def test_no_starter_for_general_or_unavailable(self):
        state, record, message, _, _ = workspace()
        self.assertIsNone(starter_identity(state, record, message, 'historical'))
        record['status'] = 'suppressed'
        self.assertIsNone(starter_identity(state, record, message, 'contextual'))

    def test_cards_render_action_only_when_enabled(self):
        state, record, _, _, identity = workspace()
        with patch.object(recommendations, 'st'), patch.object(recommendations, 'render_recommendation_card') as card:
            recommendations.render_recommendations(record, state=state, intelligence='contextual')
            self.assertNotIn('starter', card.call_args.kwargs)
            recommendations.render_recommendations(record, state=state, intelligence='contextual', enable_prompt_starters=True)
            self.assertEqual(card.call_args.kwargs['starter'], identity)
            recommendations.render_mobile_guidance(record, state=state, intelligence='contextual', enable_prompt_starters=True)
            self.assertEqual(card.call_args.kwargs['workspace'], 'chat')
            self.assertTrue(card.call_args.kwargs['mobile'])

    def test_native_button_callback_not_submission(self):
        _, _, message, session, identity = workspace()
        with patch.object(recommendations, 'st') as ui, patch.object(recommendations, 'render_tactic_labels'):
            ui.session_state = session
            recommendations.render_recommendation_card(message, starter=identity, mobile=True)
            kwargs = ui.button.call_args.kwargs
            self.assertEqual(ui.button.call_args.args[0], 'Use suggestion')
            self.assertNotIn(PROMPT_COMPOSER_KEY, session)
            self.assertTrue(kwargs['on_click'](*kwargs['args']))
            self.assertIn(PROMPT_COMPOSER_KEY, session)

    def test_all_live_views_and_demo_isolation(self):
        state, record, _, _, _ = workspace()
        for view in (*ANALYTICAL_VIEWS, 'QA Diagnostics'):
            for captured in (False, True):
                if captured and view == 'QA Diagnostics': continue
                with self.subTest(view=view, captured=captured), \
                     patch.object(steering, 'st') as ui, \
                     patch.object(steering, 'synchronize_active_recommendations', return_value=record) as live, \
                     patch.object(steering, 'captured_active_record', return_value=record) as offline, \
                     patch.object(steering, 'guided_render_view', return_value=view), \
                     patch.object(steering, 'render_overview') as overview, \
                     patch.object(steering, 'render_recommendations', return_value=record) as guidance, \
                     patch.object(steering, 'render_profile'), patch.object(steering, 'render_trajectory'), \
                     patch.object(steering, 'render_outcome_trajectory'), patch.object(steering, 'render_qa'):
                    ui.session_state = {}; ui.selectbox.return_value = view
                    result = steering.render_steering_companion(state, qa_enabled=True, captured_only=captured,
                        intelligence='contextual', persistent_guidance=True, enable_prompt_starters=True)
                    self.assertEqual(guidance.call_count, int(not captured and view in ANALYTICAL_VIEWS[1:]))
                    self.assertEqual(overview.call_count, int(view == 'Overview'))
                    if view == 'Overview':
                        self.assertEqual(overview.call_args.kwargs['enable_prompt_starters'], not captured)
                    self.assertIs(result, record if view == 'Overview' or (not captured and view in ANALYTICAL_VIEWS) else None)
                    self.assertEqual(live.call_count, int(not captured))
                    self.assertEqual(offline.call_count, int(captured))

    def test_augmentation_uses_actual_rendered_record(self):
        state, record, _, _, _ = workspace()
        presentation = capture_presentation(state, record, 'Desktop', 'contextual')
        for view in (*ANALYTICAL_VIEWS, 'QA Diagnostics'):
            snap = prepare_submission_augmentation(state, mode='augmented', layout_mode='Desktop',
                presentation=presentation, intelligence='contextual',
                allow_visible=guidance_visible_for_submission('Desktop', view, show_chat=True))
            self.assertEqual(snap['status'] == 'prepared', view != 'QA Diagnostics')

if __name__ == '__main__': unittest.main()
