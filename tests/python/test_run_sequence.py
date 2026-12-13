import asyncio
import json
import threading
import unittest

import anyio

from sts2_mcp.game_tools import GameTools
from sts2_mcp.mcp_server import tool_result
from sts2_mcp.tool_registry import NATIVE_TOOLS
from tests.python.test_action_observations import Client
from tests.python.test_divination import DivinationClient
from tests.python.test_play_cards import batch


PLAY = {'name': 'play_cards', 'arguments': {'cards': [{'card_id': 7, 'target_id': 3}]}}
END = {'name': 'end_turn'}
OBSERVE = {'name': 'get_observation', 'arguments': {'preset': 'actions_only'}}


class SequenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_request_chains_permissions_and_preserves_each_preset(self):
        self.assertNotIn('run_sequence', NATIVE_TOOLS)
        client = Client()
        client.mutate_reply = lambda state: state.update(card_plays=batch()) if client.calls[-1][0] == 'play_cards' else None
        tools = GameTools(client)
        result = await tools.run_sequence({'calls': [OBSERVE, PLAY, END]})
        self.assertEqual(result['stop_reason'], 'completed')
        observed, played, ended = result['results']
        self.assertNotIn('player', observed)
        self.assertEqual(played['card_plays']['results'][0]['status'], 'played')
        self.assertNotIn('reason', played['card_plays']['results'][0])
        self.assertEqual(ended['transition']['stop_reason'], 'player_ready')
        self.assertEqual(client.calls, [('get_state', None, None), ('play_cards', 'state-1', PLAY['arguments']),
                                        ('end_turn', 'state-2', None)])
        self.assertEqual(tools.snapshot_id, 'state-3')

    async def test_preflight_rejects_whole_sequence_and_preserves_permission(self):
        client = Client()
        tools = GameTools(client)
        tools.snapshot_id = client.token
        for calls in ([], [END] * 17, [END, {'name': 'get_state'}], [END, {'name': 'run_sequence'}],
                      [END, {'name': 'capture_screenshot'}], [END, {'name': 'play_card', 'arguments': {}}],
                      [END, {'name': 'end_turn', 'arguments': None}], [END, {'name': 'end_turn', 'bad': 1}],
                      [END, {'name': 'play_cards', 'arguments': {'cards': [{'card_id': 0}] * 2}}]):
            with self.subTest(calls=calls):
                result = await tools.run_sequence({'calls': calls})
                self.assertEqual(result['error']['code'], 'invalid_request')
                self.assertEqual(client.calls, [])
                self.assertEqual(tools.snapshot_id, client.token)

    async def test_partial_batch_or_choice_does_not_end_turn(self):
        for status, reason, stop in [('not_played', 'player_ready', 'card_not_played'),
                                     ('not_submitted', 'player_ready', 'card_not_played'),
                                     ('resolving', 'choice_required', 'choice_required'),
                                     ('played', 'combat_won', 'combat_won')]:
            with self.subTest(status=status, reason=reason):
                client = Client()
                client.reason = reason
                receipt = batch(status, 'Canceled' if status.startswith('not_') else None)
                client.mutate_reply = lambda state: state.update(card_plays=receipt)
                tools = GameTools(client)
                tools.snapshot_id = client.token
                result = await tools.run_sequence({'calls': [PLAY, END]})
                self.assertEqual(result['stop_reason'], stop)
                self.assertEqual(len(result['results']), 1)
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(tools.snapshot_id, None if reason == 'combat_won' else client.token)

    async def test_error_keeps_previous_results_and_stops_before_later_calls(self):
        client = Client()
        tools = GameTools(client)
        first = await tools.run_sequence({'calls': [END, OBSERVE]})
        self.assertEqual(first['error']['code'], 'observation_required')
        self.assertEqual(client.calls, [])
        client.reply_error = 'stale_state'
        result = await tools.run_sequence({'calls': [OBSERVE, END, OBSERVE]})
        self.assertEqual(result['error']['code'], 'stale_state')
        self.assertTrue(tool_result(result).isError)
        self.assertEqual(result['failed_index'], 1)
        self.assertEqual(len(result['results']), 1)
        self.assertEqual(len(client.calls), 2)
        self.assertIsNone(tools.snapshot_id)

    async def test_incomplete_transition_and_unknown_outcome_stop_even_before_a_read(self):
        client = Client()
        tools = GameTools(client)
        client.complete = False
        result = await tools.run_sequence({'calls': [OBSERVE, END, OBSERVE]})
        self.assertEqual(result['stop_reason'], 'incomplete')
        self.assertEqual(len(client.calls), 2)
        self.assertIsNone(tools.snapshot_id)
        client.reply_error = TimeoutError()
        result = await tools.run_sequence({'calls': [OBSERVE, END, OBSERVE]})
        self.assertEqual(result['error']['outcome'], 'unknown')
        self.assertEqual(result['failed_index'], 1)
        self.assertEqual(len(client.calls), 4)
        self.assertIsNone(tools.snapshot_id)

    async def test_image_blocks_follow_results_without_embedding_bytes_in_json(self):
        tools = GameTools(DivinationClient())
        image = {'name': 'inspect_event', 'arguments': {'include_image': True}}
        result = tool_result(await tools.run_sequence({'calls': [image, image]}))
        self.assertEqual([block.type for block in result.content], ['text', 'image', 'image'])
        self.assertEqual(json.loads(result.content[0].text), result.structuredContent)
        self.assertNotIn('png_base64', result.content[0].text)

    async def test_other_requests_cannot_interleave_or_borrow_permission(self):
        tools, started, release = self.blocked_action()
        task = asyncio.create_task(tools.run_sequence({'calls': [END, END]}))
        self.assertTrue(await asyncio.to_thread(started.wait, 2))
        queued = asyncio.create_task(tools.end_turn())
        await asyncio.sleep(0)
        release.set()
        self.assertEqual((await task)['stop_reason'], 'completed')
        self.assertEqual((await queued)['error']['code'], 'observation_required')
        self.assertEqual([token for _, token, _ in tools.client.calls], ['state-1', 'state-2'])

    def blocked_action(self):
        client = Client()
        tools = GameTools(client)
        tools.snapshot_id = client.token
        started, release = threading.Event(), threading.Event()

        def block_first(state):
            started.set()
            release.wait(3)

        client.mutate_reply = block_first
        return tools, started, release

    async def test_cancellation_clears_permission_and_skips_remaining_calls(self):
        tools, started, release = self.blocked_action()
        async with anyio.create_task_group() as group:
            group.start_soon(tools.run_sequence, {'calls': [END, END]})
            self.assertTrue(await asyncio.to_thread(started.wait, 2))
            group.cancel_scope.cancel()
            release.set()
        self.assertEqual(len(tools.client.calls), 1)
        self.assertIsNone(tools.snapshot_id)
