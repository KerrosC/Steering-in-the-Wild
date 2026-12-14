"""Optional, presentation-only onboarding. No analytical or provider calls."""
from dataclasses import dataclass

from .presentation import COMPANION_VIEW_LABELS

DEMO_HINTS_HIDDEN = "demo_tour_hidden"
LIVE_HINTS_HIDDEN = "live_tour_hidden"


@dataclass(frozen=True)
class Hint:
    title: str
    text: str
    view: str = "Overview"
    section: str = "tactics"


DEMO_HINTS = (
    Hint("1 / 6 · Recognize steering tactics",
         "Look at Goals and Requirements. The model can identify multiple ways "
         "of guiding the AI in one prompt."),
    Hint("2 / 6 · Develop the next prompt",
         "The guidance draws on historical conversation patterns. Notice the "
         "suggestion to explore alternatives and ask for more detail. The next "
         "example prompt illustrates that behavior.", section="guidance"),
    Hint("3 / 6 · See steering change over time",
         "This prompt has three detected tactics: Clarification, Revision and "
         "Exploration. Open Steering Over Time to see how the detected tactics "
         "have changed across the first three prompts.", "Steering Trajectory"),
    Hint("4 / 6 · Recognize dissatisfaction",
         "The user criticizes the previous answer. Estimated Dissatisfaction "
         "rises to 0.751; open Dissatisfaction Over Time to see the spike.",
         "Outcome Trajectory", "outcomes"),
    Hint("5 / 6 · Understand recent dissatisfaction",
         "The latest estimate falls to 0.094, but Recent Dissatisfaction rises "
         "to 0.422 because it averages the last two prompts. The rolling measure "
         "can lag behind the latest prompt.", "Outcome Trajectory", "outcomes"),
    Hint("6 / 6 · Explore the steering profile",
         "All eight tactics have been detected across the six prompts. Compare "
         "their frequencies with historical research conversations in Your "
         "Steering Profile.",
         "Steering Profile"),
)

LIVE_HINTS = (
    Hint("Explore your first prompt",
         "The Companion estimates how you guided the AI and offers suggestions "
         "for what to say next."),
    Hint("Explore changes over time",
         "Your steering profile is developing. Open Steering Over Time to see "
         "how the detected tactics change across your task.", "Steering Trajectory"),
    Hint("Choose how you receive guidance",
         "In the chat controls, General Guidance uses research patterns and "
         "Tailored Guidance adapts to your conversation. Companion + Chat can "
         "include relevant suggestions in the AI response. You choose the mode.",
         section="guidance"),
)


def demo_hint(position):
    return DEMO_HINTS[position - 1] if 1 <= position <= len(DEMO_HINTS) else None


def live_hint(state):
    # Session onboarding, not a per-task tutorial. Never interrupt generation.
    turns = state.get("turns", [])
    if not 1 <= len(turns) <= len(LIVE_HINTS):
        return None
    if any(turn.get("status") != "complete" for turn in turns):
        return None
    return LIVE_HINTS[len(turns) - 1]


def _set_value(session, key, value):
    session[key] = value


def tour_control(st, hidden_key, *, widget_key):
    """Keep the preference separate from transient widget state."""
    hidden = bool(st.session_state.get(hidden_key, False))
    st.button("Show hints" if hidden else "Hide hints", key=widget_key,
              on_click=_set_value, args=(st.session_state, hidden_key, not hidden),
              width="content")
    return not hidden


def render_hint(st, hint, *, navigation_key=None, selected_view=None, mobile_chat=False):
    if hint is None:
        return
    text = f"**{hint.title}**\n\n{hint.text}"
    if mobile_chat:
        text += " Open the Companion tab to explore the analytical views."
    st.info(text, icon=":material/info:")
    if navigation_key and selected_view != hint.view:
        st.button(f"Open {COMPANION_VIEW_LABELS[hint.view]}",
                  key=f"{navigation_key}_tour_jump",
                  on_click=_set_value, args=(st.session_state, navigation_key, hint.view),
                  width="stretch")
