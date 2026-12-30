"""Card Library controls, visible faces and per-result IDs."""
from sts2_mcp.output.card_format import format_card
from sts2_mcp.output.contracts.cards import CARD_FACE, CARD_FULL
from sts2_mcp.output.filtering import linked_help, optional_filter
from sts2_mcp.output.scene_context import scene_context
from sts2_mcp.output.value_shapes import TEXT, TIP, project


FILTERS = {
    'types': ['attack', 'skill', 'power', 'other'],
    'rarities': ['common', 'uncommon', 'rare', 'other'],
    'costs': ['0', '1', '2', '3+', 'x'],
}
SORTS = ['type', 'rarity', 'cost', 'name']
SWITCHES = ('view_stats', 'view_upgrades', 'multiplayer_cards')
CONTROLS = {
    'pool': {'type': ['string', 'null'], 'minLength': 1, 'description': 'One of pools; null deselects.'},
    **{key: {'type': 'array', 'items': {'type': 'string', 'enum': values}} for key, values in FILTERS.items()},
    'search': {'type': 'string', 'pattern': r'^[^\r\n\t\u0000]*$', 'description': 'Use search_language. Empty clears.'},
    'sort_by': {'type': 'string', 'enum': SORTS},
    'descending': {'type': 'boolean'},
    **{key: {'type': 'boolean'} for key in SWITCHES},
}
SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'dependentRequired': {'descending': ['sort_by']},
    'properties': {
        **CONTROLS, 'preset': {'type': 'string', 'enum': ['full', 'summary']},
        'card_ids': {'type': ['array', 'null'], 'items': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
                     'description': 'Output only. IDs start at 0 in the resulting order.'},
    },
}
PANEL = {
    'pools': [str], 'pool': TEXT, 'rarities_enabled': bool, 'search': str, 'search_language': str,
    **{key: [str] for key in FILTERS}, **{key: bool for key in SWITCHES},
    'sort': {'by': str, 'descending': bool}, 'count': int,
}


def arguments(args):
    if any(c in args.get('search', '') for c in '\r\n\t\0'):
        raise ValueError('Search must be one line.')
    return {**args, 'card_ids': optional_filter(args.get('card_ids'), 'card_ids', integers=True)}


def _card(raw, index, stats, full):
    if not isinstance(raw, dict) or type(raw.get('id')) is not int or raw['id'] != index:
        raise ValueError('Invalid Card Library position.')
    status = raw.get('status')
    if 'status' in raw:
        title = {'unknown': 'Unknown', 'locked': 'Locked'}.get(status)
        card = {'id': index, 'name': title, 'status': status, 'type': project(raw.get('type'), str), 'energy_cost': '?'}
        if full:
            card.update(description='???', hover_tips=[])
        if not title or not card['type'] or card != {k: v for k, v in raw.items() if k != 'victories'}:
            raise ValueError('Invalid concealed library card.')
    else:
        card = project(raw, CARD_FULL if full else CARD_FACE)
        if (not all(card.get(k) for k in ('name', 'type', 'rarity', 'visual_card_pool'))
                or not {'energy_cost', 'star_cost'} <= card.keys()
                or full and (not isinstance(card.get('description'), str) or not isinstance(card.get('hover_tips'), list)
                             or any(set(tip) != set(TIP) for tip in card['hover_tips']))):
            raise ValueError('Incomplete library card.')
    if stats:
        card['victories'] = project(raw.get('victories'), int)
        if card['victories'] < 0:
            raise ValueError('Invalid victory count.')
    elif 'victories' in raw:
        raise ValueError('Hidden card statistics.')
    return card


def read_panel(raw, *, full=False):
    panel = project(raw, PANEL)
    if (panel.keys() != PANEL.keys() or not panel['search_language']
            or len(set(panel['pools'])) != len(panel['pools']) or not all(panel['pools'])
            or panel['pool'] is not None and panel['pool'] not in panel['pools']
            or panel['sort'].get('by') not in SORTS or 'descending' not in panel['sort']
            or any(len(set(panel[k])) != len(panel[k]) or set(panel[k]) - set(values) for k, values in FILTERS.items())
            or not isinstance(raw.get('cards'), list) or len(raw['cards']) != panel['count']):
        raise ValueError('Invalid Card Library controls or count.')
    panel['cards'] = [_card(row, i, panel['view_stats'], full) for i, row in enumerate(raw['cards'])]
    return panel


def expected_actions(panel, actions, options):
    expected = {'inspect_card_library'}
    if any('status' not in card for card in panel['cards']):
        expected.add('inspect_card_detail')
    if 'inspect_ui' in actions:
        expected.add('inspect_ui')
    if not isinstance(options, list):
        raise ValueError('Missing library controls.')
    if any(project(option, {'enabled': bool}).get('enabled') for option in options):
        expected.add('compendium_option')
    return expected


def details(state):
    context = scene_context(state)
    raw = state.get('card_library')
    expected = 'visible' if context['scene'] == 'main_menu' else 'covered'
    if (context['screen'] != {'view': 'card_library', 'status': expected} or context['scene'] == 'run_result'
            or not isinstance(raw, dict) or raw.get('status') != 'visible'):
        raise ValueError('Card Library is not visible.')
    panel = read_panel(raw, full=True)
    actions = project(state.get('available_actions'), [str])
    if set(actions) != expected_actions(panel, actions, raw.get('options')):
        raise ValueError('Invalid library actions.')
    return {**context, 'available_actions': actions, **panel}


def preset(payload, preset, card_ids=None):
    if 'error' in payload or preset == 'full' and card_ids is None:
        return payload
    rows = [card for card in payload['cards'] if card_ids is None or card['id'] in card_ids]
    result = {**payload, 'cards': rows}
    if preset == 'summary':
        result['cards'] = [{**format_card(card, 'summary'),
                            **{k: card[k] for k in ('status', 'victories') if k in card}} for card in rows]
        result.pop('hover_tips', None)
    elif card_ids is not None:
        result['hover_tips'] = linked_help(payload['hover_tips'], 'card_ids', card_ids.__contains__)
    if missing := [i for i in card_ids or [] if i >= payload['count']]:
        result['errors'] = [{'code': 'ids_out_of_range', 'card_ids': missing}]
    return result
