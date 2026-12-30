import copy
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_main_menu import menu_state
from tests.python.test_pause_menu import menu


def parent(in_run):
    state = menu() if in_run else menu_state()
    page = 'pause_menu' if in_run else 'main_menu'
    state[page]['options'].append({'id': 'compendium', 'text': 'Compendium', 'enabled': True})
    return state


def directory(in_run):
    state = parent(in_run)
    del state['pause_menu' if in_run else 'main_menu']
    state.update(snapshot_id='book', available_actions=['compendium_option'], compendium={
        'status': 'visible',
        'sections': [{'id': 'card_library', 'text': 'Card Library', 'enabled': True, 'description': 'Cards'},
                     {'id': 'statistics', 'text': 'Character Stats', 'enabled': True, 'description': None}],
        'options': [{'id': 'statistics', 'text': 'Character Stats', 'enabled': True},
                    {'id': 'back', 'text': 'Back', 'enabled': True}]})
    state['screen']['view'] = 'compendium'
    return state


class CompendiumTests(unittest.IsolatedAsyncioTestCase):
    def test_updating_directory_exposes_no_controls(self):
        for in_run in (False, True):
            raw = directory(in_run)
            raw['compendium'].update(status='not_ready', sections=[], options=[])
            raw['available_actions'] = []
            if not in_run:
                raw['screen']['status'] = 'not_ready'
            result = decode_success('get_state', raw)
            self.assertEqual(result['notes']['presentation']['sources'], ['compendium'])
            self.assertEqual(result['available_actions'], [])

    def test_menu_visibility_and_consistency(self):
        for in_run in (False, True):
            state = parent(in_run)
            page = 'pause_menu' if in_run else 'main_menu'
            state[page]['options'][-1]['enabled'] = False
            self.assertEqual(observation_details(state)[page], state[page])
            state = directory(in_run)
            self.assertEqual(observation_details(state)['compendium'], state['compendium'])
            for mutate in (
                lambda s: s.pop('compendium'),
                lambda s: s['compendium'].update(status='not_ready'),
                lambda s: s['compendium']['options'][0].update(id='card_library'),
                lambda s: s['compendium']['sections'].append(s['compendium']['sections'][0]),
                lambda s: s['available_actions'].append('end_turn'),
                lambda s: s['compendium']['options'][0].update(enabled=False),
                lambda s: s['compendium']['sections'][0].update(id='back'),
                lambda s: s.update(turn=1),
                lambda s: s.update(available_actions=[]),
                lambda s: s['screen'].update(view=page),
            ):
                bad = copy.deepcopy(state)
                mutate(bad)
                with self.subTest(state=bad), self.assertRaises(ValueError):
                    observation_details(bad)

    async def test_entry_return_and_next_action_use_current_permission(self):
        for in_run in (False, True):
            calls = []
            class Game:
                def call(self, operation, expected_state=None, arguments=None, response_options=None):
                    calls.append((operation, expected_state))
                    raw = directory(in_run) if (arguments or {}).get('option_id') == 'compendium' else parent(in_run)
                    if operation != 'get_state':
                        raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                    return {'ok': True, 'state': raw}

            tools = GameTools(Game())
            choose = tools.pause_menu_option if in_run else tools.main_menu_option
            await tools.get_observation()
            opened = await choose({'option_id': 'compendium'})
            self.assertEqual(opened['available_actions'], ['compendium_option'])
            self.assertNotIn('description', opened['compendium']['sections'][1])
            refused = await tools.compendium_option({'option_id': 'run_history'})
            self.assertEqual(refused['error']['code'], 'invalid_request')
            closed = await tools.compendium_option({'option_id': 'back'})
            self.assertEqual(calls[-1], ('compendium_option', 'book'))
            self.assertEqual(closed['screen'], parent(in_run)['screen'])
            self.assertEqual(tools.snapshot_id, parent(in_run)['snapshot_id'])
