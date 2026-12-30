import copy
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_compendium import directory


def bestiary(in_run=False, stats=False):
    raw = directory(in_run)
    raw.pop('compendium')
    raw['screen']['view'] = 'bestiary'
    raw['available_actions'] = ['compendium_option', 'inspect_compendium']
    page = raw['bestiary'] = {
        'status': 'visible', 'notice': 'Under Construction',
        'options': [{'id': 'back', 'text': 'Back', 'enabled': True}],
        'entries': [
            {'id': 0, 'category': 'overgrowth', 'status': 'unknown'},
            {'id': 1, 'category': 'overgrowth', 'rank': 'normal', 'enabled': True, 'name': 'Leaf Slime (M)'},
            {'id': 2, 'category': 'hive', 'rank': 'elite', 'enabled': True, 'name': 'The Decimillipede'},
        ],
        'selected_id': 1,
    }
    if stats:
        page['options'].append({'id': 'view_actions', 'text': 'View Actions', 'enabled': True})
        page.update(mode='stats', stats={
            'character_id': 'all', 'encounters': 7, 'kills': 3, 'deaths': 4, 'win_rate': '42.9%', 'quote': None,
            'filters': [{'id': 'all', 'enabled': True}, {'id': 'silent', 'enabled': True},
                        {'id': 'defect', 'enabled': False}],
        })
    else:
        page['options'].append({'id': 'view_stats', 'text': 'View Stats', 'enabled': True})
        page.update(mode='actions', moves=['Clump Shot', 'Sticky Shot', 'Hurt', 'Die'])
    return raw


class Client:
    def __init__(self, in_run):
        self.in_run = in_run
        self.page = directory(in_run)
        self.calls = []

    def call(self, operation, expected_state=None, arguments=None, response_options=None):
        self.calls.append((operation, expected_state, arguments))
        if operation == 'compendium_option':
            option = arguments.get('option_id')
            if option == 'back':
                self.page = directory(self.in_run)
            elif option:
                self.page = bestiary(self.in_run, stats=option == 'view_stats')
            elif 'character_id' in arguments:
                self.page['bestiary']['stats'].update(character_id='silent', encounters=2, kills=0, deaths=2,
                                                     win_rate='0%', quote='This creature is yet to be hunted...')
            else:
                self.page['bestiary']['selected_id'] = arguments['entry_id']
            self.page['snapshot_id'] = str(len(self.calls))
        raw = copy.deepcopy(self.page)
        if operation == 'compendium_option':
            raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
        elif operation == 'inspect_compendium':
            raw['entries'] = raw.pop('bestiary')['entries']
        return {'ok': True, 'state': raw}


class BestiaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_both_sources_receipts_and_filters(self):
        for in_run in (False, True):
            client = Client(in_run)
            tools = GameTools(client)
            await tools.get_observation()
            receipt = await tools.compendium_option({'option_id': 'bestiary'})
            summary = receipt['bestiary']
            self.assertNotIn('entries', summary)
            self.assertEqual(summary['categories'], {'overgrowth': 2, 'hive': 1})
            self.assertEqual(summary['selected']['id'], 1)
            self.assertEqual((await tools.get_observation({'preset': 'summary'}))['bestiary'], summary)
            self.assertEqual((await tools.get_observation())['bestiary'], bestiary(in_run)['bestiary'])
            match = await tools.inspect_compendium({'categories': ['hive', 'missing'], 'ids': [2, 0, 99]})
            self.assertEqual(match['entries'], bestiary()['bestiary']['entries'][2:])
            self.assertNotIn('hover_tips', match)
            self.assertEqual([e['code'] for e in match['errors']], ['unknown_categories', 'ids_out_of_range'])
            hidden = await tools.inspect_compendium({'preset': 'summary', 'ids': [0]})
            self.assertEqual(hidden['entries'], [{'id': 0, 'category': 'overgrowth', 'status': 'unknown'}])
            stats = await tools.compendium_option({'option_id': 'view_stats'})
            self.assertEqual(stats['bestiary']['stats']['win_rate'], '42.9%')
            self.assertNotIn('moves', stats['bestiary'])
            previous = tools.snapshot_id
            filtered = await tools.compendium_option({'character_id': 'silent'})
            self.assertEqual(client.calls[-1], ('compendium_option', previous, {'character_id': 'silent'}))
            self.assertEqual(filtered['bestiary']['stats']['kills'], 0)
            self.assertIn('quote', filtered['bestiary']['stats'])
            selected = await tools.compendium_option({'entry_id': 2})
            self.assertEqual(selected['bestiary']['selected']['name'], 'The Decimillipede')
            self.assertIn('compendium', await tools.compendium_option({'option_id': 'back'}))

    async def test_one_control_and_no_move_playback(self):
        client = Client(False)
        tools = GameTools(client)
        for args in ({}, {'entry_id': True}, {'entry_id': -1}, {'entry_id': 1, 'character_id': 'silent'},
                     {'character_id': ''}, {'move_id': 1}, {'option_id': 'attack'}):
            self.assertEqual((await tools.compendium_option(args))['error']['code'], 'invalid_request')
        self.assertFalse(client.calls)

    async def test_bad_hidden_row_rejected_even_when_filtered_out(self):
        client = Client(True)
        client.page = bestiary(True)
        client.page['bestiary']['entries'][0]['name'] = 'Secret'
        tools = GameTools(client)
        tools.snapshot_id = 'before'
        result = await tools.inspect_compendium({'categories': ['hive']})
        self.assertEqual(result['error']['code'], 'transport_error')
        self.assertIsNone(tools.snapshot_id)

    def test_native_filter_can_remain_selected_after_switching_monsters_in_actions(self):
        raw = bestiary(stats=True)
        raw['bestiary']['stats'].update(character_id='defect', encounters=0, kills=0, deaths=0, win_rate='--%')
        stats = observation_details(raw)['bestiary']['stats']
        self.assertFalse(stats['filters'][-1]['enabled'])
        self.assertEqual(stats['character_id'], 'defect')
        self.assertEqual(stats['win_rate'], '--%')

    def test_only_the_selected_panel_is_readable(self):
        for change in (lambda p: p.update(moves=['Attack']), lambda p: p.update(selected_id=0),
                       lambda p: p['stats'].update(character_id='other'), lambda p: p['stats'].update(quote='Hidden'),
                       lambda p: p['options'][1].update(id='view_stats'), lambda p: p['stats'].update(encounters=2)):
            raw = bestiary(stats=True)
            change(raw['bestiary'])
            with self.assertRaises(ValueError):
                observation_details(raw)
        raw = bestiary(True)
        raw.update(available_actions=[], bestiary={'status': 'not_ready', 'options': []})
        self.assertEqual(decode_success('get_state', raw)['notes']['presentation']['sources'], ['bestiary'])
