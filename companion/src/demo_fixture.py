"""6.7.5: versioned, offline demonstration data and prefix validation.

Build with `python -m companion.src.demo_fixture` from the repository root.
Only that command runs the frozen models. The public app reads JSON and
never builds a fixture or calls a hosted provider. All dialogue is authored
for this demonstration, not taken from a research participant.
"""

import json
from copy import deepcopy
from math import isfinite, isclose
from pathlib import Path

from .aggravation import aggravation_for_turn
from .steering_profile import profile_for_turn

VERSION = "b2b-gtm-1.1.0"
FIXTURE_PATH = Path(__file__).resolve().parents[1] / "assets" / "demo" / "b2b_gtm.json"
# Selected GTM-11 from the 12-candidate offline discovery exercise.
# Preserve exact dialogue and stable task identity for prediction parity.
EXCHANGES = (
    (
        "Help me develop a go-to-market strategy for a new B2B software product. My "
        "goal is to generate our first qualified sales opportunities.",
        "Start with a target customer profile, positioning and acquisition channels. "
        "Then translate those into a launch plan with a budget, milestones and "
        "measurable sales goals.",
    ),
    (
        "A bit of context that may help: our small SaaS team sells workflow software "
        "to operations leaders at mid-sized businesses. We are starting from scratch "
        "with two marketers and one salesperson. Our budget cannot exceed $50,000.",
        "Given your team size and $50,000 budget, prioritize a narrow audience and a "
        "manageable set of channels. LinkedIn outreach, referral partnerships and a "
        "self-service product trial are possible routes. Start by comparing their fit"
        " with your buyer and the work each would require.",
    ),
    (
        "What other approaches could we take instead of a conventional sales-led "
        "launch? Explore LinkedIn, referral partnerships and product-led growth, and "
        "elaborate on the pros and cons of each.",
        "LinkedIn, partnerships and product-led growth can all help you reach "
        "potential customers. Use a mix of social media, content and email, test "
        "different messages, and track engagement. Aim for 200 qualified leads and 20"
        " customers. Adjust your strategy as results come in.",
    ),
    (
        "No, this is not what I asked for. You ignored our budget and the trade-offs "
        "I asked you to explain. This answer is too generic to use. Redo it as a "
        "concrete 90-day plan focused on LinkedIn and partnerships, with a budget "
        "breakdown and weekly milestones.",
        "You are right: the earlier answer did not turn your constraints into an "
        "actionable plan. Focus on LinkedIn and referral partners.\n\n**Budget:** "
        "$20,000 LinkedIn campaigns, $15,000 partner programs, $10,000 landing pages "
        "and content, $5,000 measurement and contingency.\n\n**Weeks 1–4:** Define the "
        "buyer list, build a landing page, pilot outreach and recruit three potential"
        " partners.\n\n**Weeks 5–8:** Run controlled campaigns, test two messages and "
        "host a joint webinar. Review qualified leads weekly.\n\n**Weeks 9–13:** Shift "
        "spending toward the best-performing route, expand partner referrals and "
        "review pipeline conversion.\n\nUse 200 qualified leads and 20 customers as "
        "illustrative planning targets, not forecasts. That implies a $250 cost per "
        "lead and a 10% lead-to-customer conversion rate.",
    ),
    (
        "Thanks, this is more useful. Can you verify the calculations behind the 200 "
        "leads and 20 customers? Show your assumptions, check the math and "
        "distinguish evidence from unsupported estimates.",
        "The arithmetic is consistent: $50,000 / 200 = $250 per qualified lead; 20 / "
        "200 = 10% conversion; $50,000 / 20 = $2,500 per customer. These are "
        "budget-based scenarios, not externally verified benchmarks. At 5% "
        "conversion, 200 leads would produce 10 customers at $5,000 each. Validate "
        "lead definitions, channel costs and conversion rates through a pilot before "
        "committing the full budget.",
    ),
    (
        "Thanks, that resolves my concern. Let us break the remaining work into "
        "steps. Start with the measurement plan, pause for my feedback, and then we "
        "will tackle the campaign plan together.",
        "Agreed. We will start with the pilot measurement plan and review it before "
        "moving to the campaign plan. Define a qualified lead, track spend and leads "
        "by channel, measure lead-to-opportunity conversion, and set a weekly review "
        "checkpoint. Use pilot results to revise the budget assumptions. I will pause"
        " here for your feedback.",
    ),
)


def _probability(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and isfinite(value) and 0 <= value <= 1)


def validate_fixture(fixture):
    """Fail closed for missing, stale or inconsistent captured results."""
    if fixture.get("version") != VERSION:
        raise ValueError("Unsupported demonstration fixture version.")
    state = fixture["state"]
    if (state.get("data_origin") != "demo" or state.get("task_number") != 1
            or len(state["turns"]) != len(EXCHANGES)):
        raise ValueError("Invalid demonstration conversation.")
    seen = set()
    for position, (turn, exchange) in enumerate(zip(state["turns"], EXCHANGES), 1):
        turn_id = turn["turn_id"]
        if (turn_id in seen or turn["task_id"] != state["task_id"]
                or turn["conversation_id"] != state["conversation_id"]
                or turn["task_position"] != position
                or turn["conversation_position"] != position
                or turn["status"] != "complete"
                or (turn["user_prompt"], turn["assistant_response"]) != exchange
                or turn["response_metadata"] != {}):
            raise ValueError(f"Invalid demonstration exchange {position}.")
        prior_ids = seen.copy()
        seen.add(turn_id)
        steering = turn["steering_analysis"]
        dsat = turn["dsat_analysis"]
        aggravation = turn["aggravation_analysis"]
        recommendation = turn["recommendation_analysis"]
        if (set(steering["prior_turn_ids"]) != prior_ids
                or steering["turn_id"] != turn_id
                or dsat["turn_id"] != turn_id
                or steering["prediction"]["inference_status"] != "ok"
                or dsat["inference_status"] != "ok"
                or not _probability(dsat["dsat_score"])
                or not _probability(aggravation["aggravation"])
                or recommendation["status"] != "ready"
                or recommendation["position"] != position
                or recommendation["task_id"] != state["task_id"]
                or recommendation["selected_ids"] != [
                    message["recommendation_id"] for message in recommendation["messages"]
                ]):
            raise ValueError(f"Missing analytical results at exchange {position}.")
        expected = aggravation_for_turn(state, turn_id)
        if not isclose(aggravation["aggravation"], expected["aggravation"], abs_tol=1e-12):
            raise ValueError(f"Invalid trailing dissatisfaction at exchange {position}.")
        profile = profile_for_turn(state, turn_id)
        if profile["n_available_turns"] != position:
            raise ValueError("Incomplete steering observations.")
        if any(key in turn for key in ("contextual_analysis", "augmentation_analysis")):
            raise ValueError("Unexpected hosted guidance in demonstration.")
    return fixture


def load_fixture(path=FIXTURE_PATH):
    """Read only; never generate predictions on demand."""
    return validate_fixture(json.loads(Path(path).read_text(encoding="utf-8")))


def demo_prefix(fixture, position):
    """A disposable copy with only exchanges available at this step."""
    if type(position) is not int or not 1 <= position <= len(EXCHANGES):
        raise ValueError("Invalid demonstration position.")
    state = fixture["state"]
    prefix = deepcopy({key: value for key, value in state.items() if key != "turns"})
    prefix["turns"] = deepcopy(state["turns"][:position])
    return prefix


def build_fixture():
    """Execute the real frozen pipeline offline, in prediction-time order."""
    # Local imports keep runtime fixture loading independent of model loading.
    from .aggravation import verify_specification
    from .benchmark_service import BenchmarkService, PRIMARY_REFERENCE
    from .conversation_state import create_conversation, submit_prompt, complete_turn, utc_now
    from .dsat_service import DSATService
    from .steering_service import SteeringService
    from .recommendation_service import synchronize_recommendations, record_display
    from .research_export import _json_value

    verify_specification()
    steering = SteeringService()
    dsat = DSATService()
    benchmark = BenchmarkService()
    state = create_conversation("demo-b2b-gtm-v1")
    # Stable task seed makes historical selection reproducible. These IDs
    # never enter the live workspace or its research exports.
    state.update(data_origin="demo", conversation_id="demo-b2b-gtm-conversation-v1",
                 task_id="demo-b2b-gtm-task-v1")
    opening = synchronize_recommendations(state)
    record_display(opening, opening["selected_ids"])
    for position, (prompt, response) in enumerate(EXCHANGES, 1):
        turn = submit_prompt(state, prompt)
        turn["turn_id"] = f"demo-b2b-gtm-turn-{position}"
        turn["data_origin"] = "demo"
        turn["steering_analysis"] = steering.analyze_turn(state, turn["turn_id"])
        turn["dsat_analysis"] = dsat.analyze_turn(state, turn["turn_id"])
        for key in ("steering_analysis", "dsat_analysis"):
            turn[key]["captured_at"] = utc_now()
        turn["aggravation_analysis"] = aggravation_for_turn(state, turn["turn_id"])
        turn["aggravation_analysis"].update(measurement_status="ok", captured_at=utc_now())
        complete_turn(turn, response, {})
        # No real assistant response timing exists for authored dialogue.
        # The frozen pipeline handles unavailable historical timing.
        turn["assistant_completed_at"] = None
        turn["user_submitted_at"] = None
        record = synchronize_recommendations(state)
        if record is None or record["status"] != "ready":
            raise RuntimeError(f"No usable historical guidance at prompt {position}.")
        # Model the exposure policy explicitly: all selected messages shown.
        # This is simulated exposure, never a live user exposure event.
        record_display(record, record["selected_ids"])
        profile = profile_for_turn(state, turn["turn_id"])
        rows = benchmark.compare_profile(profile, PRIMARY_REFERENCE)
        if len(rows) != 8:
            raise RuntimeError(f"Incomplete historical comparisons at prompt {position}.")
        # Preserve missing or ineligible reference statistics.
    state["demo_exposure_policy"] = "simulated_all_selected_messages_presented"
    return validate_fixture(_json_value({"version": VERSION, "state": state}))


def main():
    fixture = build_fixture()
    # Write only after all analytical checks and JSON normalization succeed.
    payload = json.dumps(fixture, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = FIXTURE_PATH.with_suffix(".tmp")
    temp.write_text(payload, encoding="utf-8")
    temp.replace(FIXTURE_PATH)
    print(f"Validated demonstration fixture: {FIXTURE_PATH}")
    for turn in fixture["state"]["turns"]:
        prediction = turn["steering_analysis"]["prediction"]
        print(f"Prompt {turn['task_position']}: {', '.join(prediction['tactics']) or 'No steering'} | "
              f"DSAT {turn['dsat_analysis']['dsat_score']:.3f} | "
              f"Recent {turn['aggravation_analysis']['aggravation']:.3f} | "
              f"Guidance {', '.join(turn['recommendation_analysis']['selected_ids'])}")


if __name__ == "__main__":
    main()
