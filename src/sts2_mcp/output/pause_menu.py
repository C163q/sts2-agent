"""Public options from the in-run pause menu."""
from sts2_mcp.output.value_shapes import project

OPTION_IDS = ('resume', 'compendium', 'abandon', 'save_and_quit')
OPTION_SCHEMA = {
    'type': 'object',
    'properties': {'option_id': {'type': 'string', 'enum': list(OPTION_IDS)}},
    'required': ['option_id'],
    'additionalProperties': False,
}
PAUSE_MENU = {'status': str, 'options': [{'id': str, 'text': str, 'enabled': bool}]}
COVERED_FIELDS = ('turn', 'player', 'enemies', 'allies', 'top_bar', 'buttons', 'map', 'deck', 'cards',
                  'card_detail')


def validate_pause_menu(state, observation):
    menu = state.get('pause_menu')
    actions = observation['available_actions']
    if menu is None:
        if observation['screen'].get('view') == 'pause_menu' or 'pause_menu_option' in actions:
            raise ValueError('Missing pause menu.')
        return
    menu = project(menu, PAUSE_MENU)
    if (set(menu) != set(PAUSE_MENU) or menu['status'] not in {'visible', 'not_ready'}
            or observation['screen'] != {'status': 'covered', 'view': 'pause_menu'}
            or observation['scene'] in {'main_menu', 'run_result'}
            or observation.get('confirmation') is not None
            or any(observation.get(key) is not None for key in COVERED_FIELDS)
            or (observation.get('selection') or {}).get('status') not in (None, 'covered')
            or any(action != 'pause_menu_option' for action in actions)):
        raise ValueError('Pause menu is not the exposed screen.')
    options = menu['options']
    ids = [option.get('id') for option in options]
    if (len(ids) != len(set(ids)) or any(id not in OPTION_IDS for id in ids)
            or any(set(option) != {'id', 'text', 'enabled'} or not option['text'] for option in options)
            or menu['status'] == 'not_ready' and options
            or bool(actions) != any(option['enabled'] for option in options)):
        raise ValueError('Invalid pause menu options.')
    observation['pause_menu'] = menu
