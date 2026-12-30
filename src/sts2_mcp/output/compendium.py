"""Compendium navigation, public item identities and filtered hover details."""
from sts2_mcp.output.bestiary import entries as bestiary_entries, read_panel, summary as bestiary_summary
from sts2_mcp.output.contracts.endings import OPTION
from sts2_mcp.output.filtering import linked_help, optional_filter
from sts2_mcp.output.pause_menu import COVERED_FIELDS
from sts2_mcp.output.scene_context import scene_context
from sts2_mcp.output.value_shapes import NUMBER, TEXT, TIP, project


COLLECTIONS = {'potion_lab': 'potions', 'relic_collection': 'relics', 'bestiary': 'entries'}
SECTIONS = ('card_library', *COLLECTIONS, 'statistics', 'run_history')
PAGES = ('compendium', *SECTIONS)
CONTROLS = {
    'option_id': {'type': 'string', 'enum': [*SECTIONS, 'view_actions', 'view_stats', 'older', 'newer', 'back']},
    'player_index': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647, 'description': 'Run History portrait index.'},
    'entry_id': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647, 'description': 'Enabled Bestiary entry ID.'},
    'character_id': {'type': 'string', 'minLength': 1, 'description': 'Bestiary stats filter ID, including all.'},
}
OPTION_SCHEMA = {
    'type': 'object', 'properties': CONTROLS,
    'oneOf': [{'properties': {key: {}}, 'required': [key], 'additionalProperties': False} for key in CONTROLS],
    'additionalProperties': False,
}
INSPECT_SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'properties': {
        'preset': {'type': 'string', 'enum': ['full', 'summary'],
                   'description': 'summary lists items without hover text.'},
        'categories': {'type': ['array', 'null'], 'items': {'type': 'string', 'minLength': 1},
                       'description': 'Category keys from get_observation(summary).'},
        'ancients': {'type': ['array', 'null'], 'items': {'type': 'string', 'minLength': 1},
                     'description': 'Ancient names from relic_collection.ancients.'},
        'ids': {'type': ['array', 'null'], 'items': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
                'description': 'Page-wide IDs, intersected with categories.'},
    },
}
SECTION_IDS = set(SECTIONS)
SECTION = {**OPTION, 'description': TEXT}
PAGE = {'status': str, 'options': [OPTION]}
CATEGORIES = {
    'potion_lab': ('common', 'uncommon', 'rare', 'special'),
    'relic_collection': ('starter', 'common', 'uncommon', 'rare', 'shop', 'ancient', 'event'),
}
RECORD = {'playtime': str, 'fastest_win': TEXT, 'wins': int, 'losses': int, 'best_streak': int}
OVERALL = {
    **RECORD, 'achievements': str, 'epochs': str, 'ascensions': TEXT, 'cards_unlocked': str,
    'cards_discovered': str, 'monsters_slain': int, 'monsters_discovered': str, 'relics_unlocked': str,
    'relics_discovered': str, 'potions_unlocked': str, 'potions_discovered': int,
    'events_encountered': str, 'events_discovered': str,
}
CHARACTER = {**RECORD, 'name': str, 'ascensions': NUMBER, 'current_streak': int}
ITEM = {'id': int, 'status': str, 'name': str, 'character': TEXT}


def _item(raw, index, category):
    item = project(raw, ITEM)
    if item.get('id') != index:
        raise ValueError('Invalid Compendium ID.')
    if 'status' in item:
        if item['status'] not in {'unknown', 'locked'} or set(item) != {'id', 'status'}:
            raise ValueError('Invalid concealed item.')
    elif not item.get('name') or item.get('character') == '':
        raise ValueError('Missing Compendium name.')
    if category == 'ancient':
        item['ancient'] = project(raw['ancient'], str)
        if not item['ancient']:
            raise ValueError('Missing Ancient heading.')
    if category == 'starter':
        item['row'] = project(raw['row'], int)
        if item['row'] not in (0, 1):
            raise ValueError('Invalid starter relic row.')
    return item


def _directory(value, page, visible):
    sections = project(value['sections'], [SECTION])
    if (not visible and sections
            or any(set(s) != set(SECTION) or s['id'] not in SECTION_IDS or not s['text'] for s in sections)
            or len({s['id'] for s in sections}) != len(sections)):
        raise ValueError('Invalid Compendium sections.')
    page['sections'] = sections


def _collection(view, value, page, visible):
    index = 0
    for category in CATEGORIES[view]:
        if not visible:
            if category in value:
                raise ValueError('Concealed Compendium entries.')
            continue
        entries = value.get(category)
        if not isinstance(entries, list):
            raise ValueError('Missing Compendium category.')
        page[category] = [_item(row, index + offset, category) for offset, row in enumerate(entries)]
        index += len(entries)


def _statistics(value, page, visible):
    if not visible:
        if 'overall' in value or 'characters' in value:
            raise ValueError('Concealed statistics.')
        return
    page['overall'] = project(value.get('overall'), OVERALL)
    page['characters'] = project(value.get('characters'), [CHARACTER])
    if set(page['overall']) != set(OVERALL) or any(set(row) != set(CHARACTER) for row in page['characters']):
        raise ValueError('Incomplete statistics record.')
    for record in (page['overall'], *page['characters']):
        if any(v == '' or isinstance(v, int) and v < 0 for v in record.values()):
            raise ValueError('Invalid statistics record.')


def validate_compendium(state, observation):
    actions = observation['available_actions']
    screen = observation['screen']
    view = screen.get('view')
    pages = [key for key in PAGES if state.get(key) is not None]
    if not pages:
        if view in PAGES or {'compendium_option', 'inspect_compendium'} & set(actions):
            raise ValueError('Missing Compendium page.')
        return
    if pages != [view]:
        raise ValueError('Compendium page does not match the current screen.')
    value = state[view]
    page = project(value, PAGE)
    status = page.get('status')
    scene = observation['scene']
    if (set(page) != set(PAGE) or status not in {'visible', 'covered', 'not_ready'}
            or scene == 'run_result' or screen['status'] != (status if scene == 'main_menu' else 'covered')
            or any(observation.get(key) is not None for key in (*COVERED_FIELDS, 'confirmation', 'timeline', 'run_result'))
            or any((observation.get(key) or {}).get('status') not in (None, 'covered')
                   for key in ('selection', 'rewards', 'rest_site', 'treasure', 'shop', 'ancient', 'divination', 'event'))):
        raise ValueError('Compendium does not match the current screen.')
    visible = status == 'visible'
    options = page['options']
    allowed = {'back'}
    expected = set()
    if view == 'compendium':
        _directory(value, page, visible)
        allowed.update(SECTIONS)
        for key in SECTIONS:
            section = next((s for s in page['sections'] if s['id'] == key), None)
            button = next((o for o in options if o.get('id') == key), None)
            if button and (not section or any(button.get(k) != section[k] for k in OPTION)):
                raise ValueError('Compendium button does not match its section.')
    elif view == 'card_library':
        from sts2_mcp.output.card_library import PANEL, expected_actions, read_panel as read_library
        if visible:
            page.update(read_library(value))
            expected.update(expected_actions(page, actions, options))
        elif ('cards' in value or PANEL.keys() & value.keys()):
            raise ValueError('Concealed Card Library.')
    elif view == 'run_history':
        from sts2_mcp.output.run_history import read_panel as read_history
        allowed.update(('older', 'newer'))
        expected.update(read_history(value, page, visible))
    elif view == 'statistics':
        _statistics(value, page, visible)
        if visible and 'inspect_ui' in actions:
            expected.add('inspect_ui')
    else:
        if view == 'bestiary':
            allowed.update(read_panel(value, page, visible))
        else:
            _collection(view, value, page, visible)
        if visible:
            expected.add('inspect_compendium')
            if view == 'relic_collection' and 'inspect_relic_detail' in actions and any(page[key] for key in CATEGORIES[view]):
                expected.add('inspect_relic_detail')
    if any(o.get('enabled') for o in options):
        expected.add('compendium_option')
    if (not visible and options or any(set(o) != set(OPTION) or o['id'] not in allowed or not o['text'] for o in options)
            or len({o['id'] for o in options}) != len(options) or set(actions) != expected):
        raise ValueError('Invalid Compendium controls.')
    observation[view] = page


def collection_summary(payload, result):
    view = payload['screen'].get('view')
    if view == 'run_history' and view in payload:
        from sts2_mcp.output.run_history import summary
        result[view] = summary(payload[view])
        return
    if view == 'card_library' and view in payload:
        result[view] = {k: v for k, v in payload[view].items() if k != 'cards'}
        return
    if view not in COLLECTIONS or view not in payload:
        return
    page = payload[view]
    if view == 'bestiary':
        result[view] = bestiary_summary(page)
        return
    summary = {key: page[key] for key in PAGE}
    if page['status'] == 'visible':
        summary['categories'] = {category: len(page[category]) for category in CATEGORIES[view]}
        if 'ancient' in page:
            summary['ancients'] = list(dict.fromkeys(row['ancient'] for row in page['ancient']))
    result[view] = summary


def inspection_arguments(arguments):
    result = {'preset': arguments['preset'], 'categories': optional_filter(arguments.get('categories'), 'categories'),
              'ancients': optional_filter(arguments.get('ancients'), 'ancients'),
              'ids': optional_filter(arguments.get('ids'), 'ids', integers=True)}
    if result['preset'] == 'summary':
        result['level'] = 'summary'
    return result


def inspection_details(state, arguments):
    context = scene_context(state)
    view = context['screen'].get('view')
    key = COLLECTIONS.get(view)
    expected = 'visible' if context['scene'] == 'main_menu' else 'covered'
    if (not key or context['screen']['status'] != expected
            or context['scene'] == 'run_result' or not isinstance(state.get(key), list)):
        raise ValueError('Invalid Compendium inspection.')
    if view == 'bestiary':
        return {key: bestiary_entries(state[key])}
    summary = (arguments or {}).get('level') == 'summary'
    items = []
    last = -1
    categories = CATEGORIES[view]
    for index, raw in enumerate(state[key]):
        category = raw.get('category')
        if category not in categories or categories.index(category) < last:
            raise ValueError('Invalid Compendium category order.')
        last = categories.index(category)
        item = _item(raw, index, category)
        item['category'] = category
        if not summary:
            item['description'] = project(raw['description'], TEXT)
            item['hover_tips'] = project(raw['hover_tips'], [TIP])
            if ('status' in item and item['description'] is not None
                    or any(set(tip) != set(TIP) for tip in item['hover_tips'])):
                raise ValueError('Invalid Compendium hover text.')
        items.append(item)
    return {key: items}


def inspection_preset(payload, preset, categories, ids, ancients=None):
    if 'error' in payload or preset == 'full' and categories is None and ids is None and ancients is None:
        return payload
    view, key = next((view, key) for view, key in COLLECTIONS.items() if key in payload)
    items = payload[key]
    rows = [item for item in items if (categories is None or item['category'] in categories)
            and (ancients is None or item.get('ancient') in ancients)
            and (ids is None or item['id'] in ids)]
    result = {**payload, key: rows}
    selected = {row['id'] for row in rows}
    if preset == 'summary':
        result.pop('hover_tips', None)
    elif 'hover_tips' in payload:
        result['hover_tips'] = linked_help(payload['hover_tips'], 'ids', selected.__contains__)
    errors = []
    known = CATEGORIES.get(view) or {item['category'] for item in items}
    if missing := [name for name in categories or [] if name not in known]:
        errors.append({'code': 'unknown_categories', 'categories': missing})
    if missing := [name for name in ancients or [] if not any(row.get('ancient') == name for row in items)]:
        errors.append({'code': 'unknown_ancients', 'ancients': missing})
    if missing := [i for i in ids or [] if i >= len(items)]:
        errors.append({'code': 'ids_out_of_range', 'ids': missing})
    if errors:
        result['errors'] = errors
    return result
