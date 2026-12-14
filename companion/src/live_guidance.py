"""Live recommendation actions and visibility policy; no new inference."""
from .conversation_state import current_task_turns
from .contextual_service import CONTEXTUAL, captured_active_record
from .public_access import MAX_PROMPT_BYTES, MAX_PROMPT_CHARS, MAX_CONVERSATION_TURNS
from .welcome_ui import PROMPT_COMPOSER_KEY
from .tour_ui import LIVE_HINTS_HIDDEN

ANALYTICAL_VIEWS = ("Overview", "Steering Profile", "Steering Trajectory", "Outcome Trajectory")


def initialize_public_defaults(session, *, public_mode):
    """The selectors already default to General Guidance and Companion Only.
    Keep optional inline hints hidden initially; preserve explicit preferences.
    """
    if public_mode:
        session.setdefault(LIVE_HINTS_HIDDEN, True)


def guidance_visible_for_submission(layout_mode, selected_view, *, show_chat):
    """All ordinary desktop views present guidance; QA does not.
    On mobile the active Conversation tab presents its own guidance.
    """
    return bool(show_chat and (layout_mode == "Mobile" or selected_view in ANALYTICAL_VIEWS))


def prompt_starter(message):
    """Turn exact contextual advice into an editable request, without inference.
    Keep the advice intact; ask for missing facts rather than inventing them.
    """
    advice = message.get("message")
    if not isinstance(advice, str) or not advice.strip():
        return None
    text = ("Help me apply this next step to our current task:\n\n"
            + advice.strip() + "\n\nAsk me for any information you need.")
    if len(text) > MAX_PROMPT_CHARS or len(text.encode("utf-8")) > MAX_PROMPT_BYTES:
        return None
    return text


def starter_identity(state, record, message, intelligence):
    """Identify an eligible, current contextual recommendation for a button."""
    if (not state or intelligence != CONTEXTUAL or not record
            or record.get("guidance_source") != CONTEXTUAL
            or record.get("status") != "ready" or not prompt_starter(message)):
        return None
    turns = current_task_turns(state)
    position = len(turns)
    rec_id = message.get("recommendation_id")
    if (not position or turns[-1].get("status") != "complete"
            or record.get("task_id") != state["task_id"]
            or record.get("position") != position
            or record.get("guidance_for_position") != position + 1
            or not rec_id or rec_id not in record.get("selected_ids", ())):
        return None
    return (state["conversation_id"], state["task_id"], position,
            record.get("engine_version"), rec_id)


def apply_prompt_starter(session, identity, mobile, public_mode):
    """Button callback: revalidate current state; fill only the editable composer.
    This never submits a prompt, reserves a provider call or changes research data.
    """
    state = session.get("conversation")
    if (not isinstance(identity, tuple) or len(identity) != 5
            or not state or session.get("public_demo_active")
            or session.get("synthetic_workspace") is not None
            or session.get("recommendation_intelligence") != CONTEXTUAL):
        return False
    if (not state.get("turns") or state["turns"][-1].get("status") != "complete"
            or (public_mode and len(state["turns"]) >= MAX_CONVERSATION_TURNS)):
        return False
    record = captured_active_record(state, CONTEXTUAL)
    if not record:
        return False
    for message in record.get("messages", ()):
        if (starter_identity(state, record, message, CONTEXTUAL) == identity
                and message.get("recommendation_id") in record.get("displayed_ids", ())):
            draft = prompt_starter(message)
            if draft is None:
                return False
            # Callback executes before native chat_input is registered on rerun.
            session[PROMPT_COMPOSER_KEY] = draft
            if mobile:
                session["mobile_workspace_tab"] = "Conversation"
            return True
    return False
