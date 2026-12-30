"""Check pause menu transitions with native buttons and a separate saved-run fixture."""
from scripts._bootstrap import ROOT
import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sts2_mcp.roundtrip_client import Client
from tests.game.support.verification_runtime import ensure_run, ipc_directory


async def check_library(call):
    opened = await call('compendium_option', {'option_id': 'card_library'})
    assert opened['screen'] == {'status': 'covered', 'view': 'card_library'}, opened
    page = opened['card_library']
    assert 'cards' not in page and page == (await call('get_observation', {'preset': 'summary'}))['card_library']
    assert len((await call('get_observation'))['card_library']['cards']) == page['count']
    assert (await call('inspect_ui'))['hover_tips']
    visible = await call('inspect_card_library', {'view_stats': True, 'view_upgrades': True, 'sort_by': 'cost'})
    assert visible['sort'] == {'by': 'cost', 'descending': False}
    assert all('victories' in row and 'description' in row for row in visible['cards'])
    unknown = next((row for row in visible['cards'] if 'status' in row), None)
    if unknown:
        assert unknown['energy_cost'] == '?' and unknown['description'] == '???'
        await call('inspect_card_detail', {'card_id': unknown['id']}, error='illegal_action')
    target = next((row for row in reversed(visible['cards']) if row['name'].endswith('+')), None)
    if target:
        detail = (await call('inspect_card_detail', {'card_id': target['id']}))['card_detail']
        assert detail['view_upgrades'] and detail['card']['name'] == target['name']
        assert 'card_library' not in await call('get_observation')
        await call('inspect_card_detail', {'view_upgrades': False})
        closed = await call('close_card_view')
        assert closed['screen'] == opened['screen']
        again = await call('inspect_card_library', {'card_ids': [target['id']]})
        assert again['view_upgrades'] and again['cards'] == [target]
    empty = await call('inspect_card_library', {'search': 'zzzzzzzzzz'})
    assert empty['count'] == 0 and not empty['cards']
    if 'regent' in page['pools']:
        x_costs = await call('inspect_card_library', {'pool': 'regent', 'search': '', 'costs': ['x']})
        for card in x_costs['cards']:
            assert 'status' in card or 'X' in (card.get('energy_cost'), card.get('star_cost'))
    misc = await call('inspect_card_library', {'pool': 'misc', 'search': '', 'costs': []})
    assert not misc['rarities_enabled']
    await call('inspect_card_library', {'rarities': ['rare']}, error='illegal_action')
    return await call('compendium_option', {'option_id': 'back'})


async def check_run_history(call):
    opened = await call('compendium_option', {'option_id': 'run_history'})
    assert opened['screen'] == {'status': 'covered', 'view': 'run_history'}
    page = opened['run_history']
    assert page == (await call('get_observation', {'preset': 'summary'}))['run_history']
    if page.get('out_of_date'):
        assert opened['available_actions'] == ['compendium_option']
    else:
        visible = (await call('get_observation'))['run_history']
        assert page['card_count'] == sum(row['count'] for row in visible['cards'])
        floors = [point for act in visible['acts'] for point in act['floors']]
        assert all('details' not in point for point in floors)
        if floors:
            last = floors[-1]['floor']
            query = await call('inspect_run_result', {'floors': [last]})
            points = [p for act in query['run_history']['acts'] for p in act['floors']]
            assert len(points) == 1 and points[0]['floor'] == last and points[0]['details']['room']
        if 'inspect_card_detail' in opened['available_actions']:
            card = next(row for row in reversed(visible['cards']) if row['enabled'])
            detail = await call('inspect_card_detail', {'card_id': card['id']})
            assert detail['card_detail']['card']['name'] == card['name']
            assert (await call('close_card_view'))['screen'] == opened['screen']
        if 'inspect_relic_detail' in opened['available_actions']:
            index = next(i for i, item in enumerate(visible['relics']) if item['enabled'])
            await call('inspect_relic_detail', {'relic_index': index})
            assert (await call('inspect_relic_detail', {'close': True}))['screen'] == opened['screen']
    if any(o['id'] == 'older' and o['enabled'] for o in page['options']):
        previous = (await call('compendium_option', {'option_id': 'older'}))['run_history']
        if len(previous.get('players', [])) > 1:
            other = next(p for p in previous['players'] if not p['selected'] and p['enabled'])
            switched = await call('compendium_option', {'player_index': other['index']})
            assert switched['run_history']['players'][other['index']]['selected']
        assert (await call('compendium_option', {'option_id': 'newer'}))['run_history'] == page
    return await call('compendium_option', {'option_id': 'back'})


async def verify(args):
    raw = Client(ipc_directory(), timeout=140)
    await asyncio.to_thread(ensure_run, raw)
    evidence = []
    args.report.parent.mkdir(parents=True, exist_ok=True)
    params = StdioServerParameters(command=sys.executable, args=[
        str(ROOT / 'scripts/mcp_server.py'), '--ipc-dir', str(raw.directory)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            async def call(tool, arguments=None, *, error=None):
                reply = await session.call_tool(tool, arguments or {})
                data = reply.structuredContent
                evidence.append({'tool': tool, 'arguments': arguments, 'result': data})
                args.report.write_text(json.dumps(evidence, indent=2) + '\n')
                assert reply.isError == bool(error) and data.get('error', {}).get('code') == error, data
                return data

            async def choose(option):
                return await call('pause_menu_option', {'option_id': option})

            async def open_menu():
                receipt = await call('open_pause_menu')
                assert receipt['transition']['complete'] and receipt['available_actions'] == ['pause_menu_option'], receipt

            await call('open_pause_menu', error='observation_required')
            initial = await call('get_observation')
            if args.scenario == 'map':
                await call('inspect_map')
                initial = await call('get_observation')
                assert initial['screen'] == {'status': 'covered', 'view': 'map'}, initial
            assert 'open_pause_menu' in initial['available_actions'], initial
            await open_menu()
            if args.scenario == 'save':
                user_data = raw.directory.parent / 'userdata'
                saves = list(user_data.rglob('current_run.save'))
                assert len(saves) == 1, saves
                checkpoint = saves[0].read_bytes()
                receipt = await choose('save_and_quit')
                assert receipt['scene'] == 'main_menu' and receipt['transition']['complete'], receipt
                assert saves[0].read_bytes() == checkpoint, saves
                return

            paused = await call('get_observation')
            assert paused['scene'] == initial['scene'] and paused['screen'] == {'status': 'covered', 'view': 'pause_menu'}, paused
            enabled = {o['id'] for o in paused['pause_menu']['options'] if o['enabled']}
            assert enabled - {'compendium'} == {'resume', 'abandon', 'save_and_quit'}, paused
            assert not {'player', 'enemies', 'top_bar', 'buttons', 'map'} & paused.keys(), paused
            if 'compendium' in enabled:
                directory = await choose('compendium')
                assert directory['screen'] == {'status': 'covered', 'view': 'compendium'}, directory
                assert directory['scene'] == initial['scene'] and directory['available_actions'] == ['compendium_option']
                assert {'card_library', 'relic_collection', 'potion_lab', 'statistics'} <= {
                    section['id'] for section in directory['compendium']['sections']}, directory
                if any(o['id'] == 'run_history' and o['enabled'] for o in directory['compendium']['options']):
                    assert (await check_run_history(call))['compendium'] == directory['compendium']
                assert (await check_library(call))['compendium'] == directory['compendium']
                opened = await call('compendium_option', {'option_id': 'statistics'})
                assert opened['screen'] == {'status': 'covered', 'view': 'statistics'}, opened
                stats = opened['statistics']
                assert stats == (await call('get_observation', {'preset': 'summary'}))['statistics']
                assert 'playtime' in stats['overall'] and all('current_streak' in row for row in stats['characters'])
                tips = (await call('inspect_ui'))['hover_tips']
                assert any('statistics.overall.playtime' in tip['sources'] for tip in tips)
                assert (await call('compendium_option', {'option_id': 'back'}))['compendium'] == directory['compendium']
                opened = await call('compendium_option', {'option_id': 'potion_lab'})
                assert opened['screen'] == {'status': 'covered', 'view': 'potion_lab'}, opened
                summary = await call('get_observation', {'preset': 'summary'})
                assert summary['potion_lab'] == opened['potion_lab'], summary
                counts = summary['potion_lab']['categories']
                assert set(counts) == {'common', 'uncommon', 'rare', 'special'}, counts
                rare = await call('inspect_compendium', {'categories': ['rare']})
                assert len(rare['potions']) == counts['rare'] and all(p['category'] == 'rare' for p in rare['potions'])
                directory_again = await call('compendium_option', {'option_id': 'back'})
                assert directory_again['compendium'] == directory['compendium']
                collection = await call('compendium_option', {'option_id': 'relic_collection'})
                counts = collection['relic_collection']['categories']
                assert set(counts) == {'starter', 'common', 'uncommon', 'rare', 'shop', 'ancient', 'event'}
                last = sum(counts.values()) - 1
                items = (await call('inspect_compendium', {'ids': [last]}))['relics']
                assert len(items) == 1 and items[0]['category'] == 'event'
                opened = await call('inspect_relic_detail', {'relic_id': last})
                assert opened['relic_detail']['can_previous'] and not opened['relic_detail']['can_next']
                await call('inspect_relic_detail', {'direction': 'previous'})
                await call('inspect_relic_detail', {'close': True})
                assert (await call('get_observation', {'preset': 'summary'}))['relic_collection'] == collection['relic_collection']
                await call('compendium_option', {'option_id': 'back'})
                if any(o['id'] == 'bestiary' and o['enabled'] for o in directory['compendium']['options']):
                    book = (await call('compendium_option', {'option_id': 'bestiary'}))['bestiary']
                    assert 'entries' not in book and book['selected']['enabled']
                    rows = (await call('inspect_compendium'))['entries']
                    assert sum(book['categories'].values()) == len(rows)
                    last = next(row for row in reversed(rows) if row.get('enabled'))
                    selected = (await call('compendium_option', {'entry_id': last['id']}))['bestiary']
                    assert selected['selected'] == last
                    mode = 'view_stats' if book['mode'] == 'actions' else 'view_actions'
                    switched = (await call('compendium_option', {'option_id': mode}))['bestiary']
                    assert switched['mode'] != book['mode']
                    stats = (switched if mode == 'view_stats' else selected)['stats']
                    assert stats['encounters'] == stats['kills'] + stats['deaths']
                    await call('compendium_option', {'option_id': 'back'})
                back = await call('compendium_option', {'option_id': 'back'})
                assert back['screen'] == paused['screen'] and back['available_actions'] == ['pause_menu_option'], back
            else:
                await call('pause_menu_option', {'option_id': 'compendium'}, error='illegal_action')
            if initial['scene'] == 'combat':
                await call('end_turn', error='illegal_action')
            receipt = await choose('resume')
            assert receipt['transition']['complete'] and receipt['screen'] == initial['screen'], receipt
            resumed = await call('get_observation')
            assert resumed.get('turn') == initial.get('turn'), resumed
            await open_menu()
            receipt = await choose('abandon')
            assert receipt['screen'] == {'status': 'visible', 'view': 'confirmation'}, receipt
            assert receipt['transition']['complete'] and receipt['transition']['stop_reason'] == 'choice_required', receipt
            cancelled = await call('respond_to_confirmation', {'option': 'cancel'})
            assert cancelled['transition']['complete'] and cancelled['available_actions'] == ['pause_menu_option'], cancelled
            receipt = await choose('abandon')
            assert receipt['available_actions'] == ['respond_to_confirmation'], receipt
            confirm = await call('get_observation')
            assert confirm['confirmation']['source'] == 'pause_menu', confirm
            ended = await call('respond_to_confirmation', {'option': 'confirm'})
            assert ended['scene'] == 'run_result' and ended['transition']['stop_reason'] == 'run_lost', ended
            assert ended['transition']['complete'], ended


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenario', choices=('abandon', 'map', 'save'), required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(verify(args))
    print('PASS native pause menu:', args.scenario)
