import json
import unittest

from sts2_mcp.game_tools import GameTools
from sts2_mcp.output.response_pipeline import decode_success
from sts2_mcp.request_arguments import normalize_request
from sts2_mcp.tool_registry import TOOLS
from tests.python.test_output_boundaries import observation
from tests.python.test_tool_contracts import DATA, ContractReply


def detail_state():
    state = observation()
    state.update(snapshot_id='detail-token', screen={'status': 'covered', 'view': 'card_detail'},
                 player=None, enemies=None, allies=None, turn=None, buttons=None, top_bar=None,
                 available_actions=['inspect_card_detail', 'close_card_view'],
                 card_detail={'status': 'visible', 'card': {
                     'name': 'Strike', 'type': 'Attack', 'energy_cost': '1', 'star_cost': None,
                     'description': 'Deal 6 damage.', 'hover_tips': [{'title': 'Damage', 'description': 'Lose HP.'}]},
                     'view_upgrades': False, 'can_view_upgrades': True, 'can_previous': False, 'can_next': True})
    return state


class CardDetailTests(unittest.IsolatedAsyncioTestCase):
    def test_open_controls_and_read_have_distinct_argument_shapes(self):
        spec = TOOLS['inspect_card_detail']
        for arguments in ({'card_id': 3}, {'card_id': 'deck:2'}, {'card_id': 'card:1'},
                          {'item_id': 0}, {'view_upgrades': False}, {'direction': 'next'}):
            request = normalize_request(spec, arguments)
            self.assertEqual(request.native_arguments, arguments)
            self.assertTrue(request.requires_permission)
        self.assertFalse(normalize_request(spec, {}).requires_permission)
        for arguments in ({'card_id': True}, {'card_id': 'deck:01'}, {'item_id': -1},
                          {'direction': 'right'}, {'card_id': 1, 'item_id': 3},
                          {'direction': 'previous', 'view_upgrades': False}):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                normalize_request(spec, arguments)

    def test_observation_projections_keep_only_the_exposed_card_face(self):
        for preset in ('full', 'default', 'summary', 'actions_only', 'top_bar'):
            with self.subTest(preset=preset):
                request = normalize_request(TOOLS['get_observation'], {'preset': preset})
                result = request.project(decode_success('get_state', detail_state()))
                self.assertEqual(result['screen'], {'status': 'covered', 'view': 'card_detail'})
                if preset in ('actions_only', 'top_bar'):
                    self.assertNotIn('card_detail', result)
                    continue
                card = result['card_detail']['card']
                self.assertEqual(card['name'], 'Strike')
                self.assertNotIn('description', card)
                self.assertNotIn('hover_tips', card)
                self.assertEqual('star_cost' in card, preset == 'full')

    def test_rejects_detail_with_a_conflicting_view_or_underlying_actions(self):
        for fields in ({'available_actions': ['play_card']}, {'screen': {'status': 'visible'}},
                       {'card_detail': None}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                decode_success('get_state', detail_state() | fields)

    def test_opening_animation_preserves_presentation_note(self):
        state = detail_state()
        state['card_detail'].update(status='not_ready', card=None, view_upgrades=None,
                                    can_view_upgrades=False, can_next=False)
        state['available_actions'] = []
        request = normalize_request(TOOLS['get_observation'], {'preset': 'actions_only'})
        result = request.project(decode_success('get_state', state))
        self.assertEqual(result['notes']['presentation']['sources'], ['card_detail'])

    def test_detail_over_deck_keeps_a_covered_divination_marker(self):
        source = json.loads((DATA / 'states.json').read_text())['divination']
        hidden = dict.fromkeys(source['divination']) | {'status': 'covered'}
        hidden.pop('image', None)
        state = detail_state() | {'scene': 'event', 'event': source['event'], 'divination': hidden}
        observed = decode_success('get_state', state)
        self.assertEqual(observed['divination']['status'], 'covered')
        self.assertIsNone(observed['divination']['grid'])

    async def test_detail_reads_body_and_view_change_refreshes_permission(self):
        client = ContractReply(detail_state())
        tools = GameTools(client)
        rejected = await tools.inspect_card_detail({'view_upgrades': True})
        self.assertEqual(rejected['error']['code'], 'observation_required')
        self.assertEqual(client.calls, [])
        result = await tools.inspect_card_detail()
        self.assertEqual(result['card_detail']['card']['description'], 'Deal 6 damage.')
        client.state['card_detail']['view_upgrades'] = True
        client.state['snapshot_id'] = 'new-token'
        result = await tools.inspect_card_detail({'view_upgrades': True})
        self.assertTrue(result['card_detail']['view_upgrades'])
        self.assertEqual(client.calls[-1]['expected_state'], 'detail-token')
        self.assertEqual(tools.snapshot_id, 'new-token')
