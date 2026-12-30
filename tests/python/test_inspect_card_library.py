import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.observation_details import observation_details
from sts2_mcp.output.response_pipeline import decode_success
from tests.python.test_compendium import directory


def library(in_run=False, full=False):
    raw = directory(in_run)
    raw.pop('compendium')
    raw['screen']['view'] = 'card_library'
    raw['snapshot_id'] = 'library'
    raw['available_actions'] += ['inspect_card_library', 'inspect_card_detail', 'inspect_ui']
    page = raw['card_library'] = {
        'status': 'visible', 'options': [{'id': 'back', 'text': 'Back', 'enabled': True}],
        'pools': ['ironclad', 'colorless', 'ancients', 'misc'], 'pool': 'ironclad',
        'types': [], 'costs': [], 'rarities': [], 'rarities_enabled': True,
        'sort': {'by': 'rarity', 'descending': False}, 'search': '', 'search_language': 'eng',
        'view_stats': True, 'view_upgrades': False, 'multiplayer_cards': True, 'count': 3,
        'cards': [
            {'id': 0, 'name': 'Bash', 'type': 'Attack', 'rarity': 'basic', 'visual_card_pool': 'Ironclad',
             'energy_cost': '2', 'star_cost': None, 'victories': 7},
            {'id': 1, 'name': 'Unknown', 'type': 'Skill', 'status': 'unknown', 'energy_cost': '?', 'victories': 0},
            {'id': 2, 'name': 'Locked', 'type': 'Power', 'status': 'locked', 'energy_cost': '?', 'victories': 0},
        ],
    }
    if full:
        page['cards'][0].update(description='Deal 8 damage.', hover_tips=[{'title': 'Vulnerable', 'description': 'More damage.'}])
        for card in page['cards'][1:]:
            card.update(description='???', hover_tips=[])
    return raw


class Client:
    def __init__(self, in_run):
        self.in_run = in_run
        self.calls = []

    def call(self, operation, expected_state=None, arguments=None, response_options=None):
        self.calls.append((operation, expected_state, arguments))
        raw = library(self.in_run, operation == 'inspect_card_library')
        if operation == 'compendium_option':
            if arguments['option_id'] == 'back':
                raw = directory(self.in_run)
            raw['transition'] = {'complete': True, 'stop_reason': 'action_completed', 'events': []}
        return {'ok': True, 'state': raw}


class CardLibraryTests(unittest.IsolatedAsyncioTestCase):
    async def test_open_and_inspect(self):
        for in_run in (False, True):
            client = Client(in_run)
            tools = GameTools(client)
            tools.snapshot_id = 'book'
            receipt = await tools.compendium_option({'option_id': 'card_library'})
            page = receipt['card_library']
            self.assertEqual(page['count'], 3)
            self.assertNotIn('cards', page)
            self.assertEqual(tools.snapshot_id, 'library')
            self.assertEqual((await tools.get_observation({'preset': 'summary'}))['card_library'], page)
            faces = (await tools.get_observation())['card_library']['cards']
            self.assertNotIn('description', faces[0])
            self.assertEqual(faces[1]['status'], 'unknown')
            selected = await tools.inspect_card_library({'card_ids': [0, 4]})
            self.assertEqual(client.calls[-1], ('inspect_card_library', None, None))
            self.assertEqual(selected['cards'][0]['victories'], 7)
            self.assertEqual(selected['hover_tips'][0]['card_ids'], [0])
            self.assertEqual(selected['errors'][0]['card_ids'], [4])
            controls = dict(pool='ironclad', types=[], costs=['0', '3+', 'x'], search='', view_stats=True,
                            sort_by='cost', descending=True, view_upgrades=False, multiplayer_cards=True)
            compact = await tools.inspect_card_library({**controls, 'preset': 'summary', 'card_ids': [2, 1]})
            self.assertEqual(client.calls[-1], ('inspect_card_library', 'library', controls))
            self.assertEqual(compact['cards'], faces[1:])
            self.assertNotIn('hover_tips', compact)
            self.assertEqual((await tools.inspect_card_library({'card_ids': []}))['cards'], [])
            self.assertIn('compendium', await tools.compendium_option({'option_id': 'back'}))

    async def test_reject_bad_controls_before_submission(self):
        client = Client(False)
        tools = GameTools(client)
        self.assertEqual((await tools.inspect_card_library({'search': 'Bash'}))['error']['code'], 'observation_required')
        for args in ({'types': ['curse']}, {'rarities': ['basic']}, {'costs': [1]}, {'descending': True},
                     {'search': 'x\ny'}, {'view_stats': 0}, {'card_ids': [False]}, {'sort_by': 'obtained'}):
            with self.subTest(args=args):
                self.assertEqual((await tools.inspect_card_library(args))['error']['code'], 'invalid_request')
        self.assertEqual(client.calls, [])

    def test_concealed_and_inconsistent_data(self):
        for mutate in (lambda p: p['cards'][1].update(name='Secret'),
                       lambda p: p['cards'][2].update(energy_cost='0'),
                       lambda p: p['cards'][1].update(rarity='rare'),
                       lambda p: p.update(count=0), lambda p: p.update(view_stats=False),
                       lambda p: p.update(pool='silent'), lambda p: p['cards'][0].update(victories=False)):
            raw = library()
            mutate(raw['card_library'])
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                observation_details(raw)
        raw = library(full=True)
        raw['card_library']['cards'][1].update(description='Hidden')
        with self.assertRaises(ValueError):
            decode_success('inspect_card_library', raw)

    def test_empty_and_updating(self):
        raw = library(True)
        raw['available_actions'].remove('inspect_card_detail')
        raw['card_library'].update(cards=[], count=0, search='No matches')
        self.assertEqual(observation_details(raw)['card_library']['cards'], [])
        raw.update(available_actions=[], card_library={'status': 'not_ready', 'options': []})
        self.assertEqual(decode_success('get_state', raw)['notes']['presentation']['sources'], ['card_library'])
