"""Visible standard single-player character selection and its native controls."""
from sts2_mcp.output.value_shapes import NUMBER, TEXT, nullable, project

CHARACTER_SCHEMA = {
    'type': 'object',
    'properties': {'character_id': {'type': 'string', 'minLength': 1,
                                     'description': 'An enabled ID from character_select.characters.'}},
    'required': ['character_id'],
    'additionalProperties': False,
}
ASCENSION_SCHEMA = {
    'type': 'object',
    'properties': {
        'direction': {'type': 'string', 'enum': ['increase', 'decrease']},
        'repeat': {'type': 'integer', 'minimum': 1, 'maximum': 10, 'default': 1},
    },
    'required': ['direction'],
    'additionalProperties': False,
}
OPTION_IDS = ('embark', 'back')
OPTION_SCHEMA = {
    'type': 'object',
    'properties': {'option_id': {'type': 'string', 'enum': list(OPTION_IDS)}},
    'required': ['option_id'],
    'additionalProperties': False,
}

CHARACTER = {'id': str, 'name': TEXT, 'locked': bool, 'enabled': bool}
DETAILS = {'title': str, 'description': TEXT, 'starting_hp': NUMBER, 'starting_gold': NUMBER,
           'starting_relic': nullable({'name': str, 'description': TEXT})}
ASCENSION = {'level': int, 'title': str, 'description': str, 'can_increase': bool, 'can_decrease': bool}
OPTION = {'id': str, 'enabled': bool}
PAGE = {'status': str, 'characters': [CHARACTER], 'selected_id': TEXT, 'details': nullable(DETAILS),
        'ascension': nullable(ASCENSION), 'options': [OPTION]}
TOOLS = {'select_character', 'adjust_ascension', 'character_select_option'}


def validate_character_select(state, observation):
    value = state.get('character_select')
    view = observation['screen'].get('view')
    actions = set(observation['available_actions'])
    if value is None:
        if view == 'character_select' or actions & TOOLS:
            raise ValueError('Missing character selection page.')
        return

    page = project(value, PAGE)
    if (set(page) != set(PAGE) or observation['scene'] != 'main_menu'
            or page['status'] not in {'visible', 'covered', 'not_ready'}
            or observation['screen'] != {'status': page['status'], 'view': 'character_select'}
            or actions - TOOLS
            or any(observation.get(key) is not None for key in (
                'turn', 'player', 'enemies', 'allies', 'top_bar', 'buttons', 'selection',
                'map', 'deck', 'cards', 'card_detail', 'pause_menu', 'confirmation', 'run_result'))):
        raise ValueError('Character selection is not the current menu page.')

    characters, options, ascension, details = (
        page['characters'], page['options'], page['ascension'], page['details'])
    if page['status'] != 'visible':
        if characters or options or actions or any(page[key] is not None for key in ('selected_id', 'details', 'ascension')):
            raise ValueError('Character selection is covered or updating.')
    else:
        if any(set(entry) != set(CHARACTER) or not entry['id']
               or (entry['name'] is not None if entry['locked'] else not entry['name'])
               for entry in characters):
            raise ValueError('Invalid character selection entry.')
        entries = {entry['id']: entry for entry in characters}
        selected = entries.get(page['selected_id'])
        if len(entries) != len(characters) or selected is None:
            raise ValueError('Invalid selected character.')
        if (any(set(option) != set(OPTION) or option['id'] not in OPTION_IDS for option in options)
                or len({option['id'] for option in options}) != len(options)
                or selected['locked'] and (ascension is not None or any(
                    option['id'] == 'embark' and option['enabled'] for option in options))):
            raise ValueError('Invalid character selection options.')
        if ascension is not None and (set(ascension) != set(ASCENSION) or ascension['level'] < 0
                                      or ascension['can_decrease'] and ascension['level'] == 0):
            raise ValueError('Invalid ascension state.')
        if details is not None:
            relic = details.get('starting_relic')
            if (set(details) != set(DETAILS) or not details['title']
                    or relic is not None and (set(relic) != {'name', 'description'} or not relic['name'])
                    or (selected['locked'] or selected['id'] == 'random') and any(
                        details.get(key) is not None for key in ('starting_hp', 'starting_gold', 'starting_relic'))):
                raise ValueError('Invalid selected character details.')
        if (('select_character' in actions) != any(entry['enabled'] for entry in characters)
                or ('character_select_option' in actions) != any(option['enabled'] for option in options)
                or ('adjust_ascension' in actions) != bool(ascension and (
                    ascension['can_increase'] or ascension['can_decrease']))):
            raise ValueError('Character selection controls disagree with available actions.')

    observation['character_select'] = page
