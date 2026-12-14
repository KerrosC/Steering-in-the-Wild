"""
User-facing terminology for the Conversational Steering Companion.

Presentation labels remain independent of internal research
identifiers, analytical measurements and provenance records.
"""

RECOMMENDATION_LABELS = {
    "historical": "General Guidance",
    "contextual": "Tailored Guidance",
}

RECOMMENDATION_HELP = (
    "General Guidance: broadly applicable, research-informed "
    "suggestions selected based on how you communicate with AI.\n\n"
    "Tailored Guidance: suggestions adapted to the specific "
    "content and circumstances of your conversation."
)

GUIDANCE_LABELS = {
    "advisory": "Companion Only",
    "augmented": "Companion + Chat",
}

GUIDANCE_HELP = (
    "Companion Only: view steering suggestions separately "
    "in the Companion panel.\n\n"
    "Companion + Chat: also receive relevant suggestions "
    "for your next prompt directly in the AI's responses."
)

COMPANION_VIEW_LABELS = {
    "Overview": "Overview",
    "Steering Profile": "Your Steering Profile",
    "Steering Trajectory": "Steering Over Time",
    "Outcome Trajectory": "Dissatisfaction Over Time",
    "QA Diagnostics": "QA Diagnostics",
}

OUTCOME_LABELS = {
    "DSAT": "Estimated Dissatisfaction",
    "Aggravation": "Recent Dissatisfaction",
}

TACTIC_NAMES = {
    "goal_specification":
        "Goal Specification",

    "context_provision":
        "Context Provision",

    "requirements_constraints":
        "Requirements & Constraints",

    "clarification_elaboration":
        "Clarification & Elaboration",

    "correction_revision":
        "Correction & Revision",

    "approach_exploration_brainstorming":
        "Approach Exploration & Brainstorming",

    "verification_challenge":
        "Verification & Challenge",

    "collaborative_task_management":
        "Collaborative Task Management",
}

# Compact labels for charts; full research names remain in tooltips.
TACTIC_SHORT_NAMES = {
    "goal_specification": "Goals",
    "context_provision": "Context",
    "requirements_constraints": "Requirements",
    "clarification_elaboration": "Clarification",
    "correction_revision": "Revision",
    "approach_exploration_brainstorming": "Exploration",
    "verification_challenge": "Verification",
    "collaborative_task_management": "Task management",
}

TACTIC_DEFINITIONS = {
    "goal_specification": "State what you want to achieve.",
    "context_provision": "Provide relevant background or circumstances.",
    "requirements_constraints": "Specify requirements, limits or output format.",
    "clarification_elaboration": "Ask for clarification or additional detail.",
    "correction_revision": "Correct or request changes to an earlier answer.",
    "approach_exploration_brainstorming": "Explore alternative ideas or approaches.",
    "verification_challenge": "Check or challenge claims and results.",
    "collaborative_task_management": "Coordinate steps and manage work with the AI.",
}
