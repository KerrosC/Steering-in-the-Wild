"""Interactive tour action gates, offline replay, and presentation isolation."""
import unittest
from copy import deepcopy
from pathlib import Path
import tempfile
from unittest.mock import MagicMock, patch

from companion.src.spotlight_ui import (
    POSITION_KEY, SPOTLIGHT_KEY, STYLE_KEY, MODE_KEY, BRIDGE_KEY, STEPS, ADVANCED_STEPS,
    steps_for, current_step, transition, prepared_prompt, select_destination, view_selected,
    mode_selected, anchor_context, module_source, load_assets, render_spotlight, next_label,
    reconcile_view_selection, confirm_native_view, native_anchor, NATIVE_ANCHORS,
    reconcile_native_controls, guided_render_view, guided_render_settings, can_send_prepared,
)
from companion.src.demo_ui import ACTIVE_KEY, CONTROLS_KEY, enter_demo, exit_demo, manual_submit, render_demo_response, render_demo_chat_actions, demo_transcript
from companion.src.demo_advanced import observed_state, load_advanced, fingerprint
from test_demo import unit_test_fixture


def advance(session):
    step = current_step(session[SPOTLIGHT_KEY]['step'], steps_for(session))
    token = session[SPOTLIGHT_KEY]['token']
    if step.required_view:
        session['companion_view_demo'] = step.required_view
        return view_selected(session, 'companion_view_demo', token)
    if step.action == 'submit':
        return transition(session, 'submit', token=token, submitted=prepared_prompt(step.prompt))
    if step.action in ('style', 'mode'):
        key, value = (STYLE_KEY, 'contextual') if step.action == 'style' else (MODE_KEY, 'augmented')
        session[key] = value
        return mode_selected(session, key, token, step.action)
    return transition(session, 'next', token=token)


def advance_to(session, *, section=None, action=None):
    while session[SPOTLIGHT_KEY]['active']:
        step = current_step(session[SPOTLIGHT_KEY]['step'], steps_for(session))
        if (section is None or step.section == section) and (action is None or step.action == action):
            return
        select_destination(session, 'demo')
        assert advance(session)
    raise AssertionError('Requested lesson not reached')


class SpotlightTests(unittest.TestCase):
    def test_complete_guided_navigation(self):
        for advanced in (False, True):
            session = {'conversation': {'turns': []}}
            transition(session, 'start', advanced=advanced)
            for i, step in enumerate(steps_for(session), 1):
                self.assertEqual(session[POSITION_KEY], step.prompt)
                self.assertEqual(session[SPOTLIGHT_KEY]['step'], i)
                select_destination(session, 'demo')
                before = session[POSITION_KEY]
                self.assertTrue(advance(session))
                if step.action != 'submit':
                    self.assertEqual(session[POSITION_KEY], before)
            self.assertEqual(session[POSITION_KEY], 7 if advanced else 6)
            self.assertTrue(session[SPOTLIGHT_KEY]['completed'])
            self.assertEqual(session['conversation'], {'turns': []})

    def test_independent_entry_points_and_totals(self):
        for controls, count, start_position in ((False, 14, 0), (True, 6, 6)):
            st = MagicMock(); st.session_state = {'prompt_composer': 'My own draft'}
            enter_demo(st, controls=controls)
            self.assertEqual(st.session_state[CONTROLS_KEY], controls)
            self.assertEqual(st.session_state[POSITION_KEY], start_position)
            transition(st.session_state, 'start', advanced=controls)
            self.assertEqual(len(steps_for(st.session_state)), count)
            self.assertEqual(st.session_state[POSITION_KEY], start_position)
            self.assertEqual(st.session_state[STYLE_KEY], 'historical')
            self.assertEqual(st.session_state[MODE_KEY], 'advisory')
            exit_demo(st)
            self.assertNotIn(CONTROLS_KEY, st.session_state)
            self.assertEqual(st.session_state['prompt_composer'], 'My own draft')

    def test_composer_requires_exact_text_and_native_action(self):
        s = {}; transition(s, 'start')
        token = s[SPOTLIGHT_KEY]['token']
        self.assertFalse(transition(s, 'next', token=token))
        self.assertFalse(transition(s, 'submit', token=token, submitted='Different text'))
        self.assertEqual(s[POSITION_KEY], 0)
        self.assertFalse(transition(s, 'submit', token=token, submitted=prepared_prompt(0)))
        self.assertTrue(advance(s))
        self.assertEqual(s[POSITION_KEY], 1)
        self.assertFalse(transition(s, 'submit', token=token, submitted=prepared_prompt(0)))

    def test_all_prompt_gates(self):
        self.assertEqual([s.prompt for s in STEPS if s.action == 'submit'], list(range(6)))
        self.assertEqual([s.prompt for s in ADVANCED_STEPS if s.action == 'submit'], [6])
        self.assertEqual([s.required_view for s in STEPS if s.required_view], ['Steering Profile', 'Steering Trajectory', 'Outcome Trajectory'])

    def test_wrong_view_and_previous(self):
        s = {}; transition(s, 'start'); select_destination(s, 'demo')
        advance_to(s, section='navigation')
        token = s[SPOTLIGHT_KEY]['token']
        self.assertFalse(transition(s, 'select', token=token, selected_view='Outcome Trajectory'))
        self.assertFalse(transition(s, 'next', token=token))
        self.assertTrue(advance(s))
        self.assertTrue(transition(s, 'previous'))
        select_destination(s, 'demo')
        self.assertEqual(s['companion_view_demo'], 'Overview')
        self.assertFalse(transition(s, 'next'))

    def test_advanced_modes_require_selection(self):
        s = {}; transition(s, 'start', advanced=True)
        advance_to(s, action='style')
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).action, 'style')
        token = s[SPOTLIGHT_KEY]['token']
        self.assertFalse(transition(s, 'next', token=token))
        self.assertFalse(transition(s, 'style', token=token, submitted='historical'))
        self.assertTrue(advance(s))
        self.assertTrue(advance(s))
        self.assertFalse(transition(s, 'mode', token=s[SPOTLIGHT_KEY]['token'], submitted='advisory'))
        self.assertTrue(advance(s))
        self.assertEqual(s[MODE_KEY], 'augmented')
        self.assertTrue(transition(s, 'previous'))
        self.assertEqual(s[MODE_KEY], 'advisory')
        self.assertEqual(s[STYLE_KEY], 'contextual')

    def test_mobile_and_stale_events(self):
        s = {'mobile_workspace_tab': 'Conversation', 'companion_view_live': 'Overview'}
        transition(s, 'start', advanced=True)
        for step in steps_for(s):
            target = select_destination(s, 'demo', mobile=True)
            self.assertEqual(target[0], step.section)
            self.assertEqual(s['demo_workspace_tab'], 'Conversation' if step.section in ('composer', 'guided_response', 'chat_actions') else 'Companion')
            token = s[SPOTLIGHT_KEY]['token']
            self.assertTrue(advance(s))
            self.assertFalse(transition(s, 'skip', token=token))
        self.assertEqual(s['mobile_workspace_tab'], 'Conversation')
        self.assertEqual(s['companion_view_live'], 'Overview')

    def test_skip_preserves_observed_count(self):
        s = {}; transition(s, 'start'); advance(s); advance(s)
        self.assertTrue(transition(s, 'skip'))
        self.assertEqual(s[POSITION_KEY], 1)
        self.assertFalse(s[SPOTLIGHT_KEY]['active'])
        transition(s, 'start'); transition(s, 'error')
        self.assertEqual(s[POSITION_KEY], 0)

    def test_manual_replay(self):
        s = {}; self.assertFalse(manual_submit(s, 'Wrong'))
        for i in range(6): self.assertTrue(manual_submit(s, prepared_prompt(i)))
        self.assertFalse(manual_submit(s, prepared_prompt(6), advanced=True, overview=True))
        s.update({STYLE_KEY: 'contextual', MODE_KEY: 'augmented'})
        self.assertFalse(manual_submit(s, prepared_prompt(6), advanced=True, overview=False))
        self.assertTrue(manual_submit(s, prepared_prompt(6), advanced=True, overview=True))
        self.assertEqual(s[POSITION_KEY], 7)

    def test_observed_state_and_missing_asset(self):
        fixture = unit_test_fixture(); original = deepcopy(fixture)
        for i in range(7): self.assertEqual(len(observed_state(fixture, i)['turns']), i)
        self.assertEqual(fixture, original)
        with self.assertRaises(ValueError): observed_state(fixture, 7)
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(load_advanced(fixture, Path(root)/'missing.json'))
        self.assertEqual(fingerprint(fixture), fingerprint(original))

    def test_prefix_never_exposes_advanced_before_six(self):
        fixture = unit_test_fixture(); extension = {'contextual_analysis': {'status':'ready'}, 'turn': {'task_position':7}}
        for i in range(6):
            self.assertTrue(all('contextual_analysis' not in t for t in observed_state(fixture,i,extension)['turns']))
        self.assertEqual(len(observed_state(fixture,6,extension)['turns']),6)
        self.assertEqual(len(observed_state(fixture,7,extension)['turns']),7)

    def test_exit_preserves_live_settings(self):
        st = MagicMock(); st.session_state = {ACTIVE_KEY: True, 'conversation': {'turns':[]}, 'recommendation_intelligence':'historical', 'steering_mode':'advisory'}
        transition(st.session_state,'start',advanced=True)
        exit_demo(st)
        self.assertEqual(st.session_state, {'conversation': {'turns':[]}, 'recommendation_intelligence':'historical', 'steering_mode':'advisory'})

    def test_anchor_and_bridge_gate(self):
        st = MagicMock(); st.session_state = {}
        transition(st.session_state, 'start')
        target = select_destination(st.session_state,'demo')
        with anchor_context(st, None, 'composer'): pass
        st.container.assert_not_called()
        with anchor_context(st,target,'composer'): pass
        st.container.assert_called_once()
        render_spotlight(st,target,('const companionSpotlightFactory=f;', '.driver-popover{}'))
        args = st.components.v2.component.return_value.call_args.kwargs
        self.assertEqual(args['data']['requiredView'],'submit')
        self.assertEqual(args['key'], BRIDGE_KEY + '_' + args['data']['token'])
        st.session_state[args['key']] = {'action':{'action':'next','token':args['data']['token']}}
        args['on_action_change']()
        self.assertEqual(st.session_state[POSITION_KEY],0)

    def test_module_and_assets(self):
        self.assertIn('companionSpotlightFactory = f',module_source('const f=()=>{};export{f as driver};'))
        with self.assertRaises(ValueError): module_source('window.driver={};')
        with tempfile.TemporaryDirectory() as root, patch('companion.src.spotlight_ui.ASSETS',Path(root)):
            try:
                load_assets.cache_clear(); self.assertIsNone(load_assets())
                (Path(root)/'driver.js.mjs').write_text('const f=()=>{};export{f as driver};')
                (Path(root)/'driver.css').write_text('.driver-popover{}')
                (Path(root)/'license').write_text('MIT')
                load_assets.cache_clear(); self.assertIsNotNone(load_assets())
            finally: load_assets.cache_clear()

    def test_native_view_rerun_recovers_missing_callback(self):
        s = {}; transition(s, 'start'); select_destination(s, 'demo')
        advance_to(s, section='navigation')
        select_destination(s, 'demo')
        s['companion_view_demo'] = 'Outcome Trajectory'
        self.assertFalse(reconcile_view_selection(s, 'demo'))
        s['companion_view_demo'] = 'Steering Profile'
        self.assertTrue(reconcile_view_selection(s, 'demo'))
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).section, 'profile')
        self.assertEqual(s[POSITION_KEY], 2)
        s.pop('companion_view_demo')
        self.assertEqual(select_destination(s, 'demo')[0], 'profile')
        self.assertEqual(s['companion_view_demo'], 'Steering Profile')
        self.assertFalse(reconcile_view_selection(s, 'demo'))

    def test_bridge_identity_changes_after_dropdown(self):
        st = MagicMock(); st.session_state = s = {}
        transition(s, 'start'); select_destination(s, 'demo')
        advance_to(s, section='navigation')
        assets = ('const companionSpotlightFactory=f;', '.driver-popover{}')
        render_spotlight(st, select_destination(s,'demo'), assets)
        old = st.components.v2.component.return_value.call_args.kwargs
        self.assertTrue(advance(s))
        render_spotlight(st, select_destination(s,'demo'), assets)
        new = st.components.v2.component.return_value.call_args.kwargs
        self.assertNotEqual(old['key'], new['key'])
        s[old['key']] = {'action': {'action': 'skip', 'token': old['data']['token']}}
        old['on_action_change']()
        self.assertTrue(s[SPOTLIGHT_KEY]['active'])
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).section, 'profile')
        self.assertEqual(new['data']['section'], 'profile')

    def test_mobile_tab_instruction_only_on_first_analytical_lesson(self):
        from companion.src.spotlight_ui import step_description
        st = MagicMock(); st.session_state = s = {}
        transition(s, 'start'); advance_to(s, section='tactics')
        assets = ('const companionSpotlightFactory=f;', '.driver-popover{}')
        target = select_destination(s, 'demo', mobile=True)
        before = deepcopy(s)
        for mobile in (False, True):
            render_spotlight(st, target, assets, mobile=mobile)
            data = st.components.v2.component.return_value.call_args.kwargs['data']
            self.assertEqual(data['position'], 2)
            self.assertEqual(data['total'], 14)
            self.assertEqual(data['description'], step_description(STEPS[1], mobile=mobile))
            self.assertEqual('tabs above' in data['description'], mobile)
        self.assertEqual(s, before)
        self.assertEqual(len(ADVANCED_STEPS), 6)
        for step in STEPS[:1] + STEPS[2:] + ADVANCED_STEPS:
            self.assertEqual(step_description(step, mobile=True), step.description)

    def test_failed_anchor_keeps_same_lesson_active(self):
        s = {}; transition(s, 'start')
        advance_to(s, section='profile')
        token = s[SPOTLIGHT_KEY]['token']
        self.assertTrue(transition(s, 'error', token=token))
        self.assertTrue(s[SPOTLIGHT_KEY]['visual_failed'])
        self.assertEqual(s[POSITION_KEY], 2)
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).section, 'profile')
        self.assertTrue(s[SPOTLIGHT_KEY]['active'])
        self.assertEqual(select_destination(s,'demo')[0], 'profile')
        self.assertTrue(transition(s, 'next', token=token))
        self.assertFalse(s[SPOTLIGHT_KEY].get('visual_failed', False))
        self.assertFalse(transition(s, 'skip', token=token))

    def test_native_dropdown_confirmed_by_return_value(self):
        s = {}; transition(s, 'start')
        for i, step in enumerate(steps_for(s), 1):
            target = select_destination(s, 'demo')
            if step.required_view:
                self.assertEqual(target, ('navigation', NATIVE_ANCHORS['navigation']))
                self.assertFalse(confirm_native_view(s, step.view))
                self.assertEqual(s[SPOTLIGHT_KEY]['step'], i)
                # The real widget returns the selection even without a callback.
                s['companion_view_demo'] = step.required_view
                self.assertTrue(confirm_native_view(s, step.required_view))
                select_destination(s, 'demo')
                self.assertEqual(s['companion_view_demo'], step.required_view)
                self.assertEqual(s[POSITION_KEY], step.prompt)
                self.assertEqual(s[SPOTLIGHT_KEY]['step'], i+1)
            else:
                self.assertTrue(advance(s))
        self.assertTrue(s[SPOTLIGHT_KEY]['completed'])

    def test_native_gate_survives_visual_failure(self):
        s = {}; transition(s, 'start')
        advance_to(s, section='navigation')
        target = select_destination(s, 'demo')
        token = s[SPOTLIGHT_KEY]['token']
        self.assertTrue(transition(s, 'error', token=token))
        self.assertTrue(s[SPOTLIGHT_KEY]['active'])
        self.assertEqual(select_destination(s, 'demo'), target)
        self.assertFalse(transition(s, 'next', token=token))
        self.assertTrue(confirm_native_view(s, 'Steering Profile'))
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).section, 'profile')
        self.assertFalse(s[SPOTLIGHT_KEY].get('visual_failed', False))
        self.assertTrue(s[SPOTLIGHT_KEY]['active'])

    def test_native_gates_reconciled_before_render(self):
        for advanced in (False, True):
            s = {}; transition(s, 'start', advanced=advanced)
            for i, step in enumerate(steps_for(s), 1):
                select_destination(s, 'demo')
                if step.required_view or step.action in ('style', 'mode'):
                    key = ('companion_view_demo' if step.required_view else
                           STYLE_KEY if step.action == 'style' else MODE_KEY)
                    value = step.required_view or ('contextual' if step.action == 'style' else 'augmented')
                    self.assertFalse(reconcile_native_controls(s, 'demo'))
                    s[key] = value
                    self.assertTrue(reconcile_native_controls(s, 'demo'))
                    self.assertEqual(s[SPOTLIGHT_KEY]['step'], i + 1)
                    self.assertEqual(s[POSITION_KEY], step.prompt)
                    self.assertTrue(s[SPOTLIGHT_KEY]['active'])
                    self.assertFalse(reconcile_native_controls(s, 'demo'))
                else:
                    self.assertTrue(advance(s))


    def test_previous_restore_does_not_complete_gate(self):
        s = {}; transition(s, 'start')
        advance_to(s, section='profile')
        self.assertTrue(transition(s, 'previous'))
        s['companion_view_demo'] = 'Steering Profile'
        self.assertFalse(reconcile_native_controls(s, 'demo'))
        self.assertEqual(select_destination(s, 'demo')[0], 'navigation')
        self.assertEqual(s['companion_view_demo'], 'Overview')

    def test_confirmed_lesson_uses_correct_chart_despite_widget_reset(self):
        s = {}; transition(s, 'start')
        for step in steps_for(s):
            select_destination(s, 'demo')
            if step.required_view:
                # Incorrect native selections remain real selections and do
                # not advance the gate. Only the correct choice commits it.
                self.assertEqual(guided_render_view(s, 'Overview'), 'Overview')
                self.assertTrue(confirm_native_view(s, step.required_view))
                target = select_destination(s, 'demo')
                # Reproduce the supplied trace: widget returns Overview on
                # the chart-render pass even though the gate was confirmed.
                self.assertEqual(guided_render_view(s, 'Overview'), step.required_view)
                self.assertTrue(s[SPOTLIGHT_KEY]['active'])
                self.assertNotEqual(target[0], 'navigation')
            else:
                self.assertTrue(advance(s))
        self.assertEqual(guided_render_view(s, 'Steering Profile'), 'Steering Profile')

    def test_advanced_settings_recover_after_native_widget_reset(self):
        s = {}; transition(s, 'start', advanced=True)
        advance_to(s, action='style')
        select_destination(s, 'demo')
        self.assertEqual(guided_render_settings(s), ('historical', 'advisory'))
        s[STYLE_KEY] = 'contextual'
        self.assertTrue(reconcile_native_controls(s, 'demo'))
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).section, 'guidance_comparison')
        select_destination(s, 'demo')
        s[STYLE_KEY] = 'historical'  # transient registration default
        self.assertEqual(guided_render_settings(s), ('contextual', 'advisory'))
        self.assertTrue(advance(s))
        select_destination(s, 'demo')
        self.assertEqual(guided_render_settings(s), ('contextual', 'advisory'))
        s[MODE_KEY] = 'augmented'
        self.assertTrue(reconcile_native_controls(s, 'demo'))
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).section, 'composer')
        select_destination(s, 'demo')
        intelligence, mode = guided_render_settings(s)
        s[STYLE_KEY], s[MODE_KEY], s['companion_view_demo'] = 'historical', 'advisory', 'Steering Profile'
        # The rendered composer depends on the confirmed settings, not on the
        # widget state after its registration.
        self.assertTrue(can_send_prepared(s, 6, 7, intelligence=intelligence, mode=mode, view='Overview'))
        self.assertTrue(s[SPOTLIGHT_KEY]['active'])
        self.assertEqual(select_destination(s, 'demo')[0], 'composer')
        self.assertEqual(guided_render_settings(s), ('contextual', 'augmented'))
        self.assertTrue(advance(s))
        self.assertFalse(can_send_prepared(s, 7, 7, intelligence=intelligence, mode=mode, view='Overview'))

    def test_advanced_composer_cannot_bypass_mode_gate(self):
        s = {}; transition(s, 'start', advanced=True)
        advance_to(s, action='mode')
        select_destination(s, 'demo')
        self.assertFalse(can_send_prepared(s, 6, 7, intelligence='contextual', mode='augmented', view='Overview'))
        self.assertFalse(reconcile_native_controls(s, 'demo'))
        self.assertEqual(current_step(s[SPOTLIGHT_KEY]['step'], steps_for(s)).action, 'mode')
        self.assertEqual(guided_render_settings(s), ('contextual', 'advisory'))
        self.assertFalse(can_send_prepared({}, 6, 7, intelligence='historical', mode='augmented', view='Overview'))
        self.assertTrue(can_send_prepared({}, 6, 7, intelligence='contextual', mode='augmented', view='Overview'))

    def test_native_anchor_is_stable(self):
        st = MagicMock()
        for section in NATIVE_ANCHORS:
            with native_anchor(st, section): pass
            with native_anchor(st, section): pass
            self.assertEqual(st.container.call_args_list[-1], st.container.call_args_list[-2])
            self.assertEqual(st.container.call_args.kwargs['key'], NATIVE_ANCHORS[section])

    def test_user_facing_copy(self):
        for steps in (STEPS,ADVANCED_STEPS):
            self.assertEqual(next_label(len(steps),steps),'Finish')
            for step in steps:
                self.assertNotIn('scripted',step.description.lower())
                self.assertNotIn('not targets',step.description.lower())
                self.assertNotIn('See Companion',step.description)
                if step.action == 'submit': self.assertIn('up arrow', step.description)

    def test_advanced_capture_must_match_base_and_acknowledged_invitation(self):
        from companion.src.demo_advanced import validate_advanced, VERSION, PROMPT
        base = unit_test_fixture()
        state = base['state']
        task_id = state['task_id']
        record = {'guidance_source':'contextual', 'task_id':task_id, 'position':6,
                  'guidance_for_position':7, 'status':'ready',
                  'messages':[{'recommendation_id':'test-1'}],
                  'selected_ids':['test-1'], 'displayed_ids':['test-1']}
        turn = {'turn_id':'test-7','task_id':task_id,'conversation_id':state['conversation_id'],
                'task_position':7,'conversation_position':7,'status':'complete',
                'user_prompt':PROMPT,'assistant_response':'Steering suggestion: test only\nTest answer',
                'steering_analysis':{'turn_id':'test-7','prior_turn_ids':[t['turn_id'] for t in state['turns']],
                                     'prediction':{'inference_status':'ok'}},
                'dsat_analysis':{'turn_id':'test-7','inference_status':'ok','dsat_score':0.1},
                'aggravation_analysis':{'aggravation':0.1},
                'recommendation_analysis':{'task_id':task_id,'position':7,'status':'ready'},
                'augmentation_analysis':{'status':'prepared','mode':'augmented','guidance_source':'contextual',
                                         'source_position':6,'task_position':7,'task_id':task_id,
                                         'instruction':'test only','recommendation_ids':['test-1']},
                'response_metadata':{'augmentation_acknowledged':True,'augmentation_requested':True,
                                     'augmentation_contract_status':'invited','finish_reason':'stop'}}
        asset = {'version':VERSION,'base_sha256':fingerprint(base),
                 'contextual_analysis':{'status':'ready','presentation':record},'turn':turn}
        self.assertIs(validate_advanced(base,asset),asset)
        for field,value in [('augmentation_acknowledged',False),('augmentation_contract_status','suppressed'),('finish_reason','length')]:
            invalid=deepcopy(asset); invalid['turn']['response_metadata'][field]=value
            with self.assertRaises(ValueError): validate_advanced(base,invalid)
        invalid=deepcopy(asset); invalid['base_sha256']='stale'
        with self.assertRaises(ValueError): validate_advanced(base,invalid)

    def test_advanced_response_highlights_only_captured_invitation(self):
        st = MagicMock(); provenance = MagicMock()
        turn = {'assistant_response': 'Steering suggestion: Provide the KPIs.\n\n# Answer\nUse a pilot.',
                'response_metadata': {'augmentation_acknowledged': True, 'augmentation_contract_status': 'invited'}}
        original = deepcopy(turn)
        render_demo_response(st, turn, ('guided_response', 'focus'), provenance)
        self.assertEqual([c.kwargs for c in st.container.call_args_list],
                         [{'key':'focus','gap':'xsmall'}, {'key':'demo_guided_answer','gap':'xsmall'}])
        self.assertEqual([c.args[0] for c in st.markdown.call_args_list],
                         ['Steering suggestion: Provide the KPIs.', '# Answer\nUse a pilot.'])
        provenance.assert_called_once_with(turn)
        self.assertEqual(turn, original)

    def test_ordinary_response_is_unchanged(self):
        st = MagicMock(); provenance = MagicMock()
        turn = {'assistant_response': '# Answer\nUse a pilot.'}
        render_demo_response(st, turn, None, provenance)
        st.markdown.assert_called_once_with(turn['assistant_response'])
        st.container.assert_not_called()
        provenance.assert_called_once_with(turn)

    def test_closing_lesson_anchors_chat_actions_without_resetting_demo(self):
        st = MagicMock(); s = {}; transition(s, 'start', advanced=True)
        st.columns.return_value = (MagicMock(), MagicMock())
        advance_to(s, section='chat_actions')
        target = select_destination(s, 'demo', mobile=True)
        self.assertEqual(target[0], 'chat_actions')
        before = deepcopy(s)
        render_demo_chat_actions(st, target)
        st.container.assert_called_once_with(key=target[1], gap='xsmall')
        self.assertEqual([c.args[0] for c in st.button.call_args_list], ['New Chat', 'Start New Task'])
        self.assertTrue(all(c.kwargs['disabled'] for c in st.button.call_args_list))
        self.assertEqual(before, s)
        self.assertTrue(advance(s))
        self.assertTrue(s[SPOTLIGHT_KEY]['completed'])

    def test_response_lesson_disables_only_demo_transcript_autoscroll(self):
        class St:
            def container(self, *, height, border, autoscroll=None):
                return (height, border, autoscroll)
        for mobile in (False, True):
            st = St()
            self.assertEqual(demo_transcript(st, mobile=mobile, position=7, target=('guided_response', 'focus')),
                             (360 if mobile else 650, True, False))
            self.assertEqual(demo_transcript(st, mobile=mobile, position=6, target=('composer', 'focus')),
                             (360 if mobile else 650, True, None))
        class OldSt:
            def container(self, *, height, border):
                return height, border
        self.assertEqual(demo_transcript(OldSt(), mobile=False, position=7, target=('guided_response','focus')), (650,True))
