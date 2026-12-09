import copy
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.run_ending_details import inspect_result_details, result_preset
from tests.python.test_run_ending import state as result_state
from tests.python.test_output_boundaries import observation


def menu_state(view='main_menu', *, enabled=True):
    raw = observation()
    options = [{'id': 'singleplayer', 'text': 'Singleplayer', 'enabled': enabled}]
    if view == 'singleplayer':
        options = [{'id': 'standard', 'text': 'Standard', 'enabled': enabled},
                   {'id': 'back', 'text': 'Back', 'enabled': enabled}]
    raw.update(snapshot_id=view, scene='main_menu', screen={'status': 'visible', 'view': view},
               turn=None, player=None, enemies=None, top_bar=None, buttons=None, selection=None,
               available_actions=['main_menu_option'] if enabled else [],
               main_menu={'status': 'visible', 'options': options})
    return raw


class MainMenuOutputTests(unittest.TestCase):
    def test_visible_disabled_option_can_be_read_without_a_tool(self):
        state = menu_state(enabled=False)
        self.assertEqual(observation_details(state)['main_menu'], state['main_menu'])
        for mutate in (
            lambda s: s['available_actions'].append('main_menu_option'),
            lambda s: s['main_menu']['options'][0].update(id='standard'),
            lambda s: s.pop('main_menu'),
            lambda s: s['screen'].update(status='covered'),
        ):
            bad = copy.deepcopy(state)
            mutate(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                observation_details(bad)

    def test_timeline_inspection_uses_the_main_menu_context(self):
        raw = result_state('timeline')
        raw['timeline'] = raw.pop('run_result')
        raw['timeline']['options'] = [{'id': 'back', 'text': '', 'enabled': True}]
        raw.update(scene='main_menu', screen={'view': 'timeline', 'status': 'visible'})
        summary = observation_details(raw)
        self.assertEqual(summary['timeline']['phase'], 'timeline')
        self.assertNotIn('run_result', summary)
        self.assertIn('timeline', result_preset(inspect_result_details(raw), 'summary'))
        raw['timeline']['phase'] = 'outcome'
        with self.assertRaises(ValueError):
            observation_details(raw)


class MainMenuSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_menu_navigation_refreshes_permission(self):
        class Game:
            calls = []

            def call(self, operation, expected_state=None, arguments=None, response_options=None):
                self.calls.append((operation, expected_state, arguments))
                to_submenu = (arguments or {}).get('option_id') == 'singleplayer'
                raw = menu_state('singleplayer' if to_submenu else 'main_menu')
                if operation != 'get_state':
                    raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                return {'ok': True, 'state': raw}

        game = Game()
        tools = GameTools(game)
        await tools.get_observation()
        opened = await tools.main_menu_option({'option_id': 'singleplayer'})
        self.assertEqual(opened['screen']['view'], 'singleplayer')
        self.assertEqual(opened['main_menu']['options'][0]['id'], 'standard')
        closed = await tools.main_menu_option({'option_id': 'back'})
        self.assertEqual(closed['screen']['view'], 'main_menu')
        self.assertEqual(game.calls[-1], ('main_menu_option', 'singleplayer', {'option_id': 'back'}))
