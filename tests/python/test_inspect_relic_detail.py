import copy
import io
import json
import unittest
from unittest.mock import patch

from sts2_mcp import roundtrip_client

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_compendium import directory

DETAIL = 'inspect_relic_detail'


def collection(in_run=False):
    raw = directory(in_run)
    raw.pop('compendium')
    raw['screen']['view'] = 'relic_collection'
    raw['available_actions'] = ['compendium_option', 'inspect_compendium', DETAIL]
    raw['relic_collection'] = {
        'status': 'visible', 'options': [{'id': 'back', 'text': 'Back', 'enabled': True}],
        'starter': [{'id': 0, 'name': 'Burning Blood', 'row': 0}, {'id': 1, 'status': 'locked', 'row': 1}],
        'common': [], 'uncommon': [], 'rare': [], 'shop': [], 'event': [],
        'ancient': [{'id': 2, 'ancient': 'Neow', 'name': 'Golden Pearl'},
                    {'id': 3, 'ancient': '???', 'status': 'unknown'}],
    }
    return raw


def popup(in_run=False):
    raw = collection(in_run)
    raw.pop('relic_collection')
    raw.update(snapshot_id='popup', screen={'view': 'relic_detail', 'status': 'covered'},
               available_actions=[DETAIL], relic_detail={
                   'status': 'visible', 'can_previous': False, 'can_next': True,
                   'relic': {'name': 'Burning Blood', 'rarity': 'starter', 'description': 'Heal.', 'flavor': 'Text.'}})
    return raw


class Client:
    def __init__(self, in_run):
        self.in_run = in_run
        self.page = collection(in_run)
        self.calls = []

    def call(self, operation, expected_state=None, arguments=None, response_options=None):
        self.calls.append((operation, expected_state, arguments))
        args = arguments or {}
        if operation == DETAIL:
            if args.get('close'):
                self.page = collection(self.in_run)
            elif 'relic_id' in args:
                self.page = popup(self.in_run)
            elif args.get('direction') == 'next':
                self.page['snapshot_id'] = 'second'
                self.page['relic_detail'].update(can_previous=True, relic={'status': 'locked', 'description': 'Locked.'})
        raw = copy.deepcopy(self.page)
        if operation == DETAIL and 'relic_detail' in raw and 'name' in raw['relic_detail']['relic']:
            raw['relic_detail']['relic']['hover_tips'] = []
        if operation == 'inspect_compendium':
            raw['relics'] = []
            for category in ('starter', 'ancient'):
                for item in raw['relic_collection'][category]:
                    row = {**item, 'category': category}
                    if not arguments:
                        row.update(description=None if 'status' in row else 'Effect.',
                                   hover_tips=[{'title': 'Tip', 'description': 'Text.'}])
                    raw['relics'].append(row)
        return {'ok': True, 'state': raw}


class RelicTests(unittest.IsolatedAsyncioTestCase):
    async def test_filters_and_summary(self):
        game = GameTools(Client(True))
        page = (await game.get_observation({'preset': 'summary'}))['relic_collection']
        self.assertEqual(page['categories']['starter'], 2)
        self.assertEqual(page['ancients'], ['Neow', '???'])
        self.assertNotIn('starter', page)
        result = await game.inspect_compendium({'ids': [3, 2, 0], 'ancients': ['Neow', 'missing']})
        self.assertEqual([r['id'] for r in result['relics']], [2])
        self.assertEqual(result['hover_tips'], [{'title': 'Tip', 'description': 'Text.', 'ids': [2]}])
        self.assertEqual(result['errors'], [{'code': 'unknown_ancients', 'ancients': ['missing']}])
        summary = await game.inspect_compendium({'preset': 'summary', 'categories': ['ancient'], 'ancients': ['???']})
        self.assertEqual(summary['relics'], [{'id': 3, 'status': 'unknown', 'ancient': '???', 'category': 'ancient'}])
        self.assertNotIn('hover_tips', summary)
        self.assertEqual((await game.inspect_compendium({'ancients': []}))['relics'], [])

    async def test_open_page_and_return_with_permission(self):
        for in_run in (True, False):
            client = Client(in_run)
            tools = GameTools(client)
            self.assertEqual((await tools.inspect_relic_detail({'relic_id': 0}))['error']['code'], 'observation_required')
            await tools.get_observation()
            opened = await tools.inspect_relic_detail({'relic_id': 0})
            self.assertEqual(client.calls[-1], (DETAIL, 'book', {'relic_id': 0}))
            self.assertEqual(opened['relic_detail']['relic']['flavor'], 'Text.')
            self.assertNotIn('relic_collection', await tools.get_observation())
            summary = await tools.inspect_relic_detail({'preset': 'summary'})
            self.assertEqual(client.calls[-1], (DETAIL, None, None))
            self.assertEqual(summary['relic_detail']['relic'], {'name': 'Burning Blood', 'rarity': 'starter'})
            changed = await tools.inspect_relic_detail({'direction': 'next'})
            self.assertEqual(client.calls[-1][1], 'popup')
            self.assertEqual(changed['relic_detail']['relic'], {'status': 'locked', 'description': 'Locked.'})
            closed = await tools.inspect_relic_detail({'close': True})
            self.assertEqual(client.calls[-1][1], 'second')
            self.assertEqual(set(closed), {'scene', 'screen', 'available_actions'})
            self.assertEqual(tools.snapshot_id, 'book')

    async def test_control_validation(self):
        client = Client(False)
        tools = GameTools(client)
        for args in ({'close': False}, {'close': True, 'item_id': 0}, {'relic_index': True},
                     {'direction': 'first'}, {'relic_id': -1}, {'relic_index': 1, 'relic_id': 1}):
            self.assertEqual((await tools.inspect_relic_detail(args))['error']['code'], 'invalid_request')
        self.assertFalse(client.calls)

    def test_cli_forwards_one_control_and_snapshot(self):
        client = Client(False)
        for flags, expected in ((['--relic-id', '0'], {'relic_id': 0}),
                                (['--direction', 'next'], {'direction': 'next'}),
                                (['--close'], {'close': True})):
            argv = ['roundtrip_client', '--ipc-dir', '.', DETAIL, '--expected-state', 'token', *flags]
            with patch('sys.argv', argv), patch.object(roundtrip_client, 'Client', return_value=client), \
                    patch('sys.stdout', new_callable=io.StringIO) as output:
                roundtrip_client.main()
            self.assertEqual(client.calls[-1], (DETAIL, 'token', expected))
            self.assertEqual('relic_detail' in json.loads(output.getvalue()), '--close' not in flags)

    def test_hidden_and_covered_fields(self):
        for key in ('name', 'rarity', 'flavor', 'hover_tips'):
            raw = popup()
            raw['relic_detail']['relic'] = {'status': 'unknown', 'description': 'Unknown.', key: 'Hidden'}
            with self.assertRaises(ValueError):
                observation_details(raw)
        raw = collection()
        raw['relic_collection']['starter'][1]['character'] = 'Secret'
        with self.assertRaises(ValueError):
            observation_details(raw)
        raw = popup()
        raw['relic_detail'].update(status='not_ready', relic=None, can_next=False)
        raw['available_actions'] = []
        self.assertEqual(decode_success('get_state', raw)['notes']['presentation']['sources'], ['relic_detail'])
