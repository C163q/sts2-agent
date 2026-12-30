"""Compendium navigation, public item identities and filtered hover details."""
from sts2_mcp.output.contracts.endings import OPTION
from sts2_mcp.output.filtering import linked_help, optional_filter
from sts2_mcp.output.pause_menu import COVERED_FIELDS
from sts2_mcp.output.scene_context import scene_context
from sts2_mcp.output.value_shapes import TEXT, TIP, project


OPTION_SCHEMA = {
    'type': 'object',
    'properties': {'option_id': {'type': 'string', 'enum': ['potion_lab', 'back']}},
    'required': ['option_id'],
    'additionalProperties': False,
}
INSPECT_SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'properties': {
        'preset': {'type': 'string', 'enum': ['full', 'summary'],
                   'description': 'summary lists items without hover text.'},
        'categories': {'type': ['array', 'null'], 'items': {'type': 'string', 'minLength': 1},
                       'description': 'Keys from potion_lab.categories.'},
        'ids': {'type': ['array', 'null'], 'items': {'type': 'integer', 'minimum': 0, 'maximum': 2147483647},
                'description': 'Page-wide IDs, intersected with categories.'},
    },
}
SECTION_IDS = {'card_library', 'relic_collection', 'potion_lab', 'bestiary', 'statistics', 'run_history'}
SECTION = {**OPTION, 'description': TEXT}
PAGE = {'status': str, 'options': [OPTION]}
CATEGORIES = ('common', 'uncommon', 'rare', 'special')
ITEM = {'id': int, 'status': str, 'name': str, 'character': TEXT}


def _item(raw, index):
    item = project(raw, ITEM)
    if item.get('id') != index:
        raise ValueError('Invalid Potion Lab ID.')
    if 'status' in item:
        if item['status'] not in {'unknown', 'locked'} or set(item) != {'id', 'status'}:
            raise ValueError('Invalid concealed potion.')
    elif not item.get('name') or item.get('character') == '':
        raise ValueError('Missing Potion Lab name.')
    return item


def _directory(value, page, visible):
    sections = project(value['sections'], [SECTION])
    if (not visible and sections
            or any(set(s) != set(SECTION) or s['id'] not in SECTION_IDS or not s['text'] for s in sections)
            or len({s['id'] for s in sections}) != len(sections)):
        raise ValueError('Invalid Compendium sections.')
    page['sections'] = sections


def _lab(value, page, visible):
    index = 0
    for category in CATEGORIES:
        if not visible:
            if category in value:
                raise ValueError('Concealed Potion Lab entries.')
            continue
        entries = value.get(category)
        if not isinstance(entries, list):
            raise ValueError('Missing Potion Lab category.')
        page[category] = [_item(row, index + offset) for offset, row in enumerate(entries)]
        index += len(entries)


def validate_compendium(state, observation):
    actions = observation['available_actions']
    screen = observation['screen']
    view = screen.get('view')
    pages = [key for key in ('compendium', 'potion_lab') if state.get(key) is not None]
    if not pages:
        if view in ('compendium', 'potion_lab') or {'compendium_option', 'inspect_compendium'} & set(actions):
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
        allowed.add('potion_lab')
        section = next((s for s in page['sections'] if s['id'] == 'potion_lab'), None)
        button = next((o for o in options if o.get('id') == 'potion_lab'), None)
        if button and (not section or any(button.get(k) != section[k] for k in OPTION)):
            raise ValueError('Potion Lab button does not match its section.')
    else:
        _lab(value, page, visible)
        if visible:
            expected.add('inspect_compendium')
    if any(o.get('enabled') for o in options):
        expected.add('compendium_option')
    if (not visible and options or any(set(o) != set(OPTION) or o['id'] not in allowed or not o['text'] for o in options)
            or len({o['id'] for o in options}) != len(options) or set(actions) != expected):
        raise ValueError('Invalid Compendium controls.')
    observation[view] = page


def lab_summary(page):
    result = {key: page[key] for key in PAGE}
    if page['status'] == 'visible':
        result['categories'] = {category: len(page[category]) for category in CATEGORIES}
    return result


def inspection_arguments(arguments):
    result = {'preset': arguments['preset'], 'categories': optional_filter(arguments.get('categories'), 'categories'),
              'ids': optional_filter(arguments.get('ids'), 'ids', integers=True)}
    if result['preset'] == 'summary':
        result['level'] = 'summary'
    return result


def inspection_details(state, arguments):
    context = scene_context(state)
    expected = 'visible' if context['scene'] == 'main_menu' else 'covered'
    if (context['screen'] != {'view': 'potion_lab', 'status': expected}
            or context['scene'] == 'run_result' or not isinstance(state.get('potions'), list)):
        raise ValueError('Invalid Potion Lab inspection.')
    summary = (arguments or {}).get('level') == 'summary'
    potions = []
    last = -1
    for index, raw in enumerate(state['potions']):
        item = _item(raw, index)
        category = raw.get('category')
        if category not in CATEGORIES or CATEGORIES.index(category) < last:
            raise ValueError('Invalid Potion Lab category order.')
        last = CATEGORIES.index(category)
        item['category'] = category
        if not summary:
            item['description'] = project(raw['description'], TEXT)
            item['hover_tips'] = project(raw['hover_tips'], [TIP])
            if ('status' in item and item['description'] is not None
                    or any(set(tip) != set(TIP) for tip in item['hover_tips'])):
                raise ValueError('Invalid Potion Lab hover text.')
        potions.append(item)
    return {'potions': potions}


def inspection_preset(payload, preset, categories, ids):
    if 'error' in payload or preset == 'full' and categories is None and ids is None:
        return payload
    rows = [item for item in payload['potions'] if (categories is None or item['category'] in categories)
            and (ids is None or item['id'] in ids)]
    result = {**payload, 'potions': rows}
    selected = {row['id'] for row in rows}
    if preset == 'summary':
        result.pop('hover_tips', None)
    else:
        result['hover_tips'] = linked_help(payload['hover_tips'], 'ids', selected.__contains__)
    errors = []
    if missing := [key for key in categories or [] if key not in CATEGORIES]:
        errors.append({'code': 'unknown_categories', 'categories': missing})
    if missing := [i for i in ids or [] if i >= len(payload['potions'])]:
        errors.append({'code': 'ids_out_of_range', 'ids': missing})
    if errors:
        result['errors'] = errors
    return result
