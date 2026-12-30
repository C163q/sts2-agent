import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_compendium import directory


def history(in_run=False, full=False):
    raw = directory(in_run)
    raw.pop('compendium')
    raw['screen']['view'] = 'run_history'
    raw['available_actions'] += ['inspect_run_result', 'inspect_card_detail', 'inspect_relic_detail']
    raw['snapshot_id'] = 'history'
    page = raw['run_history'] = {
        'status': 'visible', 'options': [{'id': 'older', 'text': 'Older', 'enabled': True},
                                        {'id': 'back', 'text': 'Back', 'enabled': True}],
        'date': 'December 1, 2026, 3:00 PM', 'seed': 'TEST', 'duration': '03:15', 'mode': 'Singleplayer: Standard',
        'build': 'v0.111.1', 'outcome': 'run_lost', 'quote': 'Defeat', 'floor': 2, 'hp': '0/80', 'gold': 15, 'ascension': None,
        'players': [{'index': 0, 'character': 'The Ironclad', 'selected': True, 'enabled': True}],
        'cards': [{'id': 'card:0', 'name': 'Strike', 'count': 5, 'enabled': True}],
        'relics': [{'name': 'Burning Blood', 'enabled': True}], 'potions': [None], 'badges': [],
        'deck_header': 'Cards (5): 5 Starter', 'relics_header': 'Relics (1): 1 Starter',
        'acts': [{'name': 'Overgrowth', 'floors': [{'floor': 1, 'icon': 'ancient'}, {'floor': 2, 'icon': 'monster'}]}],
    }
    if full:
        for point in page['acts'][0]['floors']:
            point['details'] = dict(room='Enemy', stats='0/80 HP 15 Gold', actions=['2 Turns'], rewards=[], skipped=[])
        page['cards'][0]['obtained_on'] = [1]
        page['relics'][0].update(obtained_on=[1], description='Heal.', hover_tips=[])
        page['players'][0]['hover_tips'] = []
    return raw


class RunHistoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_both_entries_paging_and_floor_filter(self):
        for in_run in (False, True):
            calls = []
            class Game:
                def call(self, operation, expected_state=None, arguments=None, response_options=None):
                    calls.append((operation, expected_state, arguments))
                    raw = history(in_run, operation == 'inspect_run_result')
                    if operation == 'compendium_option':
                        if arguments.get('option_id') == 'back':
                            raw = directory(in_run)
                        raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                    return {'ok': True, 'state': raw}

            tools = GameTools(Game())
            tools.snapshot_id = 'book'
            opened = await tools.compendium_option({'option_id': 'run_history'})
            page = opened['run_history']
            self.assertEqual(page['card_count'], 5)
            self.assertEqual(page['outcome'], 'run_lost')
            self.assertNotIn('cards', page)
            self.assertEqual((await tools.get_observation({'preset': 'summary'}))['run_history'], page)
            visible = (await tools.get_observation())['run_history']
            self.assertNotIn('details', visible['acts'][0]['floors'][0])
            self.assertNotIn('obtained_on', visible['cards'][0])
            result = await tools.inspect_run_result({'floors': [2, 9, 2]})
            self.assertEqual(result['errors'][0]['floors'], [9])
            self.assertEqual(result['run_history']['acts'][0]['floors'], history(full=True)['run_history']['acts'][0]['floors'][1:])
            self.assertEqual(calls[-1], ('inspect_run_result', None, None))
            full = await tools.inspect_run_result()
            self.assertEqual(full['run_history']['cards'][0]['obtained_on'], [1])
            self.assertIn('description', full['run_history']['relics'][0])
            for args in ({'option_id': 'older'}, {'option_id': 'newer'}, {'player_index': 1}):
                self.assertIn('run_history', await tools.compendium_option(args))
                self.assertEqual(calls[-1], ('compendium_option', 'history', args))
            self.assertIn('compendium', await tools.compendium_option({'option_id': 'back'}))

    def test_unavailable_record_exposes_only_navigation(self):
        raw = history()
        raw['available_actions'] = ['compendium_option']
        page = raw['run_history'] = dict(status='visible', out_of_date=True, options=raw['run_history']['options'])
        self.assertEqual(observation_details(raw)['run_history'], page)
        page['seed'] = 'Previous page'
        with self.assertRaises(ValueError):
            observation_details(raw)
        raw.update(available_actions=[], run_history=dict(status='not_ready', options=[]))
        raw['screen']['status'] = 'not_ready'
        self.assertEqual(decode_success('get_state', raw)['notes']['presentation']['sources'], ['run_history'])

    def test_reject_invalid_history(self):
        for change in (lambda p: p['players'][0].update(selected=False),
                       lambda p: p['cards'][0].update(count=True),
                       lambda p: p['cards'][0].update(id='deck:3'),
                       lambda p: p['acts'][0]['floors'][0].update(floor=2),
                       lambda p: p['options'][0].update(id='statistics')):
            raw = history(True)
            change(raw['run_history'])
            with self.subTest(change=change), self.assertRaises(ValueError):
                observation_details(raw)
        raw = history(full=True)
        raw['run_history']['acts'][0]['floors'][0]['details']['actions'] = [False]
        with self.assertRaises(ValueError):
            decode_success('inspect_run_result', raw)
