import copy
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from tests.python.test_output_boundaries import observation


def character_screen(selected='a_future_character'):
    raw = observation()
    raw.update(
        snapshot_id=selected, scene='main_menu', screen={'status': 'visible', 'view': 'character_select'},
        turn=None, player=None, enemies=None, top_bar=None, buttons=None, selection=None,
        available_actions=['select_character', 'adjust_ascension', 'character_select_option'],
        character_select={
            'status': 'visible', 'selected_id': selected,
            'characters': [
                {'id': 'locked:0', 'name': None, 'locked': True, 'enabled': True},
                {'id': 'a_future_character', 'name': 'A Future Character', 'locked': False, 'enabled': True},
                {'id': 'random', 'name': 'Random', 'locked': False, 'enabled': True},
            ],
            'details': None,
            'ascension': {'level': 1, 'title': 'Level One', 'description': 'A modifier.',
                          'can_increase': False, 'can_decrease': True},
            'options': [
                {'id': 'embark', 'enabled': True}, {'id': 'back', 'enabled': True},
            ],
        },
    )
    return raw


class CharacterSelectTests(unittest.TestCase):
    def test_observation_accepts_dynamic_characters_and_checks_control_consistency(self):
        raw = character_screen()
        self.assertEqual(observation_details(raw)['character_select'], raw['character_select'])
        for mutate in (
            lambda r: r.pop('character_select'),
            lambda r: r['character_select'].update(selected_id='missing'),
            lambda r: r['character_select'].update(selected_id='locked:0'),
            lambda r: r['character_select']['characters'][0].update(name='A hidden name'),
            lambda r: r['character_select']['ascension'].update(level=0),
            lambda r: r['available_actions'].append('end_turn'),
            lambda r: r['available_actions'].remove('adjust_ascension'),
        ):
            bad = copy.deepcopy(raw)
            mutate(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                observation_details(bad)


class CharacterSelectSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_repeat_is_sent_once_and_receipt_authorizes_the_next_action(self):
        class Game:
            calls = []

            def call(self, operation, expected_state=None, arguments=None, response_options=None):
                self.calls.append((operation, expected_state, arguments))
                raw = character_screen()
                level = 3 if arguments['direction'] == 'increase' else 2
                raw['snapshot_id'] = f'level-{level}'
                raw['character_select']['ascension'].update(level=level, can_increase=level < 3)
                raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                return {'ok': True, 'state': raw}

        game = Game()
        tools = GameTools(game)
        tools.snapshot_id = 'level-0'
        result = await tools.adjust_ascension({'direction': 'increase', 'repeat': 10, 'preset': 'full'})
        self.assertEqual(game.calls, [('adjust_ascension', 'level-0', {'direction': 'increase', 'repeat': 10})])
        self.assertEqual(result['character_select']['ascension']['level'], 3)
        await tools.adjust_ascension({'direction': 'decrease', 'repeat': 1})
        self.assertEqual(game.calls[-1], ('adjust_ascension', 'level-3', {'direction': 'decrease', 'repeat': 1}))

    async def test_invalid_repeat_is_rejected_before_submission(self):
        tools = GameTools(None)
        tools.snapshot_id = 'current'
        for repeat in (0, -1, 11, True, 1.5, '2', None):
            with self.subTest(repeat=repeat):
                result = await tools.adjust_ascension({'direction': 'increase', 'repeat': repeat})
                self.assertEqual(result['error']['code'], 'invalid_request')
                self.assertEqual(tools.snapshot_id, 'current')

    async def test_actions_chain_from_receipts(self):
        class Game:
            calls = []

            def call(self, operation, expected_state=None, arguments=None, response_options=None):
                self.calls.append((operation, expected_state, arguments))
                raw = character_screen('random' if operation != 'get_state' else 'a_future_character')
                if operation == 'adjust_ascension':
                    raw['character_select']['ascension'].update(level=0, can_decrease=False, can_increase=True)
                if operation != 'get_state':
                    raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                return {'ok': True, 'state': raw}

        game = Game()
        tools = GameTools(game)
        await tools.get_observation()
        selected = await tools.select_character({'character_id': 'random'})
        self.assertEqual(selected['character_select']['selected_id'], 'random')
        changed = await tools.adjust_ascension({'direction': 'decrease'})
        self.assertEqual(changed['character_select']['ascension']['level'], 0)
        self.assertEqual(game.calls[-1], ('adjust_ascension', 'random', {'direction': 'decrease'}))
