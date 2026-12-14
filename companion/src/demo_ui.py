"""An isolated, interactive example using the actual Companion components.

The visitor sends a prepared prompt; only the corresponding captured exchange
is revealed. Never call a hosted provider or execute live submission logic.
"""
from uuid import uuid4
from inspect import signature
from .demo_fixture import load_fixture
from .demo_advanced import load_advanced, observed_state
from .augmentation_response import parse_steering_header
from .welcome_ui import PROMPT_COMPOSER_KEY
from .spotlight_ui import (
    POSITION_KEY, SPOTLIGHT_KEY, STYLE_KEY, MODE_KEY, NOTICE_KEY, load_assets,
    transition, select_destination, render_spotlight, anchor_context,
    current_step, steps_for, prepared_prompt, native_anchor, trace_tour, is_gate, next_label, step_description,
    reconcile_native_controls, guided_render_settings, can_send_prepared,
)

ACTIVE_KEY = "public_demo_active"
DRAFT_KEY = "public_demo_saved_draft"
MANUAL_KEY = "demo_manual_composer_token"
VIEW_KEY = "demo_view_identity"
CONTROLS_KEY = "demo_controls_walkthrough"


def enter_demo(st, *, controls=False):
    draft = st.session_state.get(PROMPT_COMPOSER_KEY)
    if isinstance(draft, str) and draft:
        st.session_state[DRAFT_KEY] = draft
    st.session_state[ACTIVE_KEY] = True
    st.session_state[CONTROLS_KEY] = bool(controls)
    st.session_state[POSITION_KEY] = 6 if controls else 0
    st.session_state.pop(SPOTLIGHT_KEY, None)
    for key in (STYLE_KEY, MODE_KEY, NOTICE_KEY, MANUAL_KEY, "demo_workspace_tab"):
        st.session_state.pop(key, None)
    st.rerun()


def exit_demo(st):
    session = st.session_state
    view = session.pop(VIEW_KEY, None)
    if view:
        session.pop(view, None)
    for key in (ACTIVE_KEY, POSITION_KEY, SPOTLIGHT_KEY, "demo_workspace_tab",
                STYLE_KEY, MODE_KEY, NOTICE_KEY, MANUAL_KEY, CONTROLS_KEY):
        session.pop(key, None)
    # Component and transient composer widget state are managed by Streamlit.
    draft = session.pop(DRAFT_KEY, None)
    if draft is not None:
        session[PROMPT_COMPOSER_KEY] = draft
    st.rerun()


def manual_submit(session, prompt, *, advanced=False, overview=False):
    """Replay without spotlights still requires the exact prepared prompt."""
    position = session.get(POSITION_KEY, 0)
    if (position < 0 or position >= (7 if advanced else 6)
            or (position == 6 and not (overview and session.get(STYLE_KEY) == 'contextual'
                                       and session.get(MODE_KEY) == 'augmented'))
            or prompt != prepared_prompt(position)):
        session[NOTICE_KEY] = 'Send the prepared example prompt to see its captured response.'
        session[MANUAL_KEY] = uuid4().hex
        return False
    session[POSITION_KEY] = position + 1
    session[MANUAL_KEY] = uuid4().hex
    session.pop(NOTICE_KEY, None)
    return True


def render_demo_chat_actions(st, target):
    """Show the real control labels, without resetting the isolated example."""
    with anchor_context(st, target, 'chat_actions'):
        left, right = st.columns(2)
        with left:
            st.button('New Chat', key='demo_new_chat', disabled=True, width='stretch',
                      help='Start a fresh conversation and reset its steering analysis. Available in your own chat.')
        with right:
            st.button('Start New Task', key='demo_new_task', disabled=True, width='stretch',
                      help='Begin a new task while keeping the conversation. Available in your own chat.')


def render_demo_response(st, turn, target, render_augmentation):
    """Anchor only the genuine captured invitation, not the entire long answer."""
    text = turn['assistant_response']
    metadata = turn.get('response_metadata') or {}
    header, separator, answer = text.lstrip().partition('\n')
    invited = (metadata.get('augmentation_contract_status') == 'invited'
               and metadata.get('augmentation_acknowledged')
               and separator and parse_steering_header(header)[0] == 'invited')
    if invited:
        with anchor_context(st, target, 'guided_response'):
            st.markdown(header)
        # Make the request provenance accessible beside the guidance itself.
        render_augmentation(turn)
        if target and target[0] == 'guided_response':
            # This final body is also the browser's response-ready anchor.
            with st.container(key='demo_guided_answer', gap='xsmall'):
                st.markdown(answer.lstrip('\r\n'))
        else:
            st.markdown(answer.lstrip('\r\n'))
    else:
        with anchor_context(st, target, 'guided_response'):
            st.markdown(text)
        render_augmentation(turn)


def demo_transcript(st, *, mobile, position, target):
    options = {'height': ('content' if not position else 360) if mobile else 650, 'border': True}
    # Streamlit normally scrolls a fixed-height chat container to its end
    # as new messages arrive. The guidance lesson needs sole scroll ownership.
    if target and target[0] == 'guided_response' and 'autoscroll' in signature(st.container).parameters:
        options['autoscroll'] = False
    return st.container(**options)


def render_demo(st, layout_mode):
    from .steering_ui import render_steering_companion
    from .recommendation_ui import render_mobile_guidance
    from .augmentation_ui import (render_response_augmentation,
        render_recommendation_intelligence, render_steering_mode)
    from .contextual_service import captured_active_record

    try:
        fixture = load_fixture()
    except (OSError, ValueError, KeyError, TypeError):
        st.info('The demonstration is currently unavailable. Exit to start your own chat.')
        if st.button('Exit demo · Start your own chat', key='demo_exit'):
            exit_demo(st)
        return
    session = st.session_state
    controls_walkthrough = bool(session.get(CONTROLS_KEY))
    advanced = load_advanced(fixture) if controls_walkthrough else None
    if controls_walkthrough and not advanced:
        st.subheader('Explore the Chat Controls')
        st.info('The captured chat controls example is currently unavailable. You can still explore the Companion or start your own chat.')
        if st.button('Exit demo · Start your own chat', key='demo_exit'):
            exit_demo(st)
        return
    assets = load_assets()
    if SPOTLIGHT_KEY not in session:
        if assets:
            transition(session, 'start', advanced=bool(advanced))
        else:
            session[SPOTLIGHT_KEY] = {'active': False, 'status': '', 'advanced': controls_walkthrough}
    if session[SPOTLIGHT_KEY]['active'] and not assets:
        transition(session, 'error')
    if session[SPOTLIGHT_KEY].get('advanced') and not advanced:
        # A changed/missing advanced asset must never reveal stale results.
        session.pop(SPOTLIGHT_KEY, None)
        session[POSITION_KEY] = 6 if controls_walkthrough else 0
        st.rerun()
        return
    # The native widget's value is available before this render starts.
    # Finish its gate before taking the snapshot used by all UI sections.
    trace_tour(session, 'render begin')
    reconcile_native_controls(session, fixture['state']['conversation_id'])
    tour = session[SPOTLIGHT_KEY]
    active = tour['active']
    position = session.get(POSITION_KEY, 0)
    total = 7 if advanced else 6
    step = current_step(tour['step'], steps_for(session)) if active else None
    state = observed_state(fixture, position, advanced)
    mobile = layout_mode == 'Mobile'
    navigation_key = f"companion_view_{state['conversation_id']}"
    session[VIEW_KEY] = navigation_key
    session.setdefault(navigation_key, "Overview")
    target = select_destination(session, state['conversation_id'], mobile=mobile) if active else None
    session.setdefault(STYLE_KEY, 'historical')
    session.setdefault(MODE_KEY, 'advisory')
    if not advanced or position < 6:
        session[STYLE_KEY] = 'historical'
        session[MODE_KEY] = 'advisory'

    # Capture the effective settings BEFORE widget registration, just as for
    # a confirmed analytical view. A transient default must not hide the composer.
    intelligence, mode = guided_render_settings(session)
    effective_view = step.view if active and not step.required_view else session.get(navigation_key)

    st.subheader('Explore the Chat Controls' if controls_walkthrough else 'Explore the Steering Companion')
    if controls_walkthrough:
        st.caption('Start with a six-exchange B2B software conversation already completed. Change guidance settings and send one prepared follow-up to see a captured AI response. No live AI requests are used.')
    else:
        st.caption('Send six prepared messages to explore steering tactics, research-informed guidance and conversational patterns. This example uses captured responses and no live AI requests.')
    if st.button('Exit demo · Start your own chat', key='demo_exit', width='stretch'):
        exit_demo(st)
        return
    if controls_walkthrough:
        st.caption(f'{position - 6} of 1 follow-up prompts sent · 6 earlier exchanges preloaded')
        st.progress((position - 6) / 1)
    else:
        st.caption(f'{position} of {total} prompts sent')
        st.progress(position / total)
    if active:
        if tour.get('visual_failed'):
            st.info(f"**{step.title}**\n\n{step_description(step, mobile=mobile)}")
            if tour['step'] > 1 and st.button('Previous lesson', key='demo_native_previous'):
                transition(session, 'previous')
                st.rerun()
                return
            if not is_gate(step) and st.button(next_label(tour['step'], steps_for(session)), key='demo_native_next'):
                transition(session, 'next', token=tour['token'])
                st.rerun()
                return
        if not tour.get('visual_failed'):
            with st.expander(f"Tour controls · Step {tour['step']} of {len(steps_for(session))}",
                             expanded=step.section in ('profile', 'trajectory', 'outcomes', 'outcome_chart')):
                st.caption(f"Step {tour['step']} of {len(steps_for(session))} · {step.title}")
                st.write(step_description(step, mobile=mobile))
                if tour['step'] > 1 and st.button('Previous lesson', key='demo_recovery_previous'):
                    transition(session, 'previous')
                    st.rerun()
                    return
                if not is_gate(step) and st.button(next_label(tour['step'], steps_for(session)), key='demo_recovery_next'):
                    transition(session, 'next', token=tour['token'])
                    st.rerun()
                    return
        if st.button('End guided tour', key='demo_stop_tour', width='content'):
            transition(session, 'skip')
            st.rerun()
            return
    else:
        controls = st.columns(2)
        with controls[0]:
            if assets and tour.get('paused') and st.button('Resume guided tour', key='demo_resume_tour', width='stretch'):
                transition(session, 'resume')
                st.rerun()
                return
            if assets and st.button('Replay guided tour', key='demo_start_tour', width='stretch'):
                transition(session, 'start', advanced=bool(advanced))
                st.rerun()
                return
        with controls[1]:
            if st.button('Restart example', key='demo_replay', width='stretch'):
                session[POSITION_KEY] = 6 if controls_walkthrough else 0
                session[STYLE_KEY] = 'historical'
                session[MODE_KEY] = 'advisory'
                session[navigation_key] = 'Overview'
                session[MANUAL_KEY] = uuid4().hex
                session.pop(NOTICE_KEY, None)
                st.rerun()
                return
        if tour.get('status'):
            st.caption(tour['status'])

    # Reuse the actual mode selectors with stable registration across advanced
    # lessons. Confirmed settings are owned by the lesson, not widget defaults.
    def settings():
        c1, c2 = st.columns(2)
        for col, section, key, action, renderer in (
            (c1, 'recommendation_style', STYLE_KEY, 'style', render_recommendation_intelligence),
            (c2, 'guidance_mode', MODE_KEY, 'mode', render_steering_mode),
        ):
            with col, native_anchor(st, section):
                gate = active and step.action == action
                selected = renderer(key=key, disabled=(not advanced or position < 6
                                            or (not active and position == 7)))
                trace_tour(session, 'native setting rendered', action=action, selected=selected,
                           effective=intelligence if action == 'style' else mode, gate=gate)
    if mobile:
        if controls_walkthrough:
            render_demo_chat_actions(st, target)
        with st.expander('Chat settings', expanded=bool(target and target[0] in ('recommendation_style', 'guidance_mode'))):
            settings()
    elif controls_walkthrough:
        actions, selectors = st.columns(2)
        with actions:
            render_demo_chat_actions(st, target)
        with selectors:
            settings()
    else:
        settings()
    if not active:
        # Manual exploration uses the actual widget selections.
        intelligence, mode = session[STYLE_KEY], session[MODE_KEY]
    record = captured_active_record(state, intelligence)
    trace_tour(session, 'effective guidance', intelligence=intelligence, mode=mode,
               source=(record or {}).get('guidance_source'), messages=len((record or {}).get('messages', [])))
    if controls_walkthrough and position == 6 and intelligence == 'contextual':
        comparing = bool(target and target[0] == 'guidance_comparison')
        with anchor_context(st, target, 'guidance_comparison'):
            with st.expander('Compare General and Tailored Guidance', expanded=comparing):
                st.caption('Both sets were captured for this same conversation. Tailored Guidance can personalize, reprioritize or replace research-based suggestions.')
                general = captured_active_record(state, 'historical') or {}
                tailored = captured_active_record(state, 'contextual') or {}
                columns = (st.container(), st.container()) if mobile else st.columns(2)
                for column, title, comparison in zip(columns, ('General Guidance', 'Tailored Guidance'), (general, tailored)):
                    with column:
                        st.markdown('**' + title + '**')
                        if not comparison.get('messages'):
                            st.caption('No suggestion was captured.')
                        for message in comparison.get('messages', []):
                            st.markdown(message['message'])
                            if title == 'Tailored Guidance':
                                if message.get('source') == 'generated':
                                    st.caption('New conversation-specific suggestion')
                                elif message.get('source_candidate_id'):
                                    st.caption('Adapted from a research-based candidate')
                                if message.get('reason'):
                                    st.caption('Why this suggestion: ' + message['reason'])
    if mobile:
        chat, companion = st.tabs(['Conversation', 'Companion'], key='demo_workspace_tab', on_change='rerun')
    else:
        chat, companion = st.columns([3, 2])
    show_chat = not mobile or chat.open
    show_companion = not mobile or companion.open
    if show_chat:
        with chat:
            if not mobile:
                st.subheader('Conversation')
            with demo_transcript(st, mobile=mobile, position=position, target=target):
                def exchange(turn, focus=None):
                    with st.chat_message('user'):
                        st.caption(f"Task turn {turn['task_position']} · Conversation turn {turn['conversation_position']}")
                        st.markdown(turn['user_prompt'])
                    with st.chat_message('assistant'):
                        render_demo_response(st, turn, focus, render_response_augmentation)
                if position > 1:
                    with st.expander('Earlier exchanges', expanded=False):
                        for turn in state['turns'][:-1]:
                            exchange(turn)
                if position:
                    exchange(state['turns'][-1], target)
                else:
                    st.markdown('**Try your first prompt**')
                    st.caption('The message below is ready to send.')
            if mobile and position:
                render_mobile_guidance(captured_active_record(state, intelligence), state=state,
                                       intelligence=intelligence)
            can_send = can_send_prepared(session, position, total, intelligence=intelligence,
                                         mode=mode, view=effective_view)
            trace_tour(session, 'composer availability', can_send=can_send, view=effective_view)
            if can_send:
                token = tour['token'] if active else session.setdefault(MANUAL_KEY, uuid4().hex)
                key = 'demo_composer_' + token
                if key not in session:
                    session[key] = prepared_prompt(position)
                with anchor_context(st, target, 'composer'):
                    if session.get(NOTICE_KEY):
                        st.caption(session[NOTICE_KEY])
                    submitted = st.chat_input('What would you like to accomplish?', key=key)
                if submitted:
                    if active:
                        transition(session, 'submit', token=token, submitted=submitted)
                    else:
                        manual_submit(session, submitted, advanced=bool(advanced),
                                      overview=session.get(navigation_key) == 'Overview')
                    st.rerun()
                    return
            else:
                st.chat_input('What would you like to accomplish?', key='demo_inactive_composer', disabled=True)
                if not active and position == 6 and advanced:
                    st.caption('Select Overview, Tailored Guidance and Companion + Chat to send the final prepared prompt.')
    if show_companion:
        with companion:
            if not mobile:
                st.subheader('Steering Companion')
            with st.container(height='content' if mobile else 720, border=True, gap='xsmall'):
                render_steering_companion(state, qa_enabled=False, captured_only=True,
                                           intelligence=intelligence, spotlight_target=target)
    if target and not tour.get('visual_failed'):
        try:
            render_spotlight(st, target, assets, mobile=mobile)
        except Exception as exc:
            trace_tour(session, 'bridge exception', exception_type=type(exc).__name__)
            transition(session, 'error')
            st.rerun()
            return
    trace_tour(session, 'render complete', widget_view=session.get(navigation_key), lesson_view=step.view if step else None, section=target[0] if target else None)
    if position == total:
        st.caption('Explore the captured example or exit to start your own conversation.')
