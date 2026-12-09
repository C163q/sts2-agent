"""Public state and controls for the native single-card detail page."""
from sts2_mcp.output.card_format import format_card
from sts2_mcp.output.contracts.cards import CARD_FULL
from sts2_mcp.output.scene_context import scene_context
from sts2_mcp.output.value_shapes import nullable, project


INPUTS = {
    'card_id': {'anyOf': [
        {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
        {'type': 'string', 'pattern': r'^(deck|card):(0|[1-9][0-9]{0,9})$'},
    ], 'description': 'Card ID from the exposed deck, selection or run result history.'},
    'item_id': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647,
                'description': 'Card item ID from the exposed shop inventory.'},
    'view_upgrades': {'type': 'boolean', 'description': 'Set the open page’s upgrade checkbox.'},
    'direction': {'type': 'string', 'enum': ['previous', 'next'],
                  'description': 'Click one enabled arrow on the open page.'},
}
SCHEMA = {
    'type': 'object',
    'properties': {**INPUTS, 'preset': {'type': 'string', 'enum': ['full', 'summary']}},
    'additionalProperties': False,
    'oneOf': [{'properties': {}, 'additionalProperties': False}, *(
        {'properties': {key: value}, 'required': [key], 'additionalProperties': False}
        for key, value in INPUTS.items()
    )],
}
PAGE = {
    'status': str, 'card': nullable({key: shape for key, shape in CARD_FULL.items() if key != 'id'}),
    'view_upgrades': nullable(bool), 'can_view_upgrades': bool,
    'can_previous': bool, 'can_next': bool,
}
TOOLS = {'inspect_card_detail', 'close_card_view'}


def card_detail_page(state, *, full=False):
    value = state.get('card_detail')
    exposed = state['screen'].get('view') == 'card_detail'
    if not exposed and value is None:
        return {}
    if not exposed or state['screen']['status'] != 'covered' or value is None:
        raise ValueError('Card detail and screen context disagree.')
    result = project(value, PAGE)
    actions = project(state['available_actions'], [str])
    if set(result) != set(PAGE) or result['status'] not in {'visible', 'not_ready'} or set(actions) - TOOLS:
        raise ValueError('Invalid card detail page or controls.')
    card = result['card']
    if result['status'] == 'not_ready':
        if card is not None or result['view_upgrades'] is not None or actions or any(
            result[key] for key in ('can_view_upgrades', 'can_previous', 'can_next')
        ):
            raise ValueError('Card detail is still updating.')
    else:
        if card is None or not isinstance(card.get('name'), str) or set(actions) != TOOLS:
            raise ValueError('Card detail is missing the exposed card or its tools.')
        if result['can_view_upgrades'] != (result['view_upgrades'] is not None):
            raise ValueError('Upgrade control and state disagree.')
        if full and not {'description', 'hover_tips'} <= card.keys():
            raise ValueError('Missing card detail text or hover help.')
        result['card'] = format_card(card, 'full' if full else 'face_full')
    return {'card_detail': result}


def inspect_card_detail(state):
    result = card_detail_page(state, full=True)
    if not result:
        raise ValueError('Missing card detail page.')
    return {**scene_context(state), 'available_actions': list(state['available_actions']), **result}


def detail_summary(payload, preset):
    if preset == 'summary' and 'card_detail' in payload:
        detail = payload['card_detail']
        if detail['card'] is not None:
            payload = {**payload, 'card_detail': {**detail, 'card': format_card(detail['card'], 'summary')}}
    return payload
