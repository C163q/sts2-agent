import copy
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_compendium import directory


def lab(in_run=False):
    raw = directory(in_run)
    raw.pop('compendium')
    raw['screen']['view'] = 'potion_lab'
    raw['available_actions'] = ['compendium_option', 'inspect_compendium']
    raw['potion_lab'] = {
        'status': 'visible', 'options': [{'id': 'back', 'text': 'Back', 'enabled': True}],
        'common': [{'id': 0, 'status': 'unknown'}, {'id': 1, 'name': 'Block Potion'}],
        'uncommon': [{'id': 2, 'status': 'locked'}],
        'rare': [{'id': 3, 'name': 'Rare Potion', 'character': 'The Silent'}], 'special': [],
    }
    return raw


class Client:
    def __init__(self):
        self.calls = []
        self.page = directory(True)
        self.page['compendium']['sections'].append(
            {'id': 'potion_lab', 'text': 'Potion Lab', 'description': 'Potions', 'enabled': True})
        self.page['compendium']['options'].insert(0, {'id': 'potion_lab', 'text': 'Potion Lab', 'enabled': True})

    def call(self, operation, expected_state=None, arguments=None, response_options=None):
        self.calls.append((operation, expected_state, arguments))
        if operation == 'compendium_option':
            self.page = lab(True) if arguments['option_id'] == 'potion_lab' else directory(True)
        raw = copy.deepcopy(self.page)
        if operation == 'compendium_option':
            raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
        if operation == 'inspect_compendium':
            raw['potions'] = []
            for group in ('common', 'uncommon', 'rare', 'special'):
                for item in raw['potion_lab'][group]:
                    row = {**item, 'category': group}
                    if not arguments:
                        hidden = 'status' in row
                        row['description'] = None if hidden else 'Gain Block.'
                        row['hover_tips'] = [{'title': row.get('status', 'Block').title(), 'description': 'Tip.'}]
                    raw['potions'].append(row)
        return {'ok': True, 'state': raw}


class LabTests(unittest.IsolatedAsyncioTestCase):
    async def test_compact_entry_and_summary_then_details_and_return_in_run(self):
        game = Client()
        tools = GameTools(game)
        await tools.get_observation()
        opened = await tools.compendium_option({'option_id': 'potion_lab'})
        summary = await tools.get_observation({'preset': 'summary'})
        self.assertEqual(opened['potion_lab'], summary['potion_lab'])
        self.assertEqual(summary['potion_lab']['categories'], {'common': 2, 'uncommon': 1, 'rare': 1, 'special': 0})
        self.assertNotIn('common', summary['potion_lab'])
        self.assertEqual((await tools.get_observation())['potion_lab'], lab(True)['potion_lab'])
        result = await tools.inspect_compendium({'categories': ['rare', 'common', 'common'], 'ids': [3, 1, 2, 1]})
        self.assertEqual([p['id'] for p in result['potions']], [1, 3])
        self.assertEqual(result['hover_tips'], [{'title': 'Block', 'description': 'Tip.', 'ids': [1, 3]}])
        self.assertEqual(result['potions'][1]['character'], 'The Silent')
        self.assertNotIn('errors', result)
        self.assertIsNone(game.calls[-1][2])
        self.assertIn('compendium', await tools.compendium_option({'option_id': 'back'}))

    async def test_filters_and_unknown_tips(self):
        game = Client()
        game.page = lab()
        tools = GameTools(game)
        summary = await tools.inspect_compendium({'preset': 'summary', 'categories': ['uncommon']})
        self.assertEqual(summary['potions'], [{'id': 2, 'category': 'uncommon', 'status': 'locked'}])
        self.assertNotIn('hover_tips', summary)
        self.assertEqual(game.calls[-1][2], {'level': 'summary'})
        self.assertEqual((await tools.inspect_compendium({'ids': []}))['potions'], [])
        self.assertEqual((await tools.inspect_compendium({'categories': []}))['hover_tips'], [])
        result = await tools.inspect_compendium({'ids': [0, 99], 'categories': ['common', 'missing']})
        self.assertEqual(result['potions'], [{'id': 0, 'category': 'common', 'status': 'unknown'}])
        self.assertEqual(result['hover_tips'], [{'title': 'Unknown', 'description': 'Tip.', 'ids': [0]}])
        self.assertEqual(len(result['errors']), 2)
        self.assertEqual(len((await tools.inspect_compendium({'categories': None}))['potions']), 4)

    async def test_all_entries_validated_before_filtering_and_granting_permission(self):
        class Malformed(Client):
            def call(self, *args, **kwargs):
                response = super().call(*args, **kwargs)
                response['state']['potions'][-1]['id'] = 0
                return response

        client = Malformed()
        client.page = lab()
        tools = GameTools(client)
        tools.snapshot_id = 'before'
        for args in ({'categories': ['common']}, {'preset': 'summary', 'ids': []}):
            result = await tools.inspect_compendium(args)
            self.assertEqual(result['error']['code'], 'transport_error')
            self.assertIsNone(tools.snapshot_id)

    def test_lab_loading_and_non_lab_inspection(self):
        raw = lab(True)
        raw.update(available_actions=[], potion_lab={'status': 'not_ready', 'options': []})
        self.assertEqual(decode_success('get_state', raw)['notes']['presentation']['sources'], ['potion_lab'])
        raw.update(potions=[], screen={'status': 'covered', 'view': 'pause_menu'})
        with self.assertRaises(ValueError):
            decode_success('inspect_compendium', raw)

    def test_hidden_identity_and_malformed_page_are_rejected(self):
        for mutate in (lambda s: s['potion_lab']['common'][0].update(name='Secret'),
                       lambda s: s['potion_lab']['rare'][0].update(id=1),
                       lambda s: s['potion_lab'].pop('special'),
                       lambda s: s['available_actions'].remove('inspect_compendium'),
                       lambda s: s.update(compendium=directory(False)['compendium'])):
            raw = lab()
            mutate(raw)
            with self.assertRaises(ValueError):
                observation_details(raw)
