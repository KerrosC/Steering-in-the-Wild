"""Session-scoped workspace selection, independent of conversation state.

The browser reports only a layout category on initial entry. No resize
listener is installed: changing the browser size must not trigger a rerun
while a response is streaming. Native responsive grids still reflow.
"""

MOBILE_MAX_WIDTH = 1023  # CSS pixels; includes narrow desktop windows.
LAYOUT_OPTIONS = ("Auto", "Desktop", "Mobile")
DETECTION_KEY = "initial_workspace_layout"


def resolve_workspace_layout(preference, detected, *, public_mode=False):
    """Public sessions use Auto; research sessions may override detection.

    Unknown detection safely falls back to Desktop in either mode.
    """
    if not public_mode and preference in ("Desktop", "Mobile"):
        return preference
    return "Mobile" if detected == "Mobile" else "Desktop"


def detect_initial_workspace(st, *, allow_probe=True):
    """Mount a one-shot local browser probe until a valid result is stored.

    Keep the result outside widget state so switching tabs or starting a new
    chat cannot reset it. Never probe an already active conversation.
    The component needs no network request or third-party package.
    """
    detected = st.session_state.get(DETECTION_KEY)
    if detected in ("Desktop", "Mobile"):
        return detected
    if not allow_probe:
        return None

    # Components v2 runs in the page, so matchMedia measures the browser,
    # not the width of a legacy component iframe. No persistent JS listener.
    probe = st.components.v2.component(
        "companion_initial_viewport",
        js=f"""
        export default function({{data, setStateValue}}) {{
            const layout = window.matchMedia('(max-width: {MOBILE_MAX_WIDTH}px)').matches
                ? 'Mobile' : 'Desktop';
            if (data.detected !== layout) setStateValue('layout', layout);
        }}
        """,
    )
    result = probe(
        key="companion_viewport_probe",
        data={"detected": None},
        default={"layout": None},
        on_layout_change=lambda: None,
        height=1,
    )
    detected = result.layout
    if detected in ("Desktop", "Mobile"):
        st.session_state[DETECTION_KEY] = detected
        return detected
    return None
