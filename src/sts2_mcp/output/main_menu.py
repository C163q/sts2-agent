"""Visible native main menu and single-player choices."""
from sts2_mcp.output.contracts.endings import OPTION
from sts2_mcp.output.value_shapes import project

VIEW_OPTIONS = {
    'main_menu': ('continue', 'singleplayer', 'timeline', 'compendium'),
    'singleplayer': ('standard', 'back'),
}
OPTION_SCHEMA = {
    'type': 'object',
    'properties': {'option_id': {'type': 'string', 'enum': [id for ids in VIEW_OPTIONS.values() for id in ids]}},
    'required': ['option_id'],
    'additionalProperties': False,
}
PAGE = {'status': str, 'options': [OPTION]}


def validate_main_menu(state, observation):
    value = state.get('main_menu')
    view = observation['screen'].get('view')
    actions = observation['available_actions']
    if value is None:
        if view in VIEW_OPTIONS or 'main_menu_option' in actions:
            raise ValueError('Missing main menu options.')
        return
    menu = project(value, PAGE)
    if (set(menu) != set(PAGE) or observation['scene'] != 'main_menu' or view not in VIEW_OPTIONS
            or menu['status'] not in {'visible', 'covered', 'not_ready'}
            or observation['screen']['status'] != menu['status']
            or any(action != 'main_menu_option' for action in actions)
            or any(observation.get(key) is not None for key in (
                'top_bar', 'player', 'enemies', 'selection', 'confirmation',
                'pause_menu', 'character_select', 'run_result', 'timeline'))):
        raise ValueError('Main menu does not match the exposed screen.')
    options = menu['options']
    if (any(set(option) != set(OPTION) or option['id'] not in VIEW_OPTIONS[view] or not option['text']
            for option in options)
            or len({option['id'] for option in options}) != len(options)
            or menu['status'] != 'visible' and options
            or bool(actions) != any(option['enabled'] for option in options)):
        raise ValueError('Invalid main menu options.')
    observation['main_menu'] = menu
