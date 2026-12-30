"""Native relic popup and its source-specific controls."""
from sts2_mcp.output.value_shapes import TEXT, TIP, project

INDEX = {'type': 'integer', 'minimum': 0, 'maximum': 2147483647}
INPUTS = {
    'relic_id': {**INDEX, 'description': 'Relic Collection ID.'},
    'relic_index': {**INDEX, 'description': 'Zero-based position in unfiltered inspect_relics or history relics.'},
    'item_id': {**INDEX, 'description': 'Shop relic product ID.'},
    'direction': {'type': 'string', 'enum': ['previous', 'next']},
    'close': {'type': 'boolean', 'enum': [True]},
}
SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'properties': {**INPUTS, 'preset': {'type': 'string', 'enum': ['full', 'summary']}},
    'oneOf': [{'properties': {}, 'additionalProperties': False}, *(
        {'properties': {key: {}}, 'required': [key], 'additionalProperties': False} for key in INPUTS
    )],
}
PAGE = {'status': str, 'can_previous': bool, 'can_next': bool}
RELIC = {'name': str, 'rarity': str, 'description': TEXT, 'flavor': TEXT}


def detail_arguments(arguments):
    return {**arguments, 'closing': arguments.get('close', False)}


def relic_detail_page(state, *, full=False):
    value = state.get('relic_detail')
    if value is None and state['screen'].get('view') != 'relic_detail':
        return {}
    if state['screen'] != {'view': 'relic_detail', 'status': 'covered'} or not isinstance(value, dict):
        raise ValueError('Relic detail and screen context disagree.')
    page = project(value, PAGE)
    actions = state['available_actions']
    if set(page) != set(PAGE) or page['status'] not in ('visible', 'not_ready'):
        raise ValueError('Invalid relic detail page.')
    relic = value['relic']
    if page['status'] == 'not_ready':
        if relic is not None or actions or page['can_previous'] or page['can_next']:
            raise ValueError('Exposed relic detail while loading.')
        page['relic'] = None
    elif actions != ['inspect_relic_detail'] or not isinstance(relic, dict):
        raise ValueError('Missing relic or controls.')
    elif 'status' in relic:
        if set(relic) != {'status', 'description'} or relic['status'] not in ('unknown', 'locked'):
            raise ValueError('Invalid concealed relic.')
        page['relic'] = project(relic, {'status': str, 'description': str})
    else:
        item = project(relic, RELIC)
        if set(item) != set(RELIC) or not item['name'] or not item['rarity']:
            raise ValueError('Incomplete relic detail.')
        if full:
            item['hover_tips'] = project(relic['hover_tips'], [TIP])
            if any(set(tip) != set(TIP) for tip in item['hover_tips']):
                raise ValueError('Invalid relic hover tip.')
        page['relic'] = item
    return {'relic_detail': page}


def detail_summary(payload):
    detail = payload['relic_detail']
    if detail['relic'] is not None:
        item = {k: v for k, v in detail['relic'].items() if k in ('status', 'name', 'rarity')}
        return {**payload, 'relic_detail': {**detail, 'relic': item}}
    return payload
