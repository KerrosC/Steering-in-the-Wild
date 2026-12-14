"""First-visit orientation and editable starter drafts (milestone 6.7.4).

This presentation module has no inference, conversation lifecycle, event
logging or provider-budget dependencies. A starter changes only the existing
chat-input widget value; the ordinary submission path remains authoritative.
"""

from .presentation import TACTIC_NAMES, TACTIC_DEFINITIONS


PROMPT_COMPOSER_KEY = "prompt_composer"

# These deliberately broad examples let visitors discover how the Companion
# guides a natural conversation instead of prescribing an optimized prompt.
# Keep button labels short; the complete prompt appears in the editable composer.
STARTER_PROMPTS = (
    ("Go-to-market strategy", "Help me develop a go-to-market strategy for a new product."),
    ("Customer churn analysis", "I work on a subscription software product, and our customer churn has increased over the last quarter. My goal is to identify which customers are at risk of leaving and why. Design an analysis using billing, product usage and support-ticket data. Include a step-by-step methodology and explain how to validate the findings."),
    ("AI in the workplace", "Help me evaluate generative AI for a mid-sized professional services firm. My goal is to improve productivity while protecting confidential client information. Our team mainly writes reports, analyzes documents and prepares presentations. Compare possible applications and propose a 30-day pilot with measurable success criteria."),
    ("Software launch plan", "Help me develop a project plan for launching a new software application."),
)


def render_welcome(st):
    """Render live-chat onboarding before the composer is instantiated.

    Call only for a visible, empty live conversation. Streamlit's chat_input
    supports setting its widget state before rendering: the populated text is
    editable and is not returned as a submission until the visitor sends it.
    """
    st.markdown("### Explore how you work with AI")
    st.markdown(
        "Most AI chatbots focus on answering questions. This Companion also "
        "helps you understand how your prompts shape the conversation."
    )
    st.markdown(
        "**As you chat, your Companion will:**\n\n"
        "- **Identify steering tactics:** how you express goals, add context "
        "and guide the AI.\n"
        "- **Reveal patterns:** how your steering behavior and estimated "
        "dissatisfaction change over time.\n"
        "- **Suggest what to say next:** research-informed guidance for "
        "your next prompt."
    )
    st.markdown("**Try a professional task**")
    st.caption(
        "Type your own prompt below, or choose a starter to fill the message "
        "box. Edit it as you like, then send it when ready."
    )
    grid = st.grid(2, min_column_width=240, gap="xsmall")
    for i, (topic, text) in enumerate(STARTER_PROMPTS):
        with grid.cell():
            if st.button(
                topic,
                help=text,
                key=f"welcome_starter_{i}",
                width="stretch",
            ):
                # Set the draft before chat_input is rendered. Do not return
                # it to the caller or route it into the submission pipeline.
                st.session_state[PROMPT_COMPOSER_KEY] = text

    st.caption(
        "University of Michigan · Master of Applied Data Science capstone"
    )
    with st.expander("About the Research", expanded=False):
        st.markdown(
            "Conversational steering describes the ways people guide an AI "
            "through a task. Our project studies these behaviors and how they "
            "relate to signs of dissatisfaction in conversations."
        )
        st.markdown("**Eight steering tactics**")
        for tactic, name in TACTIC_NAMES.items():
            st.markdown(f"- **{name}:** {TACTIC_DEFINITIONS[tactic]}")
        st.markdown(
            "**How guidance works.** General Guidance uses patterns from "
            "historical research conversations to suggest a next step. "
            "Tailored Guidance adapts suggestions to your conversation and "
            "may offer AI-generated alternatives."
        )
        st.markdown(
            "**Limitations.** This is a research-informed proof of concept, "
            "not a validated measure of your abilities or emotions. "
            "Tactics and dissatisfaction are model estimates and can be "
            "incorrect. Historical associations do not establish that a "
            "particular tactic will improve your results."
        )
