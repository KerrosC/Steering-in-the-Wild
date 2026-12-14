"""Build the optional seventh exchange once, never in public replay."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from .demo_fixture import FIXTURE_PATH, load_fixture, demo_prefix, _probability

PATH = FIXTURE_PATH.with_name('b2b_gtm_advanced.json')
PROMPT = 'Please turn that into a concise pilot measurement plan we can use next week.'
VERSION = 'gtm11-advanced-1'


def fingerprint(fixture):
    return hashlib.sha256(json.dumps(fixture, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode('utf-8')).hexdigest()


def validate_advanced(base, asset):
    if asset['version'] != VERSION or asset['base_sha256'] != fingerprint(base):
        raise ValueError('Advanced capture does not match the six-turn fixture.')
    sixth = asset['contextual_analysis']
    record = sixth['presentation']
    turn = asset['turn']
    snapshot = turn['augmentation_analysis']
    meta = turn['response_metadata']
    state = base['state']
    if (sixth['status'] != 'ready' or not record['messages']
            or record['guidance_source'] != 'contextual'
            or record['task_id'] != state['task_id'] or record['position'] != 6
            or record['guidance_for_position'] != 7 or record['status'] != 'ready'
            or record['selected_ids'] != [m['recommendation_id'] for m in record['messages']]
            or record['displayed_ids'] != record['selected_ids']
            or turn['user_prompt'] != PROMPT or not turn['assistant_response'].strip()
            or turn['status'] != 'complete' or turn['task_position'] != 7
            or turn['conversation_position'] != 7 or turn['task_id'] != state['task_id']
            or turn['conversation_id'] != state['conversation_id']
            or turn['turn_id'] in {t['turn_id'] for t in state['turns']}
            or turn['steering_analysis']['turn_id'] != turn['turn_id']
            or set(turn['steering_analysis']['prior_turn_ids']) != {t['turn_id'] for t in state['turns']}
            or turn['dsat_analysis']['turn_id'] != turn['turn_id']
            or turn['recommendation_analysis']['task_id'] != state['task_id']
            or turn['recommendation_analysis']['position'] != 7
            or turn['recommendation_analysis']['status'] != 'ready'
            or turn['steering_analysis']['prediction']['inference_status'] != 'ok'
            or turn['dsat_analysis']['inference_status'] != 'ok'
            or not _probability(turn['dsat_analysis']['dsat_score'])
            or not _probability(turn['aggravation_analysis']['aggravation'])
            or snapshot['status'] != 'prepared' or snapshot['mode'] != 'augmented'
            or snapshot['source_position'] != 6 or snapshot['task_position'] != 7
            or snapshot['task_id'] != state['task_id']
            or snapshot['guidance_source'] != 'contextual'
            or not snapshot['instruction'].strip()
            or set(snapshot['recommendation_ids']) != set(record['selected_ids'])
            or not meta['augmentation_acknowledged'] or not meta['augmentation_requested']
            or meta['augmentation_contract_status'] != 'invited' or meta['finish_reason'] != 'stop'
            or not turn['assistant_response'].lstrip().startswith('Steering suggestion:')):
        raise ValueError('Incomplete captured advanced guidance.')
    return asset


def load_advanced(base, path=PATH):
    try:
        return validate_advanced(base, json.loads(Path(path).read_text(encoding='utf-8')))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def observed_state(base, position, advanced=None):
    if type(position) is not int or not 0 <= position <= (7 if advanced else 6):
        raise ValueError('Invalid observed position.')
    state = demo_prefix(base, max(1, min(position, 6)))
    if position == 0:
        state['turns'] = []
    if position >= 6 and advanced:
        state['turns'][5]['contextual_analysis'] = deepcopy(advanced['contextual_analysis'])
    if position == 7:
        state['turns'].append(deepcopy(advanced['turn']))
    return state


def capture(base):
    # Explicit CLI only. The renderer uses load_advanced, never this function.
    from dataclasses import asdict
    from .contextual_service import synchronize_active_recommendations, CONTEXTUAL
    from .recommendation_service import record_display, synchronize_recommendations
    from .augmentation_ui import capture_presentation, prepare_submission_augmentation
    from .conversation_state import submit_prompt, build_llm_history, complete_turn, utc_now
    from .chat_provider import ChatProvider, ResponseMetadata
    from .augmentation_response import stream_steering_response
    from .aggravation import aggravation_for_turn
    from .steering_service import SteeringService
    from .dsat_service import DSATService
    from .research_export import _json_value
    state = observed_state(base, 6)
    record = synchronize_active_recommendations(state, CONTEXTUAL)
    contextual = state['turns'][-1].get('contextual_analysis') or {}
    if contextual.get('status') != 'ready' or not record.get('messages'):
        raise RuntimeError('Tailored Guidance capture failed or was suppressed: ' + str(contextual.get('fallback_reason') or contextual.get('status')))
    record_display(record, record['selected_ids'])
    presentation = capture_presentation(state, record, 'Desktop', CONTEXTUAL)
    snapshot = prepare_submission_augmentation(state, mode='augmented', layout_mode='Desktop',
                                               presentation=presentation, intelligence=CONTEXTUAL)
    if snapshot['status'] != 'prepared':
        raise RuntimeError('No valid augmented request was prepared.')
    turn = submit_prompt(state, PROMPT)
    turn['turn_id'] = 'demo-b2b-gtm-turn-7'
    turn['data_origin'] = 'demo'
    turn['augmentation_analysis'] = snapshot
    turn['steering_analysis'] = SteeringService().analyze_turn(state, turn['turn_id'])
    turn['dsat_analysis'] = DSATService().analyze_turn(state, turn['turn_id'])
    for key in ('steering_analysis', 'dsat_analysis'):
        turn[key]['captured_at'] = utc_now()
    turn['aggravation_analysis'] = aggravation_for_turn(state, turn['turn_id'])
    turn['aggravation_analysis'].update(measurement_status='ok', captured_at=utc_now())
    metadata = ResponseMetadata()
    provider = ChatProvider()
    chunks = []
    response = ''.join(stream_steering_response(provider.stream_response(
        build_llm_history(state), metadata, augmentation_instruction=snapshot['instruction']), metadata, chunks))
    if metadata.augmentation_contract_status != 'invited' or metadata.finish_reason != 'stop':
        raise RuntimeError('The model did not return a complete steering invitation; no fixture written. ' + str(metadata.augmentation_contract_status))
    complete_turn(turn, response, asdict(metadata))
    turn['user_submitted_at'] = None
    turn['assistant_completed_at'] = None
    baseline = synchronize_recommendations(state)
    if baseline is None or baseline['status'] != 'ready':
        raise RuntimeError('No final General Guidance record.')
    # Capture the genuine next-prompt Tailored Guidance too. Its ordinary fallback
    # is preserved if the provider suppresses or cannot produce a suggestion.
    synchronize_active_recommendations(state, CONTEXTUAL)
    asset = _json_value({'version': VERSION, 'base_sha256': fingerprint(base),
                         'contextual_analysis': contextual, 'turn': turn})
    return validate_advanced(base, asset)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', action='store_true', help='Authorize one chat and up to two contextual provider requests.')
    parser.add_argument('--replace', action='store_true')
    args = parser.parse_args()
    base = load_fixture()
    if not args.capture:
        print('Advanced capture available.' if load_advanced(base) else 'Advanced capture missing. Run with --capture to generate it.')
        return
    if load_advanced(base) and not args.replace:
        print('Already captured:', PATH)
        return
    asset = capture(base)
    temp = PATH.with_suffix('.tmp')
    temp.write_text(json.dumps(asset, ensure_ascii=False, allow_nan=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(PATH)
    print('Saved:', PATH)
    print('Tailored Guidance:')
    for message in asset['contextual_analysis']['presentation']['messages']:
        print(message['message'])
    print('Guided response:', asset['turn']['assistant_response'])


if __name__ == '__main__':
    main()
