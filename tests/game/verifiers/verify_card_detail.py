"""Exercise native card details and the observation and return paths over MCP stdio."""
from scripts._bootstrap import ROOT
import argparse
import asyncio
import json
from pathlib import Path
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sts2_mcp.roundtrip_client import Client
from tests.game.support.verification_runtime import ensure_run, ipc_directory


SCENARIOS = ('deck', 'shop', 'grid', 'reward', 'choose_one', 'combat_pile', 'bundle', 'view_cards', 'history')
DETAIL = 'inspect_card_detail'


async def verify(scenario, report):
    report.parent.mkdir(parents=True, exist_ok=True)
    raw = Client(ipc_directory(), timeout=100)
    await asyncio.to_thread(ensure_run, raw)
    evidence = []
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / 'scripts/mcp_server.py'),
        '--ipc-dir', str(raw.directory)])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()

        async def call(tool, arguments=None, error=None):
            supplied = {'preset': 'full', **(arguments or {})}
            reply = await session.call_tool(tool, supplied)
            result = reply.structuredContent
            evidence.append({'tool': tool, 'arguments': supplied, 'result': result})
            report.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n')
            assert result == json.loads(reply.content[0].text), reply
            assert reply.isError == bool(error) and result.get('error', {}).get('code') == error, result
            return result

        async def observe(tool=None):
            deadline = time.monotonic() + 12
            while True:
                state = await call('get_observation')
                if tool is None or tool in state['available_actions']:
                    return state
                assert time.monotonic() < deadline, state
                await asyncio.sleep(.12)

        async def native(operation='get_state'):
            packet = await asyncio.to_thread(raw.call, operation, response_options={'include_divination_image': False})
            assert packet['ok'], packet
            return packet['state']

        await call(DETAIL, {'card_id': 0}, error='observation_required')
        state = await observe()
        if scenario == 'deck':
            assert DETAIL not in state['available_actions'], state
            pile = await call('inspect_pile', {'pile': 'draw'})
            if pile['status'] == 'opened':
                assert DETAIL not in (await observe())['available_actions']
                await call('close_card_view')
            await call('inspect_map')
            deck = await call('inspect_deck', {'view_upgrades': True})
            card = deck['deck'][0]
        elif scenario == 'shop':
            await call('open_shop')
            shop = (await observe(DETAIL))['shop']
            item = next(item for item in shop['items'] if item['kind'] == 'card' and item['enabled'])
            card = item['card']
        elif scenario == 'history':
            await observe('proceed')
            await call('proceed')
            for _ in range(15):
                state = await observe()
                if state['scene'] == 'run_result':
                    break
                await call('advance_dialogue' if 'advance_dialogue' in state['available_actions'] else 'proceed')
            await observe('run_result_option')
            await native('prepare_test_browsable_result')
            await observe('run_result_option')
            await call('run_result_option', {'option_id': 'continue'})
            await observe('run_result_option')
            await native('prepare_test_browsable_history')
            cards = (await observe(DETAIL))['run_result']['cards']
            card = cards[0]
        else:
            if scenario in ('bundle', 'view_cards'):
                for _ in range(15):
                    state = await observe()
                    if 'advance_dialogue' in state['available_actions']:
                        await call('advance_dialogue')
                    elif 'choose_ancient_option' in state['available_actions']:
                        break
                    else:
                        await asyncio.sleep(.2)
                await call('choose_ancient_option', {'option_id': state['ancient']['options'][0]['id']})
                if scenario == 'bundle':
                    state = await observe('selection_option')
                    assert DETAIL not in state['available_actions']
                    await call('selection_option', {'option_id': state['selection']['bundles'][0]['id']})
            choice = (await observe(DETAIL))['selection']
            card = choice['cards'][-1 if scenario == 'grid' else 0]

        before = await observe(DETAIL)
        if scenario in ('deck', 'history', 'shop'):
            if scenario == 'shop':
                product = next(i for i in shop['items'] if i['kind'] == 'relic')
                source = {'item_id': product['id']}
            else:
                relics = before['run_result']['relics'] if scenario == 'history' else (await call('inspect_relics'))['relics']
                assert relics
                source = {'relic_index': 0}
            popup = await call('inspect_relic_detail', source)
            assert popup['available_actions'] == ['inspect_relic_detail'], popup
            page = popup['relic_detail']
            if scenario == 'shop':
                assert not page['can_previous'] and not page['can_next']
            observed = await observe()
            assert observed['screen']['view'] == 'relic_detail' and observed['top_bar'] is None, observed
            assert observed['relic_detail']['relic'] == {k: v for k, v in page['relic'].items() if k != 'hover_tips'}
            returned = await call('inspect_relic_detail', {'close': True})
            assert returned['screen'] == before['screen'] and DETAIL in returned['available_actions'], returned
        before_token = (await native())['snapshot_id']
        control = {'item_id': item['id']} if scenario == 'shop' else {'card_id': card['id']}
        opened = await call(DETAIL, control)
        assert opened['scene'] == before['scene'] and opened['screen'] == {'status': 'covered', 'view': 'card_detail'}, opened
        assert opened['available_actions'] == [DETAIL, 'close_card_view'], opened
        detail = opened['card_detail']
        assert detail['card']['name'] == card['name'] and detail['card']['description'], (opened, card)
        assert isinstance(detail['card']['hover_tips'], list), opened
        assert await call(DETAIL) == opened
        for preset in ('default', 'full', 'summary', 'actions_only', 'top_bar'):
            observed = await call('get_observation', {'preset': preset})
            assert observed['screen'] == opened['screen'] and observed['available_actions'] == opened['available_actions'], observed
            if preset in ('actions_only', 'top_bar'):
                assert 'card_detail' not in observed, observed
                continue
            face = observed['card_detail']['card']
            assert face['name'] == card['name'] and 'description' not in face and 'hover_tips' not in face, observed
            assert all(observed.get(key) is None for key in ('player', 'top_bar', 'deck', 'map')), observed
            for page, contents in (('selection', 'cards'), ('shop', 'items'), ('run_result', 'cards')):
                assert not (observed.get(page) or {}).get(contents), observed
        stale = await asyncio.to_thread(raw.call, DETAIL, before_token, arguments=control)
        assert stale['error']['code'] == 'stale_state', stale

        if detail['can_view_upgrades']:
            toggled = (await call(DETAIL, {'view_upgrades': not detail['view_upgrades']}))['card_detail']
            assert toggled['view_upgrades'] != detail['view_upgrades'], toggled
            if scenario == 'deck':
                assert (detail['card']['description'], toggled['card']['description']) == ('Deal 9 damage.', 'Deal 6 damage.')
        for direction in ('previous', 'next'):
            if not detail['can_' + direction]:
                await call(DETAIL, {'direction': direction}, error='illegal_action')
                break
        if scenario == 'deck':
            assert detail['can_next'] and not detail['can_previous'], detail
            flipped = (await call(DETAIL, {'direction': 'next'}))['card_detail']
            assert flipped['can_previous'], flipped
            await call(DETAIL, {'direction': 'previous'})
        elif scenario in ('shop', 'reward', 'choose_one', 'bundle'):
            assert not detail['can_previous'] and not detail['can_next'], detail
        stable = (await native())['snapshot_id']
        await asyncio.sleep(2)
        assert (await native())['snapshot_id'] == stable
        closed = await call('close_card_view')
        assert closed['scene'] == before['scene'] and closed['screen'] == before['screen'], (closed, before)
        if scenario == 'deck':
            restored = await call('inspect_deck')
            assert restored['deck'] == deck['deck'] and restored['view_upgrades'] is True, restored
            map_page = await call('close_card_view')
            assert map_page['screen']['view'] == 'map'
            if 'close_map' in map_page['available_actions']:
                await call('close_map')
        elif scenario == 'shop':
            assert 'buy_item' in closed['available_actions'], closed
            await call('buy_item', {'item_id': item['id']})
        elif scenario in ('grid', 'reward', 'choose_one', 'combat_pile'):
            assert 'select_card' in closed['available_actions'], closed
            await call('select_card', {'card_id': card['id']})
        elif scenario in ('bundle', 'view_cards'):
            await call('selection_option', {'option_id': 'confirm'})
        elif scenario == 'history':
            await call('run_result_option', {'option_id': 'back'})
    print(f'PASS {scenario}: {len(evidence)} MCP calls')


def main():
    parser = argparse.ArgumentParser(description='验证原生右键详情、基础观察和返回源页面。')
    parser.add_argument('--scenario', choices=SCENARIOS, required=True)
    parser.add_argument('--report', type=Path, required=True)
    asyncio.run(verify(**vars(parser.parse_args())))


if __name__ == '__main__':
    main()
