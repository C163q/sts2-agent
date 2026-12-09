import copy
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from tests.python.test_event_confirmation import state as trial_confirmation
from tests.python.test_output_boundaries import observation


def menu():
    raw = observation()
    raw.update(snapshot_id='pause', scene='combat', turn=None, player=None, enemies=None, top_bar=None,
               buttons=None, selection=None, screen={'status': 'covered', 'view': 'pause_menu'},
               available_actions=['pause_menu_option'], pause_menu={'status': 'visible', 'options': [
                   {'id': 'resume', 'text': 'Resume', 'enabled': True},
                   {'id': 'abandon', 'text': 'Abandon', 'enabled': True},
                   {'id': 'save_and_quit', 'text': 'Save & Quit', 'enabled': True},
               ]})
    return raw


class PauseMenuOutputTests(unittest.TestCase):
    def test_menu_has_options_and_excludes_hidden_combat(self):
        raw = menu()
        self.assertEqual(observation_details(raw)['pause_menu'], raw['pause_menu'])
        for mutate in (lambda r: r.update(player=observation()['player']),
                       lambda r: r.pop('pause_menu'),
                       lambda r: r['available_actions'].append('end_turn'),
                       lambda r: r['pause_menu']['options'][0].update(id='settings'),
                       lambda r: [option.update(enabled=False) for option in r['pause_menu']['options']]):
            bad = copy.deepcopy(raw)
            mutate(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                observation_details(bad)

    def test_pause_confirmation_is_distinct_from_trial_confirmation(self):
        raw = trial_confirmation()
        raw.update(scene='combat', event=None)
        raw['confirmation']['source'] = 'pause_menu'
        self.assertEqual(observation_details(raw)['confirmation']['source'], 'pause_menu')
        del raw['confirmation']['source']
        with self.assertRaises(ValueError):
            observation_details(raw)


class PauseMenuSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_open_requires_observation_and_authorizes_next_menu_action(self):
        class Game:
            def call(self, operation, expected_state=None, arguments=None, response_options=None):
                self.calls.append((operation, expected_state, arguments))
                raw = menu() if operation == 'open_pause_menu' else observation()
                if operation != 'open_pause_menu':
                    raw.update(snapshot_id='room', available_actions=['open_pause_menu'])
                if operation != 'get_state':
                    raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                return {'ok': True, 'state': raw}
            calls = []

        game = Game()
        tools = GameTools(game)
        self.assertEqual((await tools.open_pause_menu())['error']['code'], 'observation_required')
        await tools.get_observation()
        result = await tools.open_pause_menu()
        self.assertEqual(result['available_actions'], ['pause_menu_option'])
        invalid = await tools.pause_menu_option({'option_id': 'settings'})
        self.assertEqual(invalid['error']['code'], 'invalid_request')
        result = await tools.pause_menu_option({'option_id': 'resume'})
        self.assertEqual(result['available_actions'], ['open_pause_menu'])
        self.assertEqual(game.calls[-1], ('pause_menu_option', 'pause', {'option_id': 'resume'}))
