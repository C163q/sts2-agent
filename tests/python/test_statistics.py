import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_compendium import directory


def statistics(in_run=False):
    raw = directory(in_run)
    raw.pop('compendium')
    raw['screen']['view'] = 'statistics'
    raw['snapshot_id'] = 'stats'
    raw['available_actions'].append('inspect_ui')
    record = dict(playtime='03:30', wins=0, losses=1, best_streak=0, fastest_win=None, ascensions=None)
    raw['statistics'] = {
        'status': 'visible', 'options': [{'id': 'back', 'text': 'Back', 'enabled': True}],
        'overall': dict(record, achievements='0/1', epochs='1/??', cards_unlocked='5/10',
                        cards_discovered='20/100', monsters_slain=15, monsters_discovered='3/70',
                        relics_unlocked='0/25', relics_discovered='1/90', potions_unlocked='0/10',
                        potions_discovered=64, events_encountered='N/A', events_discovered='2/50'),
        'characters': [dict(record, name='The Ironclad', current_streak=0)],
    }
    return raw


class StatisticsTests(unittest.IsolatedAsyncioTestCase):
    async def test_both_entries_include_the_visible_records_and_allow_immediate_return(self):
        for in_run in (False, True):
            class Game:
                def call(self, operation, expected_state=None, arguments=None, response_options=None):
                    self.expected = expected_state
                    raw = statistics(in_run) if (arguments or {}).get('option_id') == 'statistics' else directory(in_run)
                    if operation == 'compendium_option':
                        raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
                    return {'ok': True, 'state': raw}

            game = Game()
            tools = GameTools(game)
            await tools.get_observation()
            opened = await tools.compendium_option({'option_id': 'statistics'})
            page = opened['statistics']
            self.assertEqual(page['overall']['epochs'], '1/??')
            self.assertNotIn('ascensions', page['overall'])
            self.assertNotIn('fastest_win', page['characters'][0])
            self.assertEqual(page['characters'][0]['wins'], 0)
            back = await tools.compendium_option({'option_id': 'back'})
            self.assertEqual(game.expected, 'stats')
            self.assertEqual(back['screen']['view'], 'compendium')

    def test_progress_and_visibility(self):
        raw = statistics(True)
        page = raw['statistics']
        page['overall'].update(ascensions='1/50', fastest_win='01:00')
        page['characters'][0].update(ascensions=1, fastest_win='01:00')
        self.assertEqual(observation_details(raw)['statistics'], page)
        raw.update(available_actions=[], statistics={'status': 'not_ready', 'options': []})
        self.assertEqual(decode_success('get_state', raw)['notes']['presentation']['sources'], ['statistics'])

    def test_reject_malformed_and_covered_data(self):
        for change in (
            lambda s: s['statistics']['overall'].update(wins=False),
            lambda s: s['statistics']['characters'][0].pop('playtime'),
            lambda s: s['statistics']['characters'][0].update(ascensions='1/50'),
            lambda s: s['statistics'].update(status='covered', options=[]) or s.update(available_actions=[]),
            lambda s: s['statistics']['options'][0].update(id='view_actions'),
            lambda s: s['available_actions'].append('inspect_compendium'),
            lambda s: s['screen'].update(view='compendium'),
        ):
            raw = statistics(True)
            change(raw)
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                observation_details(raw)
