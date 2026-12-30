"""The Compendium directory shared by the title and pause menus."""
from sts2_mcp.output.contracts.endings import OPTION
from sts2_mcp.output.pause_menu import COVERED_FIELDS
from sts2_mcp.output.value_shapes import TEXT, project


OPTION_SCHEMA = {
    'type': 'object',
    'properties': {'option_id': {'type': 'string', 'enum': ['back']}},
    'required': ['option_id'],
    'additionalProperties': False,
}
SECTION_IDS = {'card_library', 'relic_collection', 'potion_lab', 'bestiary', 'statistics', 'run_history'}
SECTION = {**OPTION, 'description': TEXT}
PAGE = {'status': str, 'sections': [SECTION], 'options': [OPTION]}


def validate_compendium(state, observation):
    value = state.get('compendium')
    actions = observation['available_actions']
    screen = observation['screen']
    if value is None:
        if screen.get('view') == 'compendium' or 'compendium_option' in actions:
            raise ValueError('Missing Compendium directory.')
        return
    page = project(value, PAGE)
    status = page.get('status')
    scene = observation['scene']
    if (set(page) != set(PAGE) or status not in {'visible', 'covered', 'not_ready'}
            or scene == 'run_result' or screen != {'view': 'compendium', 'status': status if scene == 'main_menu' else 'covered'}
            or any(observation.get(key) is not None for key in (*COVERED_FIELDS, 'confirmation', 'timeline', 'run_result'))
            or any((observation.get(key) or {}).get('status') not in (None, 'covered')
                   for key in ('selection', 'rewards', 'rest_site', 'treasure', 'shop', 'ancient', 'divination', 'event'))):
        raise ValueError('Compendium does not match the current screen.')
    sections, options = page['sections'], page['options']
    if (status != 'visible' and (sections or options)
            or any(set(s) != set(SECTION) or s['id'] not in SECTION_IDS or not s['text'] for s in sections)
            or len({s['id'] for s in sections}) != len(sections)
            or len(options) > 1 or any(set(o) != set(OPTION) or o['id'] != 'back' or not o['text'] for o in options)
            or actions != (['compendium_option'] if options and options[0]['enabled'] else [])):
        raise ValueError('Invalid Compendium entries or controls.')
    observation['compendium'] = page
