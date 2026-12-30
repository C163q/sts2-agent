"""The Compendium's current run, selected player and native floor tooltips."""
from sts2_mcp.output.contracts.endings import OPTION
from sts2_mcp.output.value_shapes import NUMBER, TEXT, TIP, nullable, project

PLAYER = {'index': int, 'character': str, 'selected': bool, 'enabled': bool, 'achievements_locked': bool}
CARD = {'id': str, 'name': str, 'count': int, 'enabled': bool, 'enchantment': str}
RELIC = {'name': str, 'enabled': bool}
BADGE = {'name': str, 'rarity': str}
FLOOR = {'floor': int, 'icon': str, 'marked': bool}
DETAILS = {'room': str, 'stats': str, 'actions': [str], 'rewards': [str], 'skipped': [str]}
HEADER = {'date': TEXT, 'seed': TEXT, 'duration': TEXT, 'mode': TEXT, 'build': TEXT, 'outcome': TEXT, 'quote': TEXT,
          'floor': int, 'hp': str, 'gold': int, 'ascension': NUMBER, 'deck_header': TEXT, 'relics_header': TEXT}
ITEM_HELP = {'description': TEXT, 'hover_tips': [TIP]}


def _record(raw, full):
    shape = {
        **HEADER,
        'players': [{**PLAYER, **({'hover_tips': [TIP]} if full else {})}],
        'cards': [{**CARD, **({'obtained_on': [int]} if full else {})}],
        'relics': [{**RELIC, **({**ITEM_HELP, 'obtained_on': [int]} if full else {})}],
        'potions': [nullable({'name': str, **(ITEM_HELP if full else {})})],
        'badges': [{**BADGE, **({'description': str} if full else {})}],
        'acts': [{'name': str, 'floors': [{**FLOOR, **({'details': DETAILS} if full else {})}]}],
    }
    result = project(raw, shape)
    if (result.keys() != shape.keys() or result['outcome'] not in {None, 'run_won', 'run_lost'}
            or result['floor'] < 0 or not result['hp']
            or any(not {'index', 'selected', 'enabled', 'character'} <= p.keys()
                   or p['index'] != i or not p['character'] for i, p in enumerate(result['players']))
            or sum(p['selected'] for p in result['players']) != 1):
        raise ValueError('Invalid history player or header.')
    floors = set()
    for act in result['acts']:
        if not act.get('name') or 'floors' not in act:
            raise ValueError('Incomplete history act.')
        for point in act['floors']:
            number = point.get('floor', 0)
            if (not point.get('icon') or not 0 < number <= result['floor'] or number in floors
                    or 'details' in point and point['details'].keys() != DETAILS.keys()):
                raise ValueError('Invalid history floor.')
            floors.add(number)
    for i, card in enumerate(result['cards']):
        if (card.get('id') != f'card:{i}' or card.get('count', 0) <= 0 or not card.get('name')
                or 'enabled' not in card):
            raise ValueError('Invalid history card.')
    if (any(not RELIC.keys() <= row.keys() for row in result['relics'])
            or any(not BADGE.keys() <= row.keys() for row in result['badges'])
            or any(not set(row.get('obtained_on', [])) <= floors for row in result['cards'] + result['relics'])):
        raise ValueError('Invalid history inventory.')
    for item in result['players'] + result['relics'] + result['potions']:
        if item is None:
            continue
        if ('index' not in item and not item.get('name')
                or any(tip.keys() != TIP.keys() for tip in item.get('hover_tips', []))
                or 'index' not in item and ('description' in item) != ('hover_tips' in item)):
            raise ValueError('Invalid history item help.')
    return result


def read_panel(raw, page, visible, *, full=False):
    if not visible or raw.get('out_of_date') is True:
        if visible:
            page['out_of_date'] = True
        if full or raw.keys() != page.keys():
            raise ValueError('History contents unavailable.')
        return set()
    page.update(_record(raw, full))
    tools = {'inspect_run_result'}
    if any(card['enabled'] for card in page['cards']):
        tools.add('inspect_card_detail')
    if any(relic['enabled'] for relic in page['relics']):
        tools.add('inspect_relic_detail')
    return tools


def inspect_history(state, context):
    raw = state.get('run_history')
    status = 'visible' if context['scene'] == 'main_menu' else 'covered'
    if (context['scene'] == 'run_result' or context['screen']['status'] != status
            or not isinstance(raw, dict) or raw.get('status') != 'visible'):
        raise ValueError('Run History is not exposed.')
    page = project(raw, {'status': str, 'options': [OPTION]})
    if 'options' not in page or any(o.keys() != OPTION.keys() or o['id'] not in {'back', 'older', 'newer'}
                                    for o in page['options']):
        raise ValueError('Invalid history navigation.')
    read_panel(raw, page, True, full=True)
    return {**context, 'run_history': page}


def summary(page):
    if 'cards' not in page:
        return page
    return {**{key: value for key, value in page.items() if key not in {
        'cards', 'relics', 'potions', 'badges', 'acts', 'deck_header', 'relics_header'}},
        'card_count': sum(card['count'] for card in page['cards']), 'relic_count': len(page['relics']),
        'acts': [{'name': act['name'], 'floors': [point['floor'] for point in act['floors']]} for act in page['acts']]}


def inspection_preset(payload, preset, floors):
    page = payload['run_history']
    if floors is None and preset == 'full':
        return payload
    result = {**payload, 'run_history': {**page}}
    target = result['run_history']
    if preset == 'summary':
        for key in ('players', 'badges', 'relics', 'potions'):
            target[key] = [None if item is None else {k: v for k, v in item.items() if k not in ITEM_HELP}
                           for item in page[key]]
    known = {p['floor'] for act in page['acts'] for p in act['floors']}
    acts = []
    for act in page['acts']:
        points = []
        for point in act['floors']:
            if floors is not None and point['floor'] not in floors:
                continue
            if preset == 'summary' and 'details' in point:
                point = {**point, 'details': {k: point['details'][k] for k in ('room', 'stats')}}
            points.append(point)
        if points or floors is None:
            acts.append({**act, 'floors': points})
    target['acts'] = acts
    if missing := [n for n in dict.fromkeys(floors or []) if n not in known]:
        result['errors'] = [{'code': 'unknown_floors', 'floors': missing}]
    return result
